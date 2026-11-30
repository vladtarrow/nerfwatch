"""Google Gemini API (generateContent, raw HTTP)."""

from __future__ import annotations

import json

from ..types import Reply, Task, ToolCall
from .base import Provider

# Keys Gemini's function-declaration schema does not accept.
_UNSUPPORTED = {"additionalProperties", "uniqueItems", "$schema"}


def gemini_schema(schema):
    if isinstance(schema, dict):
        return {k: gemini_schema(v) for k, v in schema.items() if k not in _UNSUPPORTED}
    if isinstance(schema, list):
        return [gemini_schema(v) for v in schema]
    return schema


class GeminiProvider(Provider):
    name = "gemini"

    def __init__(self, model, options=None, *, base_url: str, api_key: str, **kw):
        super().__init__(model.removeprefix("models/"), options, **kw)
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    def default_max_tokens(self) -> int:
        return 16000

    def build_request(self, task: Task):
        generation = {"maxOutputTokens": self.max_tokens}
        if self.options.temperature is not None:
            generation["temperature"] = self.options.temperature
        if self.options.effort:
            generation["thinkingConfig"] = {"thinkingLevel": self.options.effort}
        body = {
            "systemInstruction": {"parts": [{"text": task.system}]},
            "contents": [{"role": "user", "parts": [{"text": task.prompt}]}],
            "generationConfig": generation,
        }
        if task.tools:
            body["tools"] = [{"functionDeclarations": [
                {"name": t["name"], "description": t["description"], "parameters": gemini_schema(t["parameters"])}
                for t in task.tools
            ]}]
        body.update(self.options.extra_body)
        headers = {"x-goog-api-key": self.api_key}
        return f"{self.base_url}/models/{self.model}:generateContent", headers, body

    def is_error_payload(self, data) -> bool:
        return not isinstance(data, dict) or "error" in data

    def parse_response(self, data: dict) -> Reply:
        usage = data.get("usageMetadata") or {}
        thoughts = usage.get("thoughtsTokenCount")
        output = usage.get("candidatesTokenCount")
        if output is not None or thoughts is not None:
            output = (output or 0) + (thoughts or 0)
        candidates = data.get("candidates") or []
        reply = Reply(
            input_tokens=usage.get("promptTokenCount"),
            output_tokens=output,
            reasoning_tokens=thoughts,
            served_model=data.get("modelVersion"),
        )
        if not candidates:
            reason = (data.get("promptFeedback") or {}).get("blockReason", "no candidates")
            reply.stop_reason = f"blocked: {reason}"
            return reply
        candidate = candidates[0]
        reply.stop_reason = candidate.get("finishReason")
        texts = []
        for part in (candidate.get("content") or {}).get("parts") or []:
            if "functionCall" in part:
                call = part["functionCall"]
                arguments = call.get("args") or {}
                reply.tool_calls.append(ToolCall(name=call.get("name", ""), arguments=arguments,
                                                 raw_arguments=json.dumps(arguments)))
            elif "text" in part and not part.get("thought"):
                texts.append(part["text"])
        reply.text = "".join(texts)
        return reply
