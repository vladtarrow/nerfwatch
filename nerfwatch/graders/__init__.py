"""Deterministic graders. No LLM judge anywhere: every verdict is reproducible."""

from __future__ import annotations

import hashlib
import threading

from ..types import Grade, Reply, Task
from .answer import grade_answer
from .checks import grade_checks
from .code import grade_code
from .toolcalls import grade_tool_calls


def grade(task: Task, reply: Reply) -> Grade:
    kind = task.grader["type"]
    if kind == "answer":
        return grade_answer(task.grader, reply)
    if kind == "checks":
        return grade_checks(task.grader, reply)
    if kind == "python_tests":
        return grade_code(task.grader, reply)
    if kind == "tool_calls":
        return grade_tool_calls(task.grader, reply, task.tools)
    raise ValueError(f"unknown grader type {kind!r}")


class GradeCache:
    """Identical replies to the same task get the same verdict; skip re-running their tests."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cache: dict[tuple[str, str], Grade] = {}

    @staticmethod
    def _key(task: Task, reply: Reply) -> tuple[str, str]:
        calls = [(c.name, repr(c.arguments)) for c in reply.tool_calls]
        digest = hashlib.sha256(repr((reply.text, calls)).encode("utf-8")).hexdigest()
        return task.id, digest

    def grade(self, task: Task, reply: Reply) -> Grade:
        key = self._key(task, reply)
        with self._lock:
            if key in self._cache:
                return self._cache[key]
        result = grade(task, reply)
        with self._lock:
            self._cache[key] = result
        return result
