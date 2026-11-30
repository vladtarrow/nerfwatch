"""Versioned test suites.

A suite version is frozen once released: its tasks, prompts, tools and grading
rules never change. Any change, however small, ships as a new version, so results
from different versions are never mixed in one comparison. `Suite.hash` covers
everything sent to the model and every grading rule; the test suite pins it.
"""

from __future__ import annotations

import fnmatch
from dataclasses import dataclass, field

from ..types import Task
from ..util import canonical_json, sha256_text

# Bump when grading code changes in a way that could change a verdict.
GRADER_VERSION = 1

CATEGORIES = ("coding", "math", "instructions", "long_context", "tool_use")


@dataclass
class Suite:
    version: str
    tasks: list[Task]
    _hash: str = field(default="", repr=False)

    @property
    def hash(self) -> str:
        if not self._hash:
            payload = {
                "version": self.version,
                "grader_version": GRADER_VERSION,
                "tasks": [t.spec() for t in self.tasks],
            }
            self._hash = sha256_text(canonical_json(payload))
        return self._hash

    def categories(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for task in self.tasks:
            counts[task.category] = counts.get(task.category, 0) + 1
        return counts

    def select(self, only=None, skip=None, patterns=None) -> "Suite":
        """A filtered view; results keep the full suite's hash and version."""
        only = set(only or [])
        skip = set(skip or [])
        tasks = []
        for task in self.tasks:
            if only and task.category not in only:
                continue
            if task.category in skip:
                continue
            if patterns and not any(fnmatch.fnmatchcase(task.id, p) for p in patterns):
                continue
            tasks.append(task)
        view = Suite(self.version, tasks)
        view._hash = self.hash
        return view

    def get(self, task_id: str) -> Task:
        for task in self.tasks:
            if task.id == task_id:
                return task
        raise KeyError(task_id)


_CACHE: dict[str, Suite] = {}

LATEST = "v1"
VERSIONS = ("v1",)


def load_suite(version: str = LATEST) -> Suite:
    if version not in VERSIONS:
        raise ValueError(f"unknown suite version {version!r}; known: {', '.join(VERSIONS)}")
    if version not in _CACHE:
        from . import v1

        _CACHE[version] = Suite(version, v1.build())
    return _CACHE[version]
