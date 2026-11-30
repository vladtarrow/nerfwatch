"""Provider base class: request building is per API, retries and timing are shared."""

from __future__ import annotations

import json
import random
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from http.client import HTTPException

from .. import __version__
from ..types import ProviderError, Reply, Task

RETRY_STATUSES = {408, 409, 425, 429, 500, 502, 503, 504, 520, 521, 522, 523, 524, 529}


class ConfigError(Exception):
    """A provider cannot be used as configured (missing key, unknown name, ...)."""


@dataclass
class CallOptions:
    max_tokens: int | None = None  # None: the provider's default
    temperature: float | None = None  # None: not sent, the provider's default sampling applies
    effort: str | None = None  # None: not sent
    extra_body: dict = field(default_factory=dict)
    timeout_s: float = 600.0
    retries: int = 4


@dataclass
class AttemptContext:
    """Per-attempt information. Real providers ignore it; the mock provider uses it."""

    run_id: str = ""
    repeat: int = 0
    day: str = ""


def post_json(url: str, headers: dict, body: dict, timeout: float):
    """POST JSON with the standard library. Returns (status, parsed JSON or None, text, headers)."""
    data = json.dumps(body).encode("utf-8")
    all_headers = {"Content-Type": "application/json", "User-Agent": f"nerfwatch/{__version__}"}
    all_headers.update(headers)
    request = urllib.request.Request(url, data=data, headers=all_headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw, status, resp_headers = response.read(), response.status, dict(response.headers.items())
    except urllib.error.HTTPError as exc:
        raw, status = exc.read(), exc.code
        resp_headers = dict(exc.headers.items()) if exc.headers else {}
    text = raw.decode("utf-8", "replace")
    try:
        parsed = json.loads(text)
    except ValueError:
        parsed = None
    return status, parsed, text, resp_headers


NETWORK_ERRORS = (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, HTTPException, OSError)


def _header(headers: dict, name: str):
    for key, value in headers.items():
        if key.lower() == name.lower():
            return value
    return None


def _retry_after(headers: dict) -> float | None:
    value = _header(headers, "retry-after")
    try:
        return min(120.0, max(0.0, float(value)))
    except (TypeError, ValueError):
        return None


def _error_snippet(text: str, data) -> str:
    if isinstance(data, dict):
        err = data.get("error")
        if isinstance(err, dict):
            return str(err.get("message") or err)[:300]
        if err:
            return str(err)[:300]
    return " ".join(text.split())[:300]


class Provider:
    name = "base"
    synthetic = False

    def __init__(self, model: str, options: CallOptions | None = None, *, transport=None, sleep=time.sleep):
        self.model = model
        self.options = options or CallOptions()
        self.transport = transport or post_json
        self.sleep = sleep
        self.warnings: list[str] = []

    # --- implemented per API -------------------------------------------------
    def build_request(self, task: Task) -> tuple[str, dict, dict]:
        raise NotImplementedError

    def parse_response(self, data: dict) -> Reply:
        raise NotImplementedError

    def is_error_payload(self, data) -> bool:
        return not isinstance(data, dict) or "error" in data

    def default_max_tokens(self) -> int:
        return 8000

    # --- shared ----------------------------------------------------------------
    @property
    def max_tokens(self) -> int:
        return self.options.max_tokens or self.default_max_tokens()

    def params(self) -> dict:
        """Settings recorded with every result, so changed settings are visible later."""
        out = {"max_tokens": self.max_tokens}
        if self.options.temperature is not None:
            out["temperature"] = self.options.temperature
        if self.options.effort:
            out["effort"] = self.options.effort
        if self.options.extra_body:
            out["extra_body"] = self.options.extra_body
        return out

    def complete(self, task: Task, ctx: AttemptContext | None = None) -> Reply:
        url, headers, body = self.build_request(task)
        attempt = 0
        while True:
            started = time.monotonic()
            try:
                status, data, text, resp_headers = self.transport(url, headers, body, self.options.timeout_s)
            except NETWORK_ERRORS as exc:
                if attempt < self.options.retries:
                    self._backoff(attempt, None)
                    attempt += 1
                    continue
                raise ProviderError(f"network error: {type(exc).__name__}: {exc}", retryable=True) from None
            latency_ms = int((time.monotonic() - started) * 1000)
            if status == 200 and not self.is_error_payload(data):
                try:
                    reply = self.parse_response(data)
                except (KeyError, IndexError, TypeError, ValueError) as exc:
                    raise ProviderError(f"unexpected response shape: {type(exc).__name__}: {exc}") from None
                reply.latency_ms = latency_ms
                return reply
            retryable = status in RETRY_STATUSES or (status == 200 and data is not None)
            if retryable and attempt < self.options.retries:
                self._backoff(attempt, _retry_after(resp_headers))
                attempt += 1
                continue
            raise ProviderError(f"HTTP {status}: {_error_snippet(text, data)}", status=status, retryable=retryable)

    def _backoff(self, attempt: int, retry_after: float | None) -> None:
        delay = retry_after if retry_after is not None else min(60.0, 2.0 * (2 ** attempt)) + random.random()
        self.sleep(delay)
