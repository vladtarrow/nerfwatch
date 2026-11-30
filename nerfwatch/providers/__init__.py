"""Provider registry. A model is named `provider:model`, e.g. `openai:gpt-4.1-mini`.

Keys come from environment variables only. nerfwatch never stores or logs them.
"""

from __future__ import annotations

import os

from .anthropic import AnthropicProvider
from .base import AttemptContext, CallOptions, ConfigError, Provider
from .gemini import GeminiProvider
from .mock import MockProvider
from .openai_compat import OpenAICompatProvider

__all__ = ["AttemptContext", "CallOptions", "ConfigError", "Provider", "PROVIDERS", "make_provider", "split_spec"]

PROVIDERS = {
    "openai": {"api": "openai", "base_url": "https://api.openai.com/v1", "key_env": ["OPENAI_API_KEY"],
               "base_env": "OPENAI_BASE_URL", "token_param": "max_completion_tokens", "max_tokens": 16000,
               "about": "OpenAI Chat Completions"},
    "openrouter": {"api": "openai", "base_url": "https://openrouter.ai/api/v1", "key_env": ["OPENROUTER_API_KEY"],
                   "base_env": "OPENROUTER_BASE_URL", "flavor": "openrouter", "max_tokens": 8000,
                   "about": "OpenRouter (records the upstream provider and the real cost of each call)"},
    "deepseek": {"api": "openai", "base_url": "https://api.deepseek.com", "key_env": ["DEEPSEEK_API_KEY"],
                 "base_env": "DEEPSEEK_BASE_URL", "max_tokens": 8000, "about": "DeepSeek API"},
    "ollama": {"api": "openai", "base_url": "http://localhost:11434/v1", "key_env": [], "optional_key": True,
               "base_env": "OLLAMA_BASE_URL", "max_tokens": 8000, "local": True, "about": "Local Ollama server"},
    "llamacpp": {"api": "openai", "base_url": "http://localhost:8080/v1", "key_env": ["LLAMACPP_API_KEY"],
                 "optional_key": True, "base_env": "LLAMACPP_BASE_URL", "max_tokens": 8000, "local": True,
                 "about": "Local llama.cpp server (start it with --jinja for tool calls)"},
    "compat": {"api": "openai", "base_url": None, "key_env": ["NERFWATCH_API_KEY"], "optional_key": True,
               "base_env": "NERFWATCH_BASE_URL", "max_tokens": 8000,
               "about": "Any other OpenAI-compatible server (vLLM, LM Studio, Together, Groq, ...)"},
    "anthropic": {"api": "anthropic", "base_url": "https://api.anthropic.com", "key_env": ["ANTHROPIC_API_KEY"],
                  "base_env": "ANTHROPIC_BASE_URL", "about": "Anthropic Messages API"},
    "gemini": {"api": "gemini", "base_url": "https://generativelanguage.googleapis.com/v1beta",
               "key_env": ["GEMINI_API_KEY", "GOOGLE_API_KEY"], "base_env": "GEMINI_BASE_URL",
               "about": "Google Gemini API"},
    "mock": {"api": "mock", "key_env": [], "optional_key": True, "local": True,
             "about": "Offline mock with synthetic answers, for tests and demos"},
}


def split_spec(spec: str) -> tuple[str, str]:
    provider, sep, model = spec.partition(":")
    if not sep or not model:
        raise ConfigError(f"model {spec!r} needs a provider prefix, for example openai:{spec or 'gpt-4.1-mini'}")
    provider = provider.lower()
    if provider not in PROVIDERS:
        raise ConfigError(f"unknown provider {provider!r}; known: {', '.join(PROVIDERS)}")
    return provider, model


def _base_url(info: dict, env) -> str | None:
    override = env.get(info.get("base_env") or "", "")
    if override:
        return override
    if info is PROVIDERS["ollama"]:
        host = env.get("OLLAMA_HOST", "")
        if host.startswith(("http://", "https://")) and "0.0.0.0" not in host:
            return host.rstrip("/") + "/v1"
    return info.get("base_url")


def _key(info: dict, env) -> str | None:
    for name in info.get("key_env", []):
        if env.get(name):
            return env[name]
    return None


def key_hint(name: str) -> str:
    return (f"set it first. PowerShell: $env:{name} = \"...\"   "
            f"macOS/Linux: export {name}=...")


def make_provider(spec: str, options: CallOptions | None = None, env=None, **kw) -> Provider:
    env = os.environ if env is None else env
    provider, model = split_spec(spec)
    info = PROVIDERS[provider]
    if info["api"] == "mock":
        return MockProvider(model, options, **kw)
    base_url = _base_url(info, env)
    if not base_url:
        raise ConfigError(f"{provider}: no server address; {key_hint(info['base_env'])}")
    key = _key(info, env)
    if not key and not info.get("optional_key"):
        raise ConfigError(f"{provider}: {info['key_env'][0]} is not set; {key_hint(info['key_env'][0])}")
    if info["api"] == "anthropic":
        return AnthropicProvider(model, options, base_url=base_url, api_key=key, **kw)
    if info["api"] == "gemini":
        return GeminiProvider(model, options, base_url=base_url, api_key=key, **kw)
    return OpenAICompatProvider(
        model, options, base_url=base_url, api_key=key, token_param=info.get("token_param", "max_tokens"),
        flavor=info.get("flavor", "generic"), max_tokens_default=info.get("max_tokens", 8000), **kw,
    )
