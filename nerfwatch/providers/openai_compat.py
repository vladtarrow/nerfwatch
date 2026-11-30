"""OpenAI-compatible Chat Completions: OpenAI, OpenRouter, DeepSeek, Ollama, llama.cpp, vLLM, ..."""

from __future__ import annotations

import json

from ..types import Reply, Task, ToolCall
from .base import Provider


def _text(content) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):  # some servers return content parts
        return "".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type", "text") == "text")
    return str(content)


def parse_arguments(raw) -> tuple[object, str]:
    if isinstance(raw, dict):
        return raw, json.dumps(raw)
    raw = raw or ""
    if not raw.strip():
        return {}, raw
    try:
        return json.loads(raw), raw
    except ValueError:
        return None, raw


class OpenAICompatProvider(Provider):
    name = "openai-compatible"

    def __init__(self, model, options=None, *, base_url: str, api_key: str | None = None,
                 token_param: str = "max_tokens", flavor: str = "generic", max_tokens_default: int = 8000, **kw):
        super().__init__(model, options, **kw)
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.token_param = token_param
        self.flavor = flavor
        self._max_default = max_tokens_default

    def default_max_tokens(self) -> int:
        return self._max_default

    def build_request(self, task: Task):
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": task.system},
                {"role": "user", "content": task.prompt},
            ],
            self.token_param: self.max_tokens,
        }
        if task.tools:
            body["tools"] = [
                {"type": "function",
                 "function": {"name": t["name"], "description": t["description"], "parameters": t["parameters"]}}
                for t in task.tools
            ]
        if self.options.temperature is not None:
            body["temperature"] = self.options.temperature
        if self.options.effort:
            if self.flavor == "openrouter":
                body["reasoning"] = {"effort": self.options.effort}
            else:
                body["reasoning_effort"] = self.options.effort
        if self.flavor == "openrouter":
            body["usage"] = {"include": True}  # adds the real cost of each call to the response
        body.update(self.options.extra_body)
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        return f"{self.base_url}/chat/completions", headers, body

    def is_error_payload(self, data) -> bool:
        return not isinstance(data, dict) or not data.get("choices")

    def parse_response(self, data: dict) -> Reply:
        choice = data["choices"][0]
        message = choice.get("message") or {}
        calls = []
        for call in message.get("tool_calls") or []:
            function = call.get("function") or {}
            arguments, raw = parse_arguments(function.get("arguments"))
            calls.append(ToolCall(name=function.get("name", ""), arguments=arguments, raw_arguments=raw))
        usage = data.get("usage") or {}
        details = usage.get("completion_tokens_details") or {}
        cost = usage.get("cost")
        return Reply(
            text=_text(message.get("content")),
            tool_calls=calls,
            input_tokens=usage.get("prompt_tokens"),
            output_tokens=usage.get("completion_tokens"),
            reasoning_tokens=details.get("reasoning_tokens"),
            stop_reason=choice.get("finish_reason"),
            served_model=data.get("model"),
            served_by=data.get("provider") if isinstance(data.get("provider"), str) else None,
            cost_usd=float(cost) if isinstance(cost, (int, float)) else None,
        )
