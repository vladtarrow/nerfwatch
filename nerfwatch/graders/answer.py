"""Grade answers given on a final 'ANSWER: ...' line (math and long-context tasks)."""

from __future__ import annotations

import re
from fractions import Fraction

from ..types import Grade, Reply

ANSWER_LINE = re.compile(
    r"^[ \t>*_#`-]*(?:final[ \t]+)?answer[ \t*_`]*[:：][ \t]*(.*?)[ \t]*$", re.IGNORECASE | re.MULTILINE
)
GROUPED = re.compile(r"(?<![\d.])-?\d{1,3}(?:[,\u2009\u202f\u00a0 ]\d{3})+(?:\.\d+)?(?![\d])")
NUMBER = re.compile(r"(?<![\d.])-?\d+(?:\.\d+)?(?:\s*/\s*-?\d+)?")
QUOTES = "\"'“”‘’«»`"


def extract_answer(text: str) -> str | None:
    """The value on the last 'ANSWER:' line, or None if there is none."""
    matches = ANSWER_LINE.findall(text or "")
    if not matches:
        return None
    value = matches[-1].strip()
    return value or None


def _clean(value: str) -> str:
    value = value.replace("\u2212", "-").replace("−", "-")
    value = re.sub(r"\\boxed\{(.*)\}", r"\1", value)
    value = re.sub(r"\\text\{(.*?)\}", r"\1", value)
    value = re.sub(r"\\d?frac\{(-?\d+)\}\{(-?\d+)\}", r"\1/\2", value)
    value = value.replace("$", "").replace("**", "").replace("__", "")
    return value.strip()


def number_token(value: str) -> str | None:
    """The answer number in value: after the last '=' or ':', parentheses removed, last number wins.

    "K-7: 37.9 kPa" -> 37.9, "F(90) is 2880067194370816120" -> 2880067194370816120,
    "249 zeros (from 1000!)" -> 249, "x*y*z = -6" -> -6.
    """
    value = _clean(value)
    for sep in ("=", ":"):
        if sep in value:
            value = value.rsplit(sep, 1)[1]
    value = re.sub(r"\([^()]*\)", " ", value)
    found = []
    for match in GROUPED.finditer(value):
        found.append((match.start(), re.sub(r"[,\u2009\u202f\u00a0 ]", "", match.group(0))))
    for match in NUMBER.finditer(value):
        if not any(start <= match.start() < start + len(tok) + 8 for start, tok in found):
            found.append((match.start(), match.group(0).replace(" ", "")))
    if not found:
        return None
    return max(found)[1]


def parse_number(value: str) -> Fraction | None:
    token = number_token(value)
    if token is None:
        return None
    try:
        return Fraction(token)
    except (ValueError, ZeroDivisionError):
        return None


def normalize_text(value: str) -> str:
    value = _clean(value).strip().strip(QUOTES).strip()
    value = value.rstrip(".。!！")
    value = value.strip(QUOTES).strip()
    return re.sub(r"\s+", " ", value).casefold()


def _contains(haystack: str, needle: str) -> bool:
    if not needle:
        return False
    pattern = r"(?<![0-9a-z])" + re.escape(needle) + r"(?![0-9a-z])"
    return re.search(pattern, haystack) is not None


def grade_answer(spec: dict, reply: Reply) -> Grade:
    raw = extract_answer(reply.text)
    if raw is None:
        return Grade(False, "no 'ANSWER:' line")
    kind = spec.get("kind", "text")
    expected = spec["answer"]
    if kind in ("int", "fraction", "number"):
        got = parse_number(raw)
        if got is None:
            return Grade(False, f"no number in answer {raw[:60]!r}")
        if got == Fraction(expected):
            token = number_token(raw) or ""
            if kind == "fraction" and "/" in token and Fraction(token).denominator != int(token.split("/")[1]):
                return Grade(False, f"{token} is not a reduced fraction")
            return Grade(True, f"answer {expected}")
        return Grade(False, f"expected {expected}, got {raw[:60]}")
    got_text = normalize_text(raw)
    want = normalize_text(expected)
    accepted = [want] + [normalize_text(a) for a in spec.get("accept", [])]
    if got_text in accepted:
        return Grade(True, f"answer {expected}")
    if spec.get("contains_ok") and any(_contains(got_text, a) for a in accepted):
        rejected = [r for r in spec.get("reject", []) if _contains(got_text, normalize_text(r))]
        if not rejected:
            return Grade(True, f"answer {expected}")
        return Grade(False, f"answer also names {rejected[0]!r}")
    return Grade(False, f"expected {expected!r}, got {raw[:60]!r}")
