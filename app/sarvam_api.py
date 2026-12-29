"""The only module that talks to Sarvam."""
import base64
import hashlib
import io
import json
import os
import random
import re
import tempfile
import threading
import time
from array import array
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pypdf import PdfReader, PdfWriter

from . import prompts

PAGES_PER_JOB = 20  # Document AI Parse limit
IST = timezone(timedelta(hours=5, minutes=30))
PRISM_IS_SURE = 0.5  # In our tests Prism and the slow reader never disagreed above this
DONE = {"completed", "partially_completed", "failed", "rejected"}


class SarvamError(RuntimeError):
    pass


class Budget:
    """Count what Sarvam costs and stop for the day at SVS_DAILY_RUPEES, so that a public site cannot use up the credit."""

    PRICES = {"input": 10 / 1e6, "output": 25 / 1e6, "page": 0.5, "second": 0.59 / 60, "letter": 2 / 1000, "translated": 20 / 10_000,
              "decided": 4 / 1e6}

    def __init__(self):
        self.day, self.spent, self.lock = None, 0.0, threading.Lock()

    def limit(self) -> float:
        return float(os.environ.get("SVS_DAILY_RUPEES", "100"))

    def _today(self):
        today = datetime.now(IST).date()
        if self.day != today:
            self.day, self.spent = today, 0.0

    def pay(self, **amounts):
        with self.lock:
            self._today()
            self.spent += sum(self.PRICES[kind] * amount for kind, amount in amounts.items())

    def check(self, **amounts):
        """Call before spending. amounts is what the next step will use, where we know it."""
        with self.lock:
            self._today()
            if self.spent + sum(self.PRICES[kind] * amount for kind, amount in amounts.items()) >= self.limit():
                raise SarvamError("We have reached today's limit. Please come back tomorrow, or try the sample.")


budget = Budget()


def _patiently(call):
    """Wait and try again when Sarvam's limit on requests per minute is reached."""
    from sarvamai.core.api_error import ApiError

    for wait in (3, 6, 12, 20, 30, None):
        try:
            return call()
        except ApiError as error:
            if error.status_code in (401, 403):
                raise SarvamError("Sarvam did not accept this app's key. The owner of the app needs to check it.") from error
            if error.status_code == 402 or "quota" in str(error.body).lower() or "credit" in str(error.body).lower():
                raise SarvamError("This app has no Sarvam credit left. You can still try the sample.") from error
            if error.status_code != 429:
                raise
            if wait is None:
                raise SarvamError("Too many people are using this app right now. Please try again in a few minutes.") from error
            time.sleep(wait + random.random() * 3)  # nosec B311: only spreads out the retries


def _key() -> str:
    """A key pasted on a phone often brings a space, a line break or quotes with it."""
    return os.environ.get("SARVAM_API_KEY", "").strip().strip("\"'").strip()


def has_key() -> bool:
    return bool(_key())


def _code(language: str) -> str:
    return "od-IN" if language == "or" else f"{language}-IN"  # Odia is "or" on the web and "od" at Sarvam


def _client():
    from sarvamai import SarvamAI

    return SarvamAI(api_subscription_key=_key(), timeout=180)


def _cached(kind: str, key: bytes, make):
    """Reuse replies while developing. Off unless SVS_CACHE_DIR is set."""
    folder = os.environ.get("SVS_CACHE_DIR")
    if not folder:
        return make()
    path = Path(folder) / f"{kind}-{hashlib.sha256(key).hexdigest()[:32]}.json"
    if path.exists():
        return json.loads(path.read_text("utf-8"))
    value = make()
    if value is None:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), "utf-8")
    return value


def lines_from_output(output: dict) -> list[dict]:
    entries = (output.get("diarized_transcript") or {}).get("entries") or []
    lines = [
        {
            "id": f"L{i}",
            "speaker": str(e.get("speaker_id", "")),
            "start": e.get("start_time_seconds"),
            "end": e.get("end_time_seconds"),
            "text": e["transcript"].strip(),
        }
        for i, e in enumerate(entries, 1)
        if e.get("transcript", "").strip()
    ]
    if not lines and output.get("transcript", "").strip():
        lines = [{"id": "L1", "speaker": "", "start": None, "end": None, "text": output["transcript"].strip()}]
    return lines


