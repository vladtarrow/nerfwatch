import json
import unittest

from nerfwatch.providers import CallOptions, ConfigError, make_provider
from nerfwatch.providers.base import AttemptContext
from nerfwatch.suite import load_suite
from nerfwatch.types import ProviderError


class FakeTransport:
    """Records requests and replays canned responses: (status, body, headers)."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, url, headers, body, timeout):
        self.requests.append({"url": url, "headers": headers, "body": json.loads(json.dumps(body))})
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        status, data, resp_headers = item
        return status, data, json.dumps(data), resp_headers


ENV = {"OPENAI_API_KEY": "sk-test", "ANTHROPIC_API_KEY": "ak-test", "GEMINI_API_KEY": "gk-test",
       "OPENROUTER_API_KEY": "or-test", "DEEPSEEK_API_KEY": "ds-test"}

SUITE = load_suite()
TOOL_TASK = SUITE.get("tool_use/weather_simple")
TEXT_TASK = SUITE.get("math/prime_sum")


def openai_reply(content="ANSWER: 1", tool_calls=None, **extra):
    message = {"role": "assistant", "content": content}
    if tool_calls is not None:
        message["tool_calls"] = tool_calls
    data = {"model": "gpt-test-2026", "choices": [{"message": message, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20,
                      "completion_tokens_details": {"reasoning_tokens": 5}}}
    data.update(extra)
    return 200, data, {}


class OpenAICompatTest(unittest.TestCase):
    def make(self, spec, *responses, **options):
        transport = FakeTransport(*responses)
        provider = make_provider(spec, CallOptions(**options), env=ENV, transport=transport, sleep=lambda s: None)
        return provider, transport

    def test_openai_request_shape(self):
        provider, transport = self.make("openai:gpt-test", openai_reply())
        provider.complete(TOOL_TASK)
        req = transport.requests[0]
        self.assertEqual(req["url"], "https://api.openai.com/v1/chat/completions")
        self.assertEqual(req["headers"]["Authorization"], "Bearer sk-test")
        body = req["body"]
        self.assertEqual(body["max_completion_tokens"], 16000)
        self.assertNotIn("temperature", body)
        self.assertNotIn("max_tokens", body)
        self.assertEqual(body["messages"][0]["role"], "system")
        self.assertEqual(body["tools"][0]["function"]["name"], "get_weather")

    def test_generic_servers_use_max_tokens_and_effort(self):
        provider, transport = self.make("deepseek:deepseek-chat", openai_reply(), effort="high", temperature=0)
        provider.complete(TEXT_TASK)
        body = transport.requests[0]["body"]
        self.assertEqual(transport.requests[0]["url"], "https://api.deepseek.com/chat/completions")
        self.assertEqual(body["max_tokens"], 8000)
        self.assertEqual(body["reasoning_effort"], "high")
        self.assertEqual(body["temperature"], 0)
        provider, transport = self.make("openrouter:meta/llama", openai_reply(provider="Groq", usage={
            "prompt_tokens": 10, "completion_tokens": 2, "cost": 0.0012}), effort="low")
        reply = provider.complete(TEXT_TASK)
        body = transport.requests[0]["body"]
        self.assertEqual(body["reasoning"], {"effort": "low"})
        self.assertEqual(body["usage"], {"include": True})
        self.assertEqual(reply.served_by, "Groq")
        self.assertAlmostEqual(reply.cost_usd, 0.0012)

    def test_parse_tool_calls(self):
        calls = [{"id": "1", "type": "function", "function": {"name": "get_weather",
                                                               "arguments": '{"city": "Lisbon", "unit": "celsius"}'}},
                 {"id": "2", "type": "function", "function": {"name": "get_weather", "arguments": "{bad json"}}]
        provider, _ = self.make("openai:gpt-test", openai_reply(content=None, tool_calls=calls))
        reply = provider.complete(TOOL_TASK)
        self.assertEqual(reply.text, "")
        self.assertEqual(reply.tool_calls[0].arguments, {"city": "Lisbon", "unit": "celsius"})
        self.assertIsNone(reply.tool_calls[1].arguments)
        self.assertEqual((reply.input_tokens, reply.output_tokens, reply.reasoning_tokens), (100, 20, 5))
        self.assertEqual(reply.served_model, "gpt-test-2026")

    def test_retries_then_succeeds(self):
        sleeps = []
        transport = FakeTransport((429, {"error": {"message": "slow down"}}, {"Retry-After": "0"}),
                                  OSError("connection reset"), openai_reply())
        provider = make_provider("openai:gpt-test", CallOptions(), env=ENV, transport=transport, sleep=sleeps.append)
        reply = provider.complete(TEXT_TASK)
        self.assertEqual(reply.text, "ANSWER: 1")
        self.assertEqual(len(transport.requests), 3)
        self.assertEqual(sleeps[0], 0.0)

    def test_client_errors_are_not_retried(self):
        transport = FakeTransport((400, {"error": {"message": "bad model"}}, {}))
        provider = make_provider("openai:gpt-test", CallOptions(), env=ENV, transport=transport, sleep=lambda s: None)
        with self.assertRaises(ProviderError) as ctx:
            provider.complete(TEXT_TASK)
        self.assertEqual(ctx.exception.status, 400)
        self.assertIn("bad model", str(ctx.exception))
        self.assertNotIn("sk-test", str(ctx.exception))

    def test_gives_up_after_retries(self):
        transport = FakeTransport(*[(503, {"error": "busy"}, {})] * 3)
        provider = make_provider("openai:gpt-test", CallOptions(retries=2), env=ENV, transport=transport,
                                 sleep=lambda s: None)
        with self.assertRaises(ProviderError):
            provider.complete(TEXT_TASK)
        self.assertEqual(len(transport.requests), 3)


class AnthropicTest(unittest.TestCase):
    def test_request_and_parse(self):
        data = {"model": "claude-test", "stop_reason": "tool_use", "content": [
            {"type": "thinking", "thinking": ""},
            {"type": "text", "text": "Checking."},
            {"type": "tool_use", "id": "t1", "name": "get_weather", "input": {"city": "Lisbon", "unit": "celsius"}}],
            "usage": {"input_tokens": 50, "output_tokens": 30, "cache_read_input_tokens": 10}}
        transport = FakeTransport((200, data, {}))
        provider = make_provider("anthropic:claude-test", CallOptions(temperature=0.2, effort="high"), env=ENV,
                                 transport=transport)
        self.assertTrue(provider.warnings)  # temperature is not sent with the current API version
        reply = provider.complete(TOOL_TASK)
        req = transport.requests[0]
        self.assertEqual(req["url"], "https://api.anthropic.com/v1/messages")
        self.assertEqual(req["headers"]["x-api-key"], "ak-test")
        self.assertEqual(req["headers"]["anthropic-version"], "2026-10-21")
        self.assertEqual(req["body"]["max_tokens"], 16000)
        self.assertNotIn("temperature", req["body"])
        self.assertEqual(req["body"]["output_config"], {"effort": "high"})
        self.assertEqual(req["body"]["tools"][0]["input_schema"]["required"], ["city", "unit"])
        self.assertEqual(reply.text, "Checking.")
        self.assertEqual(reply.tool_calls[0].arguments["city"], "Lisbon")
        self.assertEqual(reply.input_tokens, 60)
        self.assertEqual(reply.stop_reason, "tool_use")

    def test_error_payload(self):
        transport = FakeTransport((529, {"type": "error", "error": {"message": "overloaded"}}, {}),
                                  (200, {"content": [{"type": "text", "text": "ANSWER: 2"}], "usage": {}}, {}))
        provider = make_provider("anthropic:claude-test", env=ENV, transport=transport, sleep=lambda s: None)
        self.assertEqual(provider.complete(TEXT_TASK).text, "ANSWER: 2")


class GeminiTest(unittest.TestCase):
    def test_request_and_parse(self):
        data = {"modelVersion": "gemini-test-001", "candidates": [{"finishReason": "STOP", "content": {"parts": [
            {"text": "thinking...", "thought": True}, {"text": "ok"},
            {"functionCall": {"name": "get_weather", "args": {"city": "Lisbon", "unit": "celsius"}}}]}}],
            "usageMetadata": {"promptTokenCount": 70, "candidatesTokenCount": 12, "thoughtsTokenCount": 40}}
        transport = FakeTransport((200, data, {}))
        provider = make_provider("gemini:models/gemini-test", CallOptions(effort="low"), env=ENV, transport=transport)
        reply = provider.complete(TOOL_TASK)
        req = transport.requests[0]
        self.assertTrue(req["url"].endswith("/models/gemini-test:generateContent"))
        self.assertEqual(req["headers"]["x-goog-api-key"], "gk-test")
        decl = req["body"]["tools"][0]["functionDeclarations"][0]
        self.assertNotIn("additionalProperties", decl["parameters"])
        self.assertEqual(req["body"]["generationConfig"]["thinkingConfig"], {"thinkingLevel": "low"})
        self.assertEqual(reply.text, "ok")
        self.assertEqual(reply.tool_calls[0].name, "get_weather")
        self.assertEqual((reply.output_tokens, reply.reasoning_tokens), (52, 40))

    def test_blocked_prompt(self):
        transport = FakeTransport((200, {"promptFeedback": {"blockReason": "SAFETY"}}, {}))
        provider = make_provider("gemini:gemini-test", env=ENV, transport=transport)
        reply = provider.complete(TEXT_TASK)
        self.assertEqual(reply.text, "")
        self.assertEqual(reply.stop_reason, "blocked: SAFETY")


class RegistryTest(unittest.TestCase):
    def test_errors(self):
        with self.assertRaises(ConfigError) as ctx:
            make_provider("openai:gpt-test", env={})
        self.assertIn("OPENAI_API_KEY", str(ctx.exception))
        self.assertIn("$env:OPENAI_API_KEY", str(ctx.exception))
        with self.assertRaises(ConfigError):
            make_provider("gpt-test", env=ENV)
        with self.assertRaises(ConfigError):
            make_provider("nope:model", env=ENV)
        with self.assertRaises(ConfigError):
            make_provider("compat:model", env={})
        with self.assertRaises(ConfigError):
            make_provider("mock:unknown", env={})

    def test_local_and_overrides(self):
        provider = make_provider("ollama:llama3.1:8b", env={})
        self.assertEqual(provider.model, "llama3.1:8b")
        self.assertEqual(provider.base_url, "http://localhost:11434/v1")
        self.assertEqual(make_provider("ollama:x", env={"OLLAMA_HOST": "http://box:11434"}).base_url,
                         "http://box:11434/v1")
        self.assertEqual(make_provider("ollama:x", env={"OLLAMA_HOST": "0.0.0.0:11434"}).base_url,
                         "http://localhost:11434/v1")
        compat = make_provider("compat:m", env={"NERFWATCH_BASE_URL": "http://vllm:8000/v1/"})
        self.assertEqual(compat.base_url, "http://vllm:8000/v1")
        self.assertIsNone(compat.api_key)

    def test_mock_profiles(self):
        perfect = make_provider("mock:perfect")
        broken = make_provider("mock:broken")
        switch = make_provider("mock:perfect>broken@2026-11-21")
        for task in SUITE.tasks[:10]:
            self.assertEqual(perfect.complete(task).text, task.reference.text)
            self.assertNotEqual(broken.complete(task), task.reference)
        self.assertEqual(switch.profile_for("2026-11-20"), "perfect")
        self.assertEqual(switch.profile_for("2026-11-21"), "broken")
        ctx = AttemptContext(run_id="r", repeat=0, day="2026-11-01")
        good = make_provider("mock:good")
        self.assertEqual(good.complete(TEXT_TASK, ctx).text, good.complete(TEXT_TASK, ctx).text)


if __name__ == "__main__":
    unittest.main()
