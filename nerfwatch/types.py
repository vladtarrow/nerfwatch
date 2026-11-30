"""Data types shared by the suite, the graders, the providers and the runner."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ToolCall:
    name: str
    # None when the model produced arguments that are not valid JSON.
    arguments: Any
    raw_arguments: str = ""


@dataclass
class Reply:
    """What a provider returned for one task, normalised across APIs."""

    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    input_tokens: int | None = None
    output_tokens: int | None = None
    reasoning_tokens: int | None = None
    stop_reason: str | None = None
    served_model: str | None = None
    served_by: str | None = None
    latency_ms: int | None = None
    cost_usd: float | None = None


@dataclass
class Grade:
    passed: bool
    detail: str


@dataclass
class Task:
    id: str
    category: str
    title: str
    prompt: str
    grader: dict
    system: str
    tools: list = field(default_factory=list)
    # A reply that must pass and replies that must fail; used by `nerfwatch suite
    # validate`, the tests and the mock provider. They are never sent to a model.
    reference: Reply | None = None
    wrong: list = field(default_factory=list)
    expected_output_tokens: int = 300

    def spec(self) -> dict:
        """Everything that defines the task for hashing: what is sent and how it is graded."""
        return {
            "id": self.id,
            "category": self.category,
            "system": self.system,
            "prompt": self.prompt,
            "tools": self.tools,
            "grader": self.grader,
        }


class ProviderError(Exception):
    """A request failed after retries; the attempt is recorded as an error, not a fail."""

    def __init__(self, message: str, status: int | None = None, retryable: bool = False):
        super().__init__(message)
        self.status = status
        self.retryable = retryable
