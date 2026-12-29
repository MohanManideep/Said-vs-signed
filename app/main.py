import logging
import os
import threading
import time
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import checks, evidence, samples, sarvam_api, wording
from .letters import letters

log = logging.getLogger("said-vs-signed")
app = FastAPI(title="Said vs Signed")
IST = sarvam_api.IST
STATIC = Path(__file__).parent.parent / "static"
MAX_UPLOAD = 50 * 1024 * 1024
MAX_PAGES = 100
MAX_MINUTES = 20
MAX_TRY_SECONDS = 29  # Saaras answers at once only below 30 seconds
KEEP_SECONDS = 3600
AUDIO = {".mp3", ".wav", ".m4a", ".mp4", ".aac", ".ogg", ".opus", ".webm", ".amr", ".flac"}

Spoken = Literal["te", "hi", "ta", "kn", "ml", "mr", "bn", "gu", "pa", "or"]  # languages we translate into. English also has a sample call and a voice
Heard = Spoken | Literal["en"]

# Results live in memory for an hour. Nothing is written to a database.
_jobs: dict[str, dict] = {}
_lock = threading.Lock()


def _stay_awake(address: str):
    """Render's free server sleeps after 15 minutes without a visit, and then the next visitor waits a minute."""
    while True:
        time.sleep(600)
        try:
            urllib.request.urlopen(f"{address}/api/status", timeout=60).close()  # nosec B310: the address comes from Render
        except OSError:
            log.warning("could not visit ourselves")


if os.environ.get("RENDER_EXTERNAL_URL", "").startswith("https://"):
    threading.Thread(target=_stay_awake, args=(os.environ["RENDER_EXTERNAL_URL"],), daemon=True).start()


def _start(work) -> dict:
    """work(report) runs in the background. It may call report(step=[done, total]) for the page to show."""
    job_id = uuid.uuid4().hex
    with _lock:
        _jobs[job_id] = {"status": "running", "progress": {}}
    forget = threading.Timer(KEEP_SECONDS, _jobs.pop, (job_id, None))
    forget.daemon = True
    forget.start()

    def report(**steps):
        with _lock:
            if job_id in _jobs:
                _jobs[job_id]["progress"] = _jobs[job_id]["progress"] | steps

    def run():
        try:
            update = {"status": "done", "result": work(report)}
        except (sarvam_api.SarvamError, checks.CannotCheck) as error:
            update = {"status": "failed", "error": str(error)}
        except Exception:
            log.exception("job failed")
            update = {"status": "failed", "error": "Something went wrong on our side. Please try again."}
        with _lock:
            if job_id in _jobs:
                _jobs[job_id].update(update)

    threading.Thread(target=run, daemon=True).start()
    return {"job": job_id}


_used: dict[str, int] = {}
_used_day: date | None = None


def _count(name: str, limit: int):
    global _used_day
    today = datetime.now(IST).date()
    with _lock:
        if _used_day != today:
            _used_day = today
            _used.clear()
        if _used.get(name, 0) >= limit:
            raise HTTPException(429, "We have reached today's limit. Please come back tomorrow, or try the sample.")
        _used[name] = _used.get(name, 0) + 1


# For one visitor and for everyone, in a day.
LIMITS = {"read": (8, 60), "check": (8, 60), "voice": (12, 120), "try": (25, 300)}


def _spend(kind: str, request: Request):
    """Share the day between visitors. sarvam_api.budget is the hard stop, because it counts rupees."""
    # The host's proxy adds the visitor's address. A visitor can fake it, but still cannot pass the other two limits.
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "")
    each, everyone = LIMITS[kind]
    _count(f"{kind} {visitor}", each)
    _count(kind, everyone)
    try:
        sarvam_api.budget.check()
    except sarvam_api.SarvamError as error:
        raise HTTPException(429, str(error)) from None


def _dress(result: dict, spoken: str, prepared: bool, received: date | None = None) -> dict:
    """Add our fixed sentences and the letter to what the checks found."""
    findings = [finding | {"headline": wording.headline(finding)} for finding in result["findings"]]
    result = result | {"findings": findings, "prepared": prepared, "spoken": spoken}
    today = datetime.now(IST).date()
    return result | {"summary": wording.summary(result), "letter": wording.letter(result, received, today), "letters": letters(result, received, today)}


def _need_key():
    if not sarvam_api.has_key():
        raise HTTPException(503, "Add a Sarvam API key to check your own files. You can try the sample without one.")


async def _read_upload(upload: UploadFile) -> bytes:
    data = await upload.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "This file is larger than 50 MB.")
    return data


async def _policy_pdf(policy: list[UploadFile]) -> bytes:
    files = [await _read_upload(file) for file in policy]
    if sum(map(len, files)) > MAX_UPLOAD:
        raise HTTPException(413, "This file is larger than 50 MB.")
    if len(files) == 1 and b"%PDF" in files[0][:1024]:
        return files[0]
    try:
        return await run_in_threadpool(sarvam_api.pdf_from_photos, files)
    except Exception:
        raise HTTPException(400, "We could not open these files. Add one PDF, or photos of the pages.") from None


