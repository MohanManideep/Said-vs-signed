"""A made-up sale and policy, so the app can be tried without a Sarvam key.

Every language has its own call in samples/<language>, read by two Bulbul voices. What Saaras v4 heard, what Sarvam 105B answered
and what Bulbul said about the result are saved beside it by evals/record.py.
"""
import json
from datetime import date
from functools import lru_cache
from pathlib import Path

from . import checks

FOLDER = Path(__file__).parent.parent / "samples"


def _load(name):
    return json.loads((FOLDER / name).read_text("utf-8"))


def call(language: str = "te") -> Path:
    return FOLDER / language / "call.mp3"


def conversation(language: str = "te") -> list[dict]:
    return _load(f"{language}/conversation.json")


def pages() -> list[dict]:
    return _load("policy_pages.json")


def answers(language: str = "te"):
    """Stands in for sarvam_api.ask, with the saved answers."""
    saved = _load(f"{language}/answers.json")
    return lambda name, system, user, schema, think=False: saved[name]


@lru_cache
def result(language: str) -> dict:
    """What the app says about the sample, without the dates."""
    return checks.run(answers(language), conversation(language), pages(), "recording", None, date.today(), language)


def translations(language: str) -> dict:
    return _load("translations.json")[language]


def spoken_text(language: str) -> str:
    return (FOLDER / language / "summary.txt").read_text("utf-8").strip()


def voice(language: str) -> bytes:
    return (FOLDER / language / "summary.mp3").read_bytes()
