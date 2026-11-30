"""An offline mock "model" for tests and demos. Every reply it produces is synthetic.

It answers each task with the task's reference reply (a pass) or one of its known
wrong replies (a fail), so the real graders run end to end. Profiles set the pass
rate per category; `mock:good>nerfed@2026-11-21` switches profile on that UTC day.
"""

from __future__ import annotations

import json
import math
import re

from ..types import ProviderError, Reply, Task
from ..util import SplitMix64, stable_seed
from .base import AttemptContext, ConfigError, Provider

PROFILES = {
    "perfect": {"rates": {"default": 1.0}},
    "good": {"rates": {"coding": 0.86, "math": 0.90, "instructions": 0.92, "long_context": 0.94, "tool_use": 0.93}},
    "nerfed": {"rates": {"coding": 0.60, "math": 0.80, "instructions": 0.84, "long_context": 0.72, "tool_use": 0.85},
               "token_factor": 0.6},
    "weak": {"rates": {"default": 0.55}},
    "flaky": {"rates": {"coding": 0.86, "math": 0.90, "instructions": 0.92, "long_context": 0.94, "tool_use": 0.93},
              "error_rate": 0.08},
    "broken": {"rates": {"default": 0.0}},
}

_SPEC = re.compile(r"^(?P<first>[a-z]+)(?:>(?P<second>[a-z]+)@(?P<day>\d{4}-\d{2}-\d{2}))?$")


def _logit(p: float) -> float:
    return math.log(p / (1 - p))


def _sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


class MockProvider(Provider):
    name = "mock"
    synthetic = True

    def __init__(self, model: str, options=None, **kw):
        super().__init__(model, options, **kw)
        match = _SPEC.match(model)
        if not match or match.group("first") not in PROFILES or (
                match.group("second") and match.group("second") not in PROFILES):
            raise ConfigError(
                f"unknown mock profile {model!r}; use one of {', '.join(PROFILES)}, "
                "optionally switching on a day, e.g. mock:good>nerfed@2026-11-21"
            )
        self.first = match.group("first")
        self.second = match.group("second")
        self.switch_day = match.group("day")

    def profile_for(self, day: str) -> str:
        if self.second and day and day >= self.switch_day:
            return self.second
        return self.first

    def pass_probability(self, task: Task, profile: str) -> float:
        rates = PROFILES[profile]["rates"]
        p = rates.get(task.category, rates.get("default", 0.5))
        if p <= 0.0 or p >= 1.0:
            return p
        # Tasks differ in difficulty: shift each one on the logit scale by a fixed amount.
        offset = SplitMix64(stable_seed("mock-difficulty", task.id)).random() * 2.4 - 1.2
        return _sigmoid(_logit(p) + offset)

    def complete(self, task: Task, ctx: AttemptContext | None = None) -> Reply:
        ctx = ctx or AttemptContext()
        profile = self.profile_for(ctx.day)
        settings = PROFILES[profile]
        rng = SplitMix64(stable_seed("mock", self.model, task.id, ctx.run_id, ctx.repeat))
        if rng.random() < settings.get("error_rate", 0.0):
            raise ProviderError("simulated HTTP 503 from the mock provider", status=503, retryable=True)
        passed = rng.random() < self.pass_probability(task, profile)
        if passed or not task.wrong:
            source = task.reference
        else:
            source = task.wrong[rng.below(len(task.wrong))]
        reply = Reply(text=source.text, tool_calls=list(source.tool_calls))
        prompt_chars = len(task.system) + len(task.prompt) + len(json.dumps(task.tools)) if task.tools else \
            len(task.system) + len(task.prompt)
        reply.input_tokens = prompt_chars // 4 + 8
        jitter = 0.8 + 0.4 * rng.random()
        reply.output_tokens = max(1, int(task.expected_output_tokens * settings.get("token_factor", 1.0) * jitter))
        reply.stop_reason = "stop"
        reply.served_model = f"mock-{profile}"
        reply.latency_ms = int(200 + 1800 * rng.random())
        return reply