@app.get("/api/status")
def status():
    return {"live": sarvam_api.has_key(), "rupees_a_day": sarvam_api.budget.limit(), "support": os.environ.get("SVS_SUPPORT", "").strip()}


@app.get("/api/sample")
def sample(language: Heard = "te"):
    today = datetime.now(IST).date()
    return {
        "lines": samples.conversation(language),
        "pages": samples.pages(),
        "source": "recording",
        "spoken": language,
        "received": (today - timedelta(days=4)).isoformat(),
    }


@app.get("/api/sample/promises/{language}")
def sample_promises(language: Heard):
    """The agent's promises in the sample call, for visitors who want to try one."""
    promises = sorted((f["promise"] for f in samples.result(language)["findings"]), key=lambda p: p["id"])
    return [{k: p[k] for k in ("id", "quote", "english")} for p in promises]


@app.post("/api/try")
async def try_promise(
    request: Request,
    spoken: Heard = Form("te"),
    promise: int | None = Form(None),
    typed: str = Form("", max_length=300),
    audio: UploadFile | None = File(None),
):
    """One promise against the sample policy. A promise from the sample call is free."""
    language = spoken
    if promise is not None:
        result = samples.result(language)
        findings = [f for f in result["findings"] if f["promise"]["id"] == promise]
        return _start(lambda report: _dress(result | {"findings": findings}, language, prepared=True))
    _need_key()
    sound, suffix = None, ""
    if audio and audio.filename:
        suffix = Path(audio.filename).suffix.lower()
        sound = await _read_upload(audio)
        try:
            seconds = await run_in_threadpool(sarvam_api.audio_seconds, sound)
        except Exception:
            raise HTTPException(400, "We cannot read this kind of audio file.") from None
        if suffix not in AUDIO or seconds > MAX_TRY_SECONDS:
            raise HTTPException(400, "We cannot read this kind of audio file.")
    elif not typed.strip():
        raise HTTPException(400, "Add a recording, or tell us what the agent promised.")
    _spend("try", request)

    def work(report):
        text = sarvam_api.hear(sound, suffix, None if spoken == "en" else spoken) if sound else " ".join(typed.split())
        found = checks.try_one(sarvam_api.ask, samples.answers(), text, samples.pages(), language)
        return _dress(found, language, prepared=False) | {"heard": text}

    return _start(work)


@app.get("/api/sample/call/{language}")
def sample_call(language: Heard):
    return FileResponse(samples.call(language), media_type="audio/mpeg")


@app.get("/api/sample/policy.pdf")
def sample_policy():
    return FileResponse(samples.FOLDER / "policy.pdf", media_type="application/pdf")


@app.post("/api/read")
async def read(
    request: Request,
    policy: list[UploadFile] = File(max_length=MAX_PAGES),
    audio: UploadFile | None = File(None),
    source: Literal["recording", "retelling"] = Form("recording"),
    typed: str = Form("", max_length=20_000),
    spoken: Heard = Form("te"),
):
    _need_key()
    pdf = await _policy_pdf(policy)
    try:
        count = sum(size for _, size, _ in sarvam_api.split_pdf(pdf))
    except Exception:
        raise HTTPException(400, "We could not open this PDF. If it has a password, remove it first.") from None
    if not 0 < count <= MAX_PAGES:
        raise HTTPException(400, "The policy must have between 1 and 100 pages.")
    sound, suffix = None, ""
    if audio and audio.filename:
        suffix = Path(audio.filename).suffix.lower()
        if suffix not in AUDIO:
            raise HTTPException(400, "We cannot read this kind of audio file.")
        sound = await _read_upload(audio)
        try:
            seconds = await run_in_threadpool(sarvam_api.audio_seconds, sound)
        except Exception:
            raise HTTPException(400, "We cannot read this kind of audio file.") from None
        if seconds > MAX_MINUTES * 60:
            raise HTTPException(400, "The recording must be 20 minutes or shorter. Cut out the part with the promises.")
    elif not typed.strip():
        raise HTTPException(400, "Add a recording, or tell us what the agent promised.")
    _spend("read", request)

    def listen(report):
        report(call=[0, 1])
        lines = sarvam_api.transcribe(sound, suffix, 2 if source == "recording" else 1, spoken)
        report(call=[1, 1])
        return lines

    def work(report):
        report(pages=[0, count])
        if sound:
            with ThreadPoolExecutor(1) as other:  # the call and the policy at the same time
                heard = other.submit(listen, report)
                pages = sarvam_api.read_policy(pdf, lambda done: report(pages=[done, count]))
                lines = heard.result()
        else:
            pages = sarvam_api.read_policy(pdf, lambda done: report(pages=[done, count]))
            texts = [t.strip() for t in typed.splitlines() if t.strip()]
            lines = [{"id": f"L{i}", "speaker": "", "start": None, "end": None, "text": t} for i, t in enumerate(texts, 1)]
        return {"lines": lines, "pages": pages, "source": source if sound else "retelling", "spoken": spoken}

    return _start(work)


