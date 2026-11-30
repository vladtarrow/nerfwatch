"""Anthropic Messages API (raw HTTP, no SDK, so the exact request is part of what we pin)."""

from __future__ import annotations

import json
import os

from ..types import Reply, Task, ToolCall
from .base import Provider

DEFAULT_VERSION = "2026-10-21"


class AnthropicProvider(Provider):
    name = "anthropic"

    def __init__(self, model, options=None, *, base_url: str, api_key: str, version: str | None = None, **kw):
        super().__init__(model, options, **kw)
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.version = version or os.environ.get("NERFWATCH_ANTHROPIC_VERSION") or DEFAULT_VERSION
        if self.options.temperature is not None and self.version != "2023-06-01":
            self.warnings.append(
                f"anthropic-version {self.version} rejects temperature; not sending it "
                "(set NERFWATCH_ANTHROPIC_VERSION=2023-06-01 for older models that accept it)"
            )

    def default_max_tokens(self) -> int:
        return 16000

    def params(self) -> dict:
        out = super().params()
        out["anthropic_version"] = self.version
        if self.options.temperature is not None and self.version != "2023-06-01":
            out.pop("temperature", None)
        return out

    def build_request(self, task: Task):
        body = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": task.system,
            "messages": [{"role": "user", "content": task.prompt}],
        }
        if task.tools:
            body["tools"] = [
                {"name": t["name"], "description": t["description"], "input_schema": t["parameters"]}
                for t in task.tools
            ]
        if self.options.temperature is not None and self.version == "2023-06-01":
            body["temperature"] = self.options.temperature
        if self.options.effort:
            body["output_config"] = {"effort": self.options.effort}
        body.update(self.options.extra_body)
        headers = {"x-api-key": self.api_key, "anthropic-version": self.version}
        return f"{self.base_url}/v1/messages", headers, body

    def is_error_payload(self, data) -> bool:
        return not isinstance(data, dict) or data.get("type") == "error" or "content" not in data

    def parse_response(self, data: dict) -> Reply:
        texts, calls = [], []
        for block in data.get("content") or []:
            kind = block.get("type")
            if kind == "text":
                texts.append(block.get("text", ""))
            elif kind == "tool_use":
                arguments = block.get("input")
                calls.append(ToolCall(name=block.get("name", ""), arguments=arguments,
                                      raw_arguments=json.dumps(arguments)))
        usage = data.get("usage") or {}
        input_tokens = usage.get("input_tokens")
        if input_tokens is not None:
            input_tokens += (usage.get("cache_creation_input_tokens") or 0) + (usage.get("cache_read_input_tokens") or 0)
        return Reply(
            text="".join(texts),
            tool_calls=calls,
            input_tokens=input_tokens,
            output_tokens=usage.get("output_tokens"),
            stop_reason=data.get("stop_reason"),
            served_model=data.get("model"),
        )
