"""Objective instruction-following checks. A task passes only if every check passes."""

from __future__ import annotations

import json
import re

from ..types import Grade, Reply
from .jsonschema import validate

WORD = re.compile(r"[^\W_]+(?:['’-][^\W_]+)*")


def words(text: str) -> list[str]:
    return WORD.findall(text)


def _lines(text: str) -> list[str]:
    return [line.rstrip() for line in text.strip().splitlines()]


def _word_pattern(word: str, prefix: bool = False) -> re.Pattern:
    tail = "" if prefix else r"(?![^\W_])"
    return re.compile(r"(?<![^\W_])" + re.escape(word) + tail, re.IGNORECASE)


class _Context:
    def __init__(self, text: str):
        self.text = text
        self._json = None
        self._json_error = None
        self._parsed = False

    def json(self):
        if not self._parsed:
            self._parsed = True
            try:
                self._json = json.loads(self.text.strip())
            except (ValueError, RecursionError) as exc:
                self._json_error = f"not valid JSON: {str(exc)[:80]}"
        return self._json, self._json_error


def _check(check: dict, ctx: _Context) -> str | None:
    """Return None when the check passes, else a short reason."""
    text = ctx.text
    kind = check["check"]
    if kind == "json":
        value, error = ctx.json()
        if error:
            return error
        if "schema" in check:
            errors = validate(value, check["schema"])
            if errors:
                return "; ".join(errors[:2])
        if "equals" in check and value != check["equals"]:
            return "JSON content differs from the expected value"
        if "equals" in check and json.dumps(value, sort_keys=True) != json.dumps(check["equals"], sort_keys=True):
            return "JSON content differs from the expected value"
        return None
    if kind == "json_sorted":
        value, error = ctx.json()
        if error or not isinstance(value, list):
            return error or "not a JSON array"
        try:
            keys = [item[check["key"]] for item in value]
            ordered = sorted(keys, reverse=check.get("descending", False))
        except (KeyError, TypeError):
            return f"cannot sort by {check['key']!r}"
        return None if keys == ordered else f"not sorted by {check['key']}"
    if kind == "json_unique":
        value, error = ctx.json()
        if error or not isinstance(value, list):
            return error or "not a JSON array"
        try:
            keys = [json.dumps(item[check["key"]], sort_keys=True) for item in value]
        except (KeyError, TypeError):
            return f"missing {check['key']!r}"
        return None if len(keys) == len(set(keys)) else f"duplicate {check['key']}"
    if kind == "min_words":
        count = len(words(text))
        return None if count >= check["n"] else f"{count} words, need at least {check['n']}"
    if kind == "max_words":
        count = len(words(text))
        return None if count <= check["n"] else f"{count} words, limit {check['n']}"
    if kind == "max_chars":
        count = len(text.strip())
        return None if count <= check["n"] else f"{count} characters, limit {check['n']}"
    if kind == "line_count":
        lines = _lines(text)
        if any(not line.strip() for line in lines):
            return "contains blank lines"
        return None if len(lines) == check["n"] else f"{len(lines)} lines, need {check['n']}"
    if kind == "lines_match":
        pattern = re.compile(check["pattern"])
        bad = [line for line in _lines(text) if line.strip() and not pattern.search(line)]
        return None if not bad else f"line does not match {check['pattern']!r}: {bad[0][:50]!r}"
    if kind == "lines_not_match":
        pattern = re.compile(check["pattern"])
        bad = [line for line in _lines(text) if pattern.search(line)]
        return None if not bad else f"line matches forbidden {check['pattern']!r}: {bad[0][:50]!r}"
    if kind == "lines_sorted":
        lines = [line for line in _lines(text) if line.strip()]
        return None if lines == sorted(lines) else "lines are not in alphabetical order"
    if kind == "lines_unique":
        lines = [line for line in _lines(text) if line.strip()]
        return None if len(lines) == len(set(lines)) else "duplicate lines"
    if kind == "forbidden_words":
        for word in check["words"]:
            match = _word_pattern(word, prefix=True).search(text)
            if match:
                return f"uses forbidden word {match.group(0)!r}"
        return None
    if kind == "required_words":
        for word, minimum in check["words"].items():
            count = len(_word_pattern(word).findall(text))
            if count < minimum:
                return f"{word!r} used {count} times, need {minimum}"
        return None
    if kind == "no_uppercase":
        upper = [c for c in text if c.isupper()]
        return None if not upper else f"contains uppercase letter {upper[0]!r}"
    if kind == "starts_with":
        return None if text.strip().startswith(check["text"]) else f"does not start with {check['text']!r}"
    if kind == "ends_with":
        return None if text.strip().endswith(check["text"]) else f"does not end with {check['text']!r}"
    if kind == "not_contains":
        for needle in check["texts"]:
            if needle in text:
                return f"contains {needle!r}"
        return None
    if kind == "exact":
        return None if text.strip() == check["text"] else f"expected exactly {check['text']!r}"
    if kind == "regex_count":
        found = re.findall(check["pattern"], text)
        count = len(set(found)) if check.get("distinct") else len(found)
        if check.get("distinct") and len(found) != len(set(found)):
            return "repeated match"
        return None if count == check["count"] else f"{count} matches of {check['pattern']!r}, need {check['count']}"
    if kind == "char_count":
        count = text.count(check["char"])
        return None if count == check["count"] else f"{count} x {check['char']!r}, need {check['count']}"
    if kind == "single_paragraph":
        return None if re.search(r"\n[ \t]*\n", text.strip()) is None else "more than one paragraph"
    if kind == "paragraphs":
        parts = [p for p in re.split(r"\n[ \t]*\n", text.strip()) if p.strip()]
        if len(parts) != check["n"]:
            return f"{len(parts)} paragraphs, need {check['n']}"
        for part, first in zip(parts, check["first_words"]):
            found = words(part)
            if not found or found[0] != first:
                return f"paragraph starts with {found[0] if found else ''!r}, need {first!r}"
        return None
    if kind == "markdown_table":
        return _markdown_table(text, check)
    raise ValueError(f"unknown check {kind!r}")


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip()[1:-1].split("|")]


def _markdown_table(text: str, check: dict) -> str | None:
    lines = [line for line in _lines(text) if line.strip()]
    if len(lines) < 2:
        return "no table"
    for line in lines:
        stripped = line.strip()
        if not (stripped.startswith("|") and stripped.endswith("|")):
            return f"line is not a table row: {stripped[:50]!r}"
    header = _cells(lines[0])
    if header != check["columns"]:
        return f"columns are {header}, need {check['columns']}"
    separator = _cells(lines[1])
    if len(separator) != len(header) or not all(re.fullmatch(r":?-+:?", c) for c in separator):
        return "missing separator row"
    rows = [_cells(line) for line in lines[2:]]
    if len(rows) != check["rows"]:
        return f"{len(rows)} data rows, need {check['rows']}"
    for row in rows:
        if len(row) != len(header):
            return f"row has {len(row)} cells, need {len(header)}"
        for column, pattern in check.get("column_patterns", {}).items():
            cell = row[header.index(column)]
            if not re.fullmatch(pattern, cell):
                return f"{column} cell {cell!r} does not match {pattern!r}"
    return None


def grade_checks(spec: dict, reply: Reply) -> Grade:
    ctx = _Context(reply.text or "")
    failures = []
    for check in spec["checks"]:
        reason = _check(check, ctx)
        if reason:
            failures.append(reason)
    total = len(spec["checks"])
    if failures:
        return Grade(False, f"{total - len(failures)}/{total} checks: " + "; ".join(failures[:2]))
    return Grade(True, f"{total}/{total} checks")
