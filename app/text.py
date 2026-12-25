"""Find quotes and numbers in source text. Nothing here uses AI."""
import html
import re
import unicodedata

_TAG = re.compile(r"<[^>]+>")
_INVISIBLE = re.compile("[\u200b-\u200f\u2060\ufeff\u00ad]")
_QUOTES = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-"})
_NUMBER = re.compile(
    r"(?<![\d.,])(\d[\d,]*(?:\.\d+)?)\s*(lakhs?|lacs?|crores?|\u0c32\u0c15\u0c4d\u0c37\u0c32?|\u0c15\u0c4b\u0c1f)?",
    re.I,
)
_ROW_END = re.compile(r"</tr>", re.I)
# A full stop ends a sentence, except after a short form such as Rs. or No.
_SENTENCE_END = re.compile(r"(?<!\bRs)(?<!\bNo)(?<!\bSec)(?<=[.?!\u0964])\s+", re.I)


def plain(text: str) -> str:
    """Drop table markup but keep the words."""
    return re.sub(r"\s+", " ", html.unescape(_TAG.sub(" ", text))).strip()


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", plain(text)).translate(_QUOTES)
    return re.sub(r"\s+", " ", _INVISIBLE.sub("", text)).casefold().strip()


def pieces(text: str, shortest: int, longest: int) -> list[str]:
    """Split text between sentences. Short sentences stay with the one before; longest is a target, not a hard limit."""
    found = []
    for sentence in _SENTENCE_END.split(plain(text)):
        if found and (len(sentence) < shortest or len(found[-1]) < shortest) and len(found[-1]) + len(sentence) < longest:
            found[-1] += " " + sentence
        elif sentence:
            found.append(sentence)
    return found


def passages(text: str) -> list[str]:
    """Split one block of a policy: a table into its rows, a long paragraph into parts of about 400 characters."""
    if _ROW_END.search(text):
        return [row for row in map(plain, _ROW_END.split(text)) if row]
    return pieces(text, 400, 400)


def numbers(text: str) -> set[float]:
    """Read numbers, including Indian commas (1,00,000) and lakh or crore."""
    found = set()
    for digits, unit in _NUMBER.findall(normalise(text)):
        value = float(digits.replace(",", ""))
        unit = unit.lower()
        if unit.startswith("la") or unit.startswith("\u0c32"):
            value *= 100_000
        elif unit:
            value *= 10_000_000
        found.add(value)
    return found