class Line(BaseModel):
    id: str = Field(max_length=20)
    speaker: str = Field("", max_length=40)
    start: float | None = None
    end: float | None = None
    pauses: list[float] = Field([], max_length=2000)
    text: str = Field(max_length=5000)


class Block(BaseModel):
    text: str
    box: list[float] | None = Field(None, min_length=4, max_length=4)


class Page(BaseModel):
    page: int
    ok: bool
    blocks: list[Block]


class CheckRequest(BaseModel):
    lines: list[Line] = Field(min_length=1, max_length=2000)
    pages: list[Page] = Field(min_length=1, max_length=MAX_PAGES)
    source: Literal["recording", "retelling"]
    spoken: Heard = "te"
    received: date | None = None
    sample: bool = False


@app.post("/api/check")
def check(request: CheckRequest, visit: Request):
    today = datetime.now(IST).date()
    if request.received and request.received > today:
        raise HTTPException(400, "The date you received the policy cannot be in the future.")
    data = request.model_dump()
    sample = request.sample and samples.conversation(request.spoken)
    unchanged = sample and [x["text"] for x in data["lines"]] == [x["text"] for x in sample]
    prepared = bool(sample) and (unchanged or not sarvam_api.has_key())
    if prepared:
        # The saved answers fit only the unchanged sample. They cost nothing, so the sample always works.
        lines, pages, ask = samples.conversation(request.spoken), samples.pages(), samples.answers(request.spoken)
    else:
        _need_key()
        _spend("check", visit)
        lines, pages, ask = data["lines"], data["pages"], sarvam_api.ask

    def work(report):
        result = checks.run(ask, lines, pages, request.source, request.received, today, request.spoken, report)
        return _dress(result, request.spoken, prepared, request.received)

    return _start(work)


@app.get("/api/jobs/{job_id}")
def job(job_id: str):
    found = _jobs.get(job_id)
    if not found:
        raise HTTPException(404, "This check has expired. Please start again.")
    return {k: v for k, v in found.items() if k in ("status", "progress", "result", "error")}


def _result(job_id: str) -> dict:
    result = _jobs.get(job_id, {}).get("result") or {}
    if "summary" not in result:
        raise HTTPException(404, "This check has expired. Please start again.")
    return result


@app.get("/api/jobs/{job_id}/translations/{language}")
def translations(job_id: str, language: Spoken):
    """The page asks for these after it has shown the result, and asks again until all are done, because a hard clause can take minutes."""
    result = _result(job_id)
    if result["prepared"]:
        return {"done": True, "texts": samples.translations(language)}
    _need_key()
    with _lock:  # two open pages must not pay twice
        known = _jobs[job_id].setdefault("translations", {})
        begin = language not in known
        state = known.setdefault(language, {"done": False, "texts": {}})
        if state["done"] and state.get("failed"):
            del known[language]  # the next visit to this language tries again
    if begin:
        def work():
            try:
                checks.translations(sarvam_api.ask, sarvam_api.translate, result["findings"], result["spoken"], language,
                                    state["texts"].__setitem__)
            except Exception:
                log.exception("translations failed")
                state["failed"] = True
            finally:
                state["done"] = True

        threading.Thread(target=work, daemon=True).start()
    return {"done": state["done"], "texts": dict(state["texts"])}


@app.post("/api/jobs/{job_id}/evidence")
async def evidence_file(
    job_id: str,
    letter: str = Form("", max_length=20_000),
    policy: list[UploadFile] = File([], max_length=MAX_PAGES),
    language: Heard = Form("en"),
):
    """The page sends the policy again, because we keep no copy of it."""
    result = _result(job_id)
    if policy:
        pdf = await _policy_pdf(policy)
    elif result["prepared"]:
        pdf = (samples.FOLDER / "policy.pdf").read_bytes()
    else:
        raise HTTPException(400, "We could not open these files. Add one PDF, or photos of the pages.")
    translated = _jobs[job_id].get("translations", {}).get(language, {}).get("texts", {})
    if result["prepared"] and language != "en":
        translated = samples.translations(language)
    try:
        made = await run_in_threadpool(evidence.make, result, pdf, letter, datetime.now(IST).date(), language, dict(translated))
    except Exception:
        log.exception("evidence failed")
        raise HTTPException(500, "Something went wrong on our side. Please try again.") from None
    return Response(made, media_type="application/pdf")


@app.get("/api/jobs/{job_id}/voice/{language}")
def voice(job_id: str, language: Heard, request: Request):
    """Speaks only summaries we wrote ourselves, so this cannot be used to read out any text."""
    text = _result(job_id)["summary"][language]
    if text == samples.spoken_text(language):
        return Response(samples.voice(language), media_type="audio/mpeg")
    voices = _jobs[job_id].setdefault("voices", {})
    if language not in voices:
        _need_key()
        _spend("voice", request)
        voices[language] = sarvam_api.speak(text, language)
    return Response(voices[language], media_type="audio/mpeg")


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
