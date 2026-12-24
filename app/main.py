import logging
import os
import threading
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import checks, samples, sarvam_api, wording

log = logging.getLogger("said-vs-signed")
app = FastAPI(title="Said vs Signed")
IST = timezone(timedelta(hours=5, minutes=30))
STATIC = Path(__file__).parent.parent / "static"
MAX_UPLOAD = 50 * 1024 * 1024
MAX_PAGES = 100
KEEP_SECONDS = 3600
AUDIO = {".mp3", ".wav", ".m4a", ".mp4", ".aac", ".ogg", ".opus", ".webm", ".amr", ".flac"}

# Results live in memory for an hour. Nothing is written to a database.
_jobs: dict[str, dict] = {}
_lock = threading.Lock()


def _start(work) -> dict:
    job_id = uuid.uuid4().hex
    with _lock:
        for old in [k for k, v in _jobs.items() if time.time() - v["created"] > KEEP_SECONDS]:
            del _jobs[old]
        _jobs[job_id] = {"status": "running", "created": time.time()}

    def run():
        try:
            update = {"status": "done", "result": work()}
        except (sarvam_api.SarvamError, checks.TooLong) as error:
            update = {"status": "failed", "error": str(error)}
        except Exception:
            log.exception("job failed")
            update = {"status": "failed", "error": "Something went wrong on our side. Please try again."}
        with _lock:
            if job_id in _jobs:
                _jobs[job_id].update(update)

    threading.Thread(target=run, daemon=True).start()
    return {"job": job_id}


_spent: dict[str, tuple[date, int]] = {}


def _spend(kind: str):
    """Stop a public site from using up the Sarvam credit in one day."""
    today, limit = datetime.now(IST).date(), int(os.environ.get("SVS_DAILY_LIMIT", "30"))
    with _lock:
        day, used = _spent.get(kind, (today, 0))
        used = used if day == today else 0
        if used >= limit:
            raise HTTPException(429, "We have reached today's limit. Please come back tomorrow, or try the sample.")
        _spent[kind] = (today, used + 1)


def _need_key():
    if not sarvam_api.has_key():
        raise HTTPException(503, "Add a Sarvam API key to check your own files. You can try the sample without one.")


async def _read_upload(upload: UploadFile) -> bytes:
    data = await upload.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "This file is larger than 50 MB.")
    return data


@app.get("/api/status")
def status():
    return {"live": sarvam_api.has_key()}


@app.get("/api/sample")
def sample():
    today = datetime.now(IST).date()
    return {
        "lines": samples.conversation(),
        "pages": samples.pages(),
        "source": "recording",
        "received": (today - timedelta(days=4)).isoformat(),
    }


@app.get("/api/sample/policy.pdf")
def sample_policy():
    return FileResponse(samples.FOLDER / "policy.pdf", media_type="application/pdf")


@app.post("/api/read")
async def read(
    policy: UploadFile = File(),
    audio: UploadFile | None = File(None),
    source: Literal["recording", "retelling"] = Form("recording"),
    typed: str = Form("", max_length=20_000),
):
    _need_key()
    pdf = await _read_upload(policy)
    try:
        count = sum(size for _, size, _ in sarvam_api.split_pdf(pdf))
    except Exception:
        raise HTTPException(400, "We could not open this PDF. If it has a password, remove it first.") from None
    if not 0 < count <= MAX_PAGES:
        raise HTTPException(400, f"The policy must have between 1 and {MAX_PAGES} pages.")
    sound, suffix = None, ""
    if audio and audio.filename:
        suffix = Path(audio.filename).suffix.lower()
        if suffix not in AUDIO:
            raise HTTPException(400, "We cannot read this kind of audio file.")
        sound = await _read_upload(audio)
    elif not typed.strip():
        raise HTTPException(400, "Add a recording, or tell us what the agent promised.")
    _spend("read")

    def work():
        if sound:
            lines = sarvam_api.transcribe(sound, suffix, 2 if source == "recording" else 1)
        else:
            texts = [t.strip() for t in typed.splitlines() if t.strip()]
            lines = [{"id": f"L{i}", "speaker": "", "start": None, "end": None, "text": t} for i, t in enumerate(texts, 1)]
        return {"lines": lines, "pages": sarvam_api.read_policy(pdf), "source": source if sound else "retelling"}

    return _start(work)


class Line(BaseModel):
    id: str = Field(max_length=20)
    speaker: str = Field("", max_length=40)
    start: float | None = None
    end: float | None = None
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
    received: date | None = None
    sample: bool = False


@app.post("/api/check")
def check(request: CheckRequest):
    today = datetime.now(IST).date()
    if request.received and request.received > today:
        raise HTTPException(400, "The date you received the policy cannot be in the future.")
    data = request.model_dump()
    if request.sample and not sarvam_api.has_key():
        # The prepared answers fit only the prepared sample.
        lines, pages, ask = samples.conversation(), samples.pages(), samples.ask
    else:
        _need_key()
        _spend("check")
        lines, pages, ask = data["lines"], data["pages"], sarvam_api.ask

    def work():
        result = checks.run(ask, lines, pages, request.source, request.received, today)
        for finding in result["findings"]:
            finding["headline"] = wording.headline(finding)
        result["summary"] = wording.summary(result)
        result["letter"] = wording.letter(result, request.received, today)
        result["prepared"] = ask is samples.ask
        return result

    return _start(work)


@app.get("/api/jobs/{job_id}")
def job(job_id: str):
    found = _jobs.get(job_id)
    if not found:
        raise HTTPException(404, "This check has expired. Please start again.")
    return {k: v for k, v in found.items() if k in ("status", "result", "error")}


@app.get("/api/jobs/{job_id}/voice")
def voice(job_id: str):
    """Speaks only summaries we wrote ourselves, so this cannot be used to read out any text."""
    _need_key()
    found = _jobs.get(job_id) or {}
    result = found.get("result") or {}
    if "summary" not in result:
        raise HTTPException(404, "This check has expired. Please start again.")
    if "voice" not in found:
        _spend("voice")
        found["voice"] = sarvam_api.speak(result["summary"]["te"])
    return Response(found["voice"], media_type="audio/mpeg")


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
