"""A made-up sale and policy, so the app can be tried without a Sarvam key."""
import json
from pathlib import Path

FOLDER = Path(__file__).parent.parent / "samples"


def _load(name):
    return json.loads((FOLDER / name).read_text("utf-8"))


def conversation() -> list[dict]:
    return _load("conversation.json")


def pages() -> list[dict]:
    return _load("policy_pages.json")


def ask(name, system, user, schema) -> dict:
    """Answers written by hand, in the format we ask Sarvam 105B for."""
    return _load("handwritten_answers.json")[name]