def audio_seconds(audio: bytes) -> float:
    """Read through the file, because a browser recording does not say how long it is."""
    import av

    with av.open(io.BytesIO(audio)) as sound:
        stream = sound.streams.audio[0]
        times = [float(p.pts * p.time_base) for p in sound.demux(stream) if p.pts is not None]
    if not times:
        raise ValueError("no sound")
    return max(times) - min(times)


def pauses(audio: bytes) -> list[float]:
    """The middle of every pause of 0.15 seconds or more, to cut the sound between words."""
    import av

    step = 160  # samples, 0.02 seconds
    sound, first = array("h"), None
    with av.open(io.BytesIO(audio)) as file:
        change = av.AudioResampler(format="s16", layout="mono", rate=8000)
        for frame in file.decode(audio=0):
            first = float(frame.time or 0) if first is None else first
            for part in change.resample(frame):
                sound.frombytes(bytes(part.planes[0])[:part.samples * 2])
    loud = [max(sound[i:i + step]) - min(sound[i:i + step]) for i in range(0, len(sound) - step, step)]
    if not loud:
        return []
    quiet = sorted(loud)[int(len(loud) * 0.9)] * 0.08
    found, begin = [], None
    for i, level in enumerate([*loud, quiet + 1]):
        if level <= quiet:
            begin = i if begin is None else begin
        elif begin is not None:
            if i - begin >= 8:
                found.append(round((begin + i) / 2 * 0.02 + (first or 0), 2))
            begin = None
    return found


def with_pauses(lines: list[dict], audio: bytes) -> list[dict]:
    try:
        found = pauses(audio)
    except Exception:
        return lines  # only the cutting between sentences gets less exact
    return [{**x, "pauses": [p for p in found if x["start"] < p < x["end"]]} if x.get("start") is not None and x.get("end") is not None else x for x in lines]


def transcribe(audio: bytes, suffix: str, speakers: int, language: str = "te") -> list[dict]:
    def call():
        seconds = audio_seconds(audio)
        budget.check(second=seconds)
        budget.pay(second=seconds)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / f"audio{suffix}"
            path.write_bytes(audio)
            job = _patiently(lambda: _client().speech_to_text_job.create_job(
                model="saaras:v4",
                mode="codemix",
                language_code=_code(language),
                with_diarization=True,
                num_speakers=speakers,
            ))
            job.upload_files([str(path)])
            job.start()
            job.wait_until_complete(timeout=900)
            if not job.get_file_results()["successful"]:
                raise SarvamError("Sarvam could not transcribe this audio.")
            out = Path(folder) / "out"
            out.mkdir()
            job.download_outputs(str(out))
            return json.loads(next(out.glob("*.json")).read_text("utf-8"))

    output = _cached("speech", audio + f"{speakers}{language}".encode(), call)
    lines = lines_from_output(output)
    if not lines:
        raise SarvamError("We could not hear any words in this audio.")
    return with_pauses(lines, audio)


def hear(audio: bytes, suffix: str, language: str | None) -> str:
    """One short sentence, answered at once. Longer sound goes through transcribe. Without a language, Saaras finds it out."""
    def call():
        seconds = audio_seconds(audio)
        budget.check(second=seconds)
        budget.pay(second=seconds)
        return _patiently(lambda: _client().speech_to_text.transcribe(
            file=(f"audio{suffix}", audio),
            model="saaras:v4",
            mode="codemix",
            language_code=_code(language) if language else "unknown",
        )).transcript

    text = (_cached("hear", audio + str(language).encode(), call) or "").strip()
    if not text:
        raise SarvamError("We could not hear any words in this audio.")
    return text


