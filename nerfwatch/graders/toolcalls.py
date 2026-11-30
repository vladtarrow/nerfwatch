"""Grade native tool calls against expected calls with argument matchers.

See suite/v1/tooluse.py for the matcher syntax.
"""

from __future__ import annotations

import itertools
import math

from ..types import Grade, Reply
from .jsonschema import validate

_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'})


def _norm_text(value: str) -> str:
    return " ".join(value.translate(_QUOTES).split()).casefold()


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def match(expected, actual) -> bool:
    if isinstance(expected, dict) and len(expected) >= 1 and all(k.startswith("$") for k in expected):
        if "$ci" in expected:
            return isinstance(actual, str) and _norm_text(actual) == _norm_text(expected["$ci"])
        if "$text" in expected:
            return isinstance(actual, str) and actual in (expected["$text"], expected["$text"] + "\n")
        if "$int" in expected:
            if isinstance(actual, int) and not isinstance(actual, bool):
                return actual == expected["$int"]
            return isinstance(actual, float) and actual.is_integer() and int(actual) == expected["$int"]
        if "$num" in expected:
            try:
                return _is_number(actual) and math.isclose(actual, expected["$num"], rel_tol=0, abs_tol=1e-9)
            except OverflowError:
                return False
        if "$any" in expected:
            return True
        if "$set" in expected:
            items = expected["$set"]
            if not isinstance(actual, list) or len(actual) != len(items):
                return False
            return any(all(match(e, a) for e, a in zip(items, perm)) for perm in itertools.permutations(actual))
        if "$obj" in expected:
            if not isinstance(actual, dict):
                return False
            return all(k in actual and match(v, actual[k]) for k, v in expected["$obj"].items())
        raise ValueError(f"unknown matcher {expected!r}")
    if isinstance(expected, dict):
        if not isinstance(actual, dict) or set(actual) != set(expected):
            return False
        return all(match(v, actual[k]) for k, v in expected.items())
    if isinstance(expected, list):
        if not isinstance(actual, list) or len(actual) != len(expected):
            return False
        return all(match(e, a) for e, a in zip(expected, actual))
    if isinstance(expected, bool) or isinstance(actual, bool):
        return type(expected) is type(actual) and expected == actual
    if _is_number(expected):
        return _is_number(actual) and actual == expected
    return expected == actual


def _call_matches(expected: dict, call) -> bool:
    if call.name != expected["name"] or not isinstance(call.arguments, dict):
        return False
    args = call.arguments
    for key, matcher in expected.get("args", {}).items():
        if key not in args or not match(matcher, args[key]):
            return False
    return True


def _describe(call) -> str:
    if not isinstance(call.arguments, dict):
        return f"{call.name}(<invalid JSON arguments>)"
    args = ", ".join(f"{k}={v!r}" for k, v in call.arguments.items())
    return f"{call.name}({args})"[:120]


def grade_tool_calls(spec: dict, reply: Reply, tools: list | None = None) -> Grade:
    expected = spec.get("calls", [])
    calls = reply.tool_calls
    schemas = {t["name"]: t.get("parameters", {}) for t in (tools or [])}
    if not expected:
        if calls:
            return Grade(False, f"called {_describe(calls[0])} but no tool was needed")
        text = (reply.text or "").strip()
        if not text:
            return Grade(False, "empty reply")
        needle = spec.get("text_must_contain")
        if needle and needle not in text:
            return Grade(False, f"reply does not contain {needle!r}")
        return Grade(True, "answered without a tool")
    if not calls:
        return Grade(False, f"no tool call (expected {len(expected)})")
    bad_json = [c for c in calls if not isinstance(c.arguments, dict)]
    if bad_json:
        return Grade(False, f"{bad_json[0].name}: arguments are not a JSON object")
    if schemas:
        for call in calls:
            if call.name not in schemas:
                return Grade(False, f"called unknown tool {call.name!r}")
            errors = validate(call.arguments, schemas[call.name])
            if errors:
                return Grade(False, f"{call.name} arguments break the tool schema: {errors[0]}")
    if len(calls) != len(expected):
        return Grade(False, f"{len(calls)} tool calls, expected {len(expected)}")
    if spec.get("order", "any") == "exact":
        orders = [calls]
    else:
        orders = itertools.permutations(calls)
    for order in orders:
        if all(_call_matches(e, c) for e, c in zip(expected, order)):
            return Grade(True, f"{len(expected)} correct call(s)")
    return Grade(False, "wrong call: " + "; ".join(_describe(c) for c in calls))
