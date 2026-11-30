"""Suite v1: 78 deterministic, auto-graded tasks in five categories. Frozen."""

from __future__ import annotations

from . import coding, instructions, longctx, mathtasks, tooluse


def build():
    tasks = []
    tasks += coding.tasks()
    tasks += mathtasks.tasks()
    tasks += instructions.tasks()
    tasks += longctx.tasks()
    tasks += tooluse.tasks()
    ids = [t.id for t in tasks]
    if len(ids) != len(set(ids)):
        raise RuntimeError("duplicate task ids in suite v1")
    return tasks