def pdf_from_photos(photos: list[bytes]) -> bytes:
    """One page for each photo, in the order given."""
    from PIL import Image, ImageOps

    pages = []
    for photo in photos:
        with Image.open(io.BytesIO(photo), formats=["JPEG", "PNG", "WEBP"]) as image:
            if image.width * image.height > 60_000_000:
                raise ValueError("photo too large")
            image.draft("RGB", (2400, 2400))
            page = ImageOps.exif_transpose(image).convert("RGB")
        page.thumbnail((2400, 2400))
        buffer = io.BytesIO()
        page.save(buffer, "PDF", resolution=200, quality=85)
        pages.append(buffer.getvalue())
    writer = PdfWriter()
    for page in pages:
        writer.append(io.BytesIO(page))
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def split_pdf(pdf: bytes, size: int = PAGES_PER_JOB) -> list[tuple[int, int, bytes]]:
    """Return (first page number, page count, pdf bytes) for each part."""
    pages = PdfReader(io.BytesIO(pdf)).pages
    parts = []
    for first in range(0, len(pages), size):
        writer = PdfWriter()
        chunk = pages[first : first + size]
        for page in chunk:
            writer.add_page(page)
        buffer = io.BytesIO()
        writer.write(buffer)
        parts.append((first + 1, len(chunk), buffer.getvalue()))
    return parts


def _box(block: dict) -> list[float] | None:
    """[left, top, right, bottom], each from 0 to 1 of the page."""
    box = block.get("bbox_norm")
    return box if box and len(box) == 4 and all(0 <= n <= 1 for n in box) else None


def pages_from_results(results: list[dict], first: int, count: int) -> list[dict]:
    """Every expected page appears in the output, so a lost page is never silent."""
    found = {}
    for document in results:
        for page in document.get("pages") or []:
            blocks = sorted(page.get("blocks") or [], key=lambda b: b.get("reading_order") or 0)
            texts = [{"text": b["text"], "box": _box(b)} for b in blocks if (b.get("text") or "").strip()]
            found[page["page_num"]] = {"ok": page.get("status") == "completed", "blocks": texts}
    missing = {"ok": False, "blocks": []}
    return [{"page": first + i, **found.get(i + 1, missing)} for i in range(count)]


def read_policy(pdf: bytes, report=lambda pages_done: None) -> list[dict]:
    pages = []
    for first, count, part in split_pdf(pdf):

        def call(part=part, count=count):
            budget.check(page=count)
            budget.pay(page=count)
            client = _client()
            job = _patiently(lambda: client.doc_ai.parse(
                file=[("policy.pdf", part, "application/pdf")], language="en-IN", output_format="json"))
            deadline = time.monotonic() + 900
            while True:
                status = client.doc_ai.get_status(job_id=job.job_id).status
                if status in DONE:
                    break
                if time.monotonic() > deadline:
                    raise SarvamError("Reading the policy took too long.")
                time.sleep(3)
            if status in ("failed", "rejected"):
                return []
            documents, cursor = [], None
            while True:
                options = {"cursor": cursor} if cursor else {}
                result = client.doc_ai.get_results(job.job_id, format="json", **options)
                body = json.loads(result.json())
                documents += body.get("documents") or []
                cursor = body.get("next_cursor")
                if not cursor:
                    return documents

        pages += pages_from_results(_cached("policy", part, call), first, count)
        report(len(pages))
    if not any(p["ok"] for p in pages):
        raise SarvamError("Sarvam could not read this policy.")
    return pages


def parse_reply(content: str) -> dict:
    content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip())
    return json.loads(content)


