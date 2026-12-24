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
MIN_QUOTE = 8


def plain(text: str) -> str:
    """Drop table markup but keep the words."""
    return re.sub(r"\s+", " ", html.unescape(_TAG.sub(" ", text))).strip()


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", plain(text)).translate(_QUOTES)
    return re.sub(r"\s+", " ", _INVISIBLE.sub("", text)).casefold().strip()


def contains(source: str, quote: str) -> bool:
    wanted = normalise(quote).strip("\"' ")
    return len(wanted) >= MIN_QUOTE and wanted in normalise(source)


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
