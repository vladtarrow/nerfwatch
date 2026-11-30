"""Run the suite against one model and append one JSON line per attempt to results/."""

from __future__ import annotations

import json
import secrets
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from . import __version__
from .cost import Price
from .graders import GradeCache
from .providers import AttemptContext, Provider
from .suite import Suite
from .types import Grade, ProviderError, Reply, Task
from .util import SplitMix64, iso_utc, slugify, stable_seed, truncate_middle, utc_now

FATAL_STATUSES = {400, 401, 403, 404}


@dataclass
class RunSettings:
    repeats: int = 3
    concurrency: int = 4
    results_dir: Path = Path("results")
    save_responses: str = "failed"  # failed | all | none
    max_cost: float | None = None
    price: Price | None = None


@dataclass
class RunSummary:
    series: str
    run_id: str
    path: Path
    attempts: int = 0
    passed: int = 0
    errors: int = 0
    skipped: int = 0
    spent_usd: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    stopped: str = ""
    by_category: dict = field(default_factory=dict)

    @property
    def graded(self) -> int:
        return self.attempts - self.errors

    @property
    def score(self) -> float | None:
        return self.passed / self.graded if self.graded else None


def new_run_id(now: datetime) -> str:
    return now.strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(3)


def _tool_calls_json(reply: Reply) -> list:
    return [{"name": c.name, "arguments": c.arguments if c.arguments is not None else c.raw_arguments}
            for c in reply.tool_calls]


class Progress:
    def __init__(self, series: str, total: int, stream=None):
        self.series, self.total = series, total
        self.stream = stream or sys.stderr
        self.tty = hasattr(self.stream, "isatty") and self.stream.isatty()
        self.last = 0.0

    def update(self, s: RunSummary, final: bool = False) -> None:
        now = time.monotonic()
        if not final and now - self.last < (0.2 if self.tty else 15.0):
            return
        self.last = now
        line = (f"  {self.series}  {s.attempts}/{self.total}  passed {s.passed}  errors {s.errors}"
                f"  ${s.spent_usd:.4f}")
        if self.tty:
            self.stream.write("\r" + line.ljust(78) + ("\n" if final else ""))
        else:
            self.stream.write(line + "\n")
        self.stream.flush()


def run_series(provider: Provider, spec: str, series: str, suite: Suite, settings: RunSettings,
               clock: Callable[[], datetime] = utc_now, grade_cache: GradeCache | None = None,
               progress: Progress | None = None, run_id: str | None = None) -> RunSummary:
    started = clock()
    run_id = run_id or new_run_id(started)
    folder = Path(settings.results_dir) / slugify(series)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{run_id}.jsonl"
    summary = RunSummary(series=series, run_id=run_id, path=path)
    cache = grade_cache or GradeCache()
    lock = threading.Lock()
    stop = threading.Event()
    params = provider.params()
    provider_name = spec.partition(":")[0]

    jobs: list[tuple[int, Task]] = []
    for repeat in range(settings.repeats):
        order = list(suite.tasks)
        SplitMix64(stable_seed(run_id, repeat)).shuffle(order)
        jobs.extend((repeat, task) for task in order)

    progress = progress or Progress(series, len(jobs))
    out = open(path, "a", encoding="utf-8", newline="\n")

    def attempt(repeat: int, task: Task) -> None:
        if stop.is_set():
            with lock:
                summary.skipped += 1
            return
        now = clock()
        ctx = AttemptContext(run_id=run_id, repeat=repeat, day=now.date().isoformat())
        record = {
            "v": 1, "run": run_id, "ts": None, "series": series, "provider": provider_name,
            "model": provider.model, "suite": suite.version, "suite_hash": suite.hash,
            "task": task.id, "category": task.category, "repeat": repeat,
        }
        error = None
        reply = None
        try:
            reply = provider.complete(task, ctx)
        except ProviderError as exc:
            error = exc
        except Exception as exc:  # a bug or an unexpected response must not kill the whole run
            error = ProviderError(f"{type(exc).__name__}: {exc}")
        if reply is not None:
            try:
                grade = cache.grade(task, reply)
            except Exception as exc:  # an odd reply must not stop the run
                grade = Grade(False, f"grader error: {type(exc).__name__}: {str(exc)[:160]}")
            record.update({
                "pass": grade.passed, "detail": grade.detail, "error": None,
                "latency_ms": reply.latency_ms, "in_tokens": reply.input_tokens, "out_tokens": reply.output_tokens,
                "reasoning_tokens": reply.reasoning_tokens, "cost_usd": reply.cost_usd, "stop": reply.stop_reason,
                "served_model": reply.served_model, "served_by": reply.served_by,
            })
            keep = settings.save_responses == "all" or (settings.save_responses == "failed" and not grade.passed)
            if keep:
                record["response"] = truncate_middle(reply.text or "", 2000)
                if reply.tool_calls:
                    record["tool_calls"] = _tool_calls_json(reply)
        else:
            record.update({"pass": None, "detail": None, "error": str(error)[:500], "status": error.status})
        record["params"] = params
        record["nerfwatch"] = __version__
        if provider.synthetic:
            record["synthetic"] = True
        record["ts"] = iso_utc(clock())
        cost = 0.0
        if reply is not None:
            if reply.cost_usd is not None:
                cost = reply.cost_usd
            elif settings.price and reply.input_tokens is not None and reply.output_tokens is not None:
                cost = settings.price.cost(reply.input_tokens, reply.output_tokens)
        with lock:
            out.write(json.dumps(record, ensure_ascii=False) + "\n")
            out.flush()
            summary.attempts += 1
            summary.spent_usd += cost
            if reply is not None:
                summary.input_tokens += reply.input_tokens or 0
                summary.output_tokens += reply.output_tokens or 0
            cat = summary.by_category.setdefault(task.category, [0, 0])
            if reply is not None:
                cat[1] += 1
                if record["pass"]:
                    summary.passed += 1
                    cat[0] += 1
            else:
                summary.errors += 1
                if error.status in (401, 403):
                    summary.stopped = f"stopped: authentication failed ({error})"
                    stop.set()
                elif summary.errors == summary.attempts and summary.attempts >= 4 and error.status in FATAL_STATUSES:
                    summary.stopped = f"stopped: the first {summary.attempts} requests failed ({error})"
                    stop.set()
            if settings.max_cost is not None and summary.spent_usd > settings.max_cost and not stop.is_set():
                summary.stopped = f"stopped: spent ${summary.spent_usd:.4f}, over --max-cost ${settings.max_cost:.2f}"
                stop.set()
            progress.update(summary)

    try:
        if settings.concurrency <= 1:
            for repeat, task in jobs:
                attempt(repeat, task)
        else:
            with ThreadPoolExecutor(max_workers=settings.concurrency) as pool:
                for future in [pool.submit(attempt, r, t) for r, t in jobs]:
                    future.result()
    finally:
        out.close()
        progress.update(summary, final=True)
    if summary.attempts == 0 and path.exists() and path.stat().st_size == 0:
        path.unlink()
    return summary