def _prism(question: str) -> dict | None:
    """The second look by Sarvam Prism, in under a second. None if it is not sure or not there: then Sarvam 105B thinks it over."""
    import httpx
    from sarvamai.core.api_error import ApiError

    shown = re.findall(r"^\[(\d+)\]", question.partition("\nPassages:\n")[2], re.MULTILINE)
    questions = {"relation": {"type": "choice", "instructions": "How do the policy passages relate to the seller's promise?",
                              "criteria": prompts.RELATION}}
    if len(shown) > 1:
        questions["passage"] = {"type": "choice", "instructions": "Which passage shows it most directly?", "criteria": dict.fromkeys(shown)}

    def call():
        budget.check()
        try:
            reply = _client().decisions.create(model="sarvam-prism", state=question, questions=questions,
                                               request_options={"max_retries": 0})
        except (ApiError, httpx.HTTPError):
            return None
        budget.pay(decided=reply.usage.input_tokens or 0)
        return json.loads(reply.json())["answers"]

    answers = _cached("prism", json.dumps([question, questions], ensure_ascii=False).encode(), call) if shown else None
    if not answers or answers["relation"]["confidence"] < PRISM_IS_SURE:
        return None
    relation = answers["relation"]["choice"]
    passage = answers["passage"]["choice"] if len(shown) > 1 else shown[0]
    return {"relation": relation, "passage": None if relation == "neither" else int(passage)}


def ask(name: str, system: str, user: str, schema: dict, think: bool = False) -> dict | None:
    """One question to Sarvam 105B. None means that the reply could not be used, even after a second try.

    With a response format the model answers at once. Without one it reasons first, which is slower but more careful.
    It sometimes reasons past the length limit, so the second try is always a quick one.
    """
    if name.startswith("second_look:") and (sure := _prism(user)):
        return sure
    shape = {"name": name.split(":")[0], "strict": True, "schema": schema}
    quick = {"response_format": {"type": "json_schema", "json_schema": shape}}
    slow_note = "\n\nThink briefly. Then reply with only one JSON object that follows this schema:\n" + json.dumps(schema)
    tries = [(system + slow_note, {}, 0), (system, quick, 0)] if think else [(system, quick, 0), (system, quick, 0.3)]

    def call():
        client = _client()
        for instructions, options, temperature in tries:
            budget.check()
            reply = _patiently(lambda i=instructions, o=options, t=temperature: client.chat.completions_v2(
                model="sarvam-105b",
                messages=[{"role": "system", "content": i}, {"role": "user", "content": user}],
                temperature=t,
                reasoning_effort="low",
                max_tokens=4096,
                **o,
            ))
            usage = getattr(reply, "usage", None)
            if usage:
                budget.pay(input=usage.prompt_tokens or 0, output=usage.completion_tokens or 0)
            try:
                answer = parse_reply(reply.choices[0].message.content or "")
            except ValueError:
                continue
            if isinstance(answer, dict) and all(field in answer for field in schema.get("required", [])):
                return answer
        return None

    return _cached(name.split(":")[0], json.dumps([name, tries, user], ensure_ascii=False).encode(), call)


def translate(text: str, language: str) -> str:
    """Sarvam Translate, from English."""
    def call():
        budget.check(translated=len(text))
        budget.pay(translated=len(text))
        return _patiently(lambda: _client().text.translate(
            input=text[:2000], source_language_code="en-IN", target_language_code=_code(language), model="sarvam-translate:v1",
        )).translated_text

    return _cached("translate", f"{language}{text}".encode(), call)


VOICES = {
    "en": "neha_en_customer",
    "te": "kavitha_te_conversation",
    "hi": "ritu_hi_conversation",
    "ta": "gokul_ta_narration",
    "kn": "chaitra_kn_conversation",
    "ml": "anagha_ml_companion",
    "mr": "ishita_mr_conversational",
    "bn": "roopa_bn_conversational",
    "gu": "pooja_gu_conversational",
    "pa": "harpreet_pa_narration",
    "or": "snigdha_or_customer",
}


def speak(text: str, language: str = "te") -> bytes:
    def call():
        budget.check(letter=len(text[:2500]))
        budget.pay(letter=len(text[:2500]))
        reply = _patiently(lambda: _client().text_to_speech.convert(
            text=text[:2500],
            language_code=_code(language),
            model="bulbul:v4-flash",
            speaker=VOICES[language],
            output_audio_codec="mp3",
        ))
        return "".join(reply.audios)

    return base64.b64decode(_cached("voice", f"{language}{text}".encode(), call))
