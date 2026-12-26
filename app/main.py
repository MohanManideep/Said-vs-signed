import logging
import os
import threading
import time
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import checks, samples, sarvam_api, wording

log = logging.getLogger("said-vs-signed")
app = FastAPI(title="Said vs Signed")
IST = sarvam_api.IST
STATIC = Path(__file__).parent.parent / "static"
MAX_UPLOAD = 50 * 1024 * 1024
MAX_PAGES = 100
MAX_MINUTES = 20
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


def _spend(kind: str, request: Request):
    """Share the day between visitors. sarvam_api.budget is the hard stop, because it counts rupees."""
    # The host's proxy adds the visitor's address. A visitor can fake it, but still cannot pass the other two limits.
    visitor = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "")
    _count(f"{kind} {visitor}", int(os.environ.get("SVS_VISITOR_LIMIT", "5")))
    _count(kind, int(os.environ.get("SVS_DAILY_LIMIT", "30")))
    try:
        sarvam_api.budget.check()
    except sarvam_api.SarvamError as error:
        raise HTTPException(429, str(error)) from None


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


@app.get("/api/sample/call.mp3")
def sample_call():
    return FileResponse(samples.FOLDER / "call.mp3", media_type="audio/mpeg")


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
):
    _need_key()
    files = [await _read_upload(file) for file in policy]
    if sum(map(len, files)) > MAX_UPLOAD:
        raise HTTPException(413, "This file is larger than 50 MB.")
    if len(files) == 1 and b"%PDF" in files[0][:1024]:
        pdf = files[0]
    else:
        try:
            pdf = await run_in_threadpool(sarvam_api.pdf_from_photos, files)
        except Exception:
            raise HTTPException(400, "We could not open these files. Add one PDF, or photos of the pages.") from None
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
def check(request: CheckRequest, visit: Request):
    today = datetime.now(IST).date()
    if request.received and request.received > today:
        raise HTTPException(400, "The date you received the policy cannot be in the future.")
    data = request.model_dump()
    unchanged = [x["text"] for x in data["lines"]] == [x["text"] for x in samples.conversation()]
    if request.sample and (unchanged or not sarvam_api.has_key()):
        # The saved answers fit only the unchanged sample. They cost nothing, so the sample always works.
        lines, pages, ask = samples.conversation(), samples.pages(), samples.ask
    else:
        _need_key()
        _spend("check", visit)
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
def voice(job_id: str, request: Request):
    """Speaks only summaries we wrote ourselves, so this cannot be used to read out any text."""
    found = _jobs.get(job_id) or {}
    result = found.get("result") or {}
    if "summary" not in result:
        raise HTTPException(404, "This check has expired. Please start again.")
    if "voice" not in found and result["summary"]["te"] == samples.spoken_text():
        found["voice"] = samples.voice()
    if "voice" not in found:
        _need_key()
        _spend("voice", request)
        found["voice"] = sarvam_api.speak(result["summary"]["te"])
    return Response(found["voice"], media_type="audio/mpeg")


app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
