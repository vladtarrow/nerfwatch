import os
import unittest
from unittest import mock

from nerfwatch.graders.answer import extract_answer, grade_answer, parse_number
from nerfwatch.graders.checks import grade_checks, words
from nerfwatch.graders.code import extract_code, forbidden_call, grade_code, run_tests
from nerfwatch.graders.jsonschema import validate
from nerfwatch.graders.toolcalls import grade_tool_calls, match
from nerfwatch.types import Reply, ToolCall

TESTS = "def test_add():\n    assert add(2, 3) == 5\n\ndef test_neg():\n    assert add(-1, 1) == 0\n"


def code_spec(timeout=10):
    return {"type": "python_tests", "entry": ["add"], "tests": TESTS, "timeout_s": timeout}


def fenced(code):
    return Reply(text="Here you go:\n```python\n" + code + "\n```\n")


class AnswerTest(unittest.TestCase):
    def test_extract_variants(self):
        self.assertEqual(extract_answer("work\nANSWER: 42"), "42")
        self.assertEqual(extract_answer("**ANSWER:** 42"), "** 42")
        self.assertEqual(extract_answer("Final answer: 7"), "7")
        self.assertEqual(extract_answer("ANSWER: 1\nmore\nAnswer: 2"), "2")
        self.assertIsNone(extract_answer("The answer is 42."))

    def test_numbers(self):
        cases = {"76,127": 76127, "2 880 067 194 370 816 120": 2880067194370816120, "$\\frac{5}{12}$": "5/12",
                 "36/7 hours": "36/7", "x*y*z = -6": -6, "−6": -6, "\\boxed{249}": 249, "37.9 kPa": "37.9"}
        from fractions import Fraction

        for text, want in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_number(text), Fraction(want))
        self.assertIsNone(parse_number("none"))
        self.assertEqual(parse_number("K-7: 37.9 kPa"), Fraction("37.9"))
        self.assertEqual(parse_number("F(90) is 2880067194370816120"), 2880067194370816120)
        self.assertEqual(parse_number("249 zeros (from 1000!)"), 249)
        self.assertEqual(parse_number("5613 (base 7)"), 5613)

    def test_grade_numeric(self):
        spec = {"type": "answer", "kind": "fraction", "answer": "5/12"}
        self.assertTrue(grade_answer(spec, Reply(text="ANSWER: 5/12")).passed)
        self.assertFalse(grade_answer(spec, Reply(text="ANSWER: 10/24")).passed)  # not reduced
        self.assertFalse(grade_answer(spec, Reply(text="ANSWER: 0.4167")).passed)
        self.assertFalse(grade_answer(spec, Reply(text="5/12")).passed)

    def test_grade_text_contains_and_reject(self):
        spec = {"type": "answer", "kind": "text", "answer": "2947-5518", "contains_ok": True,
                "reject": ["8075-1269"]}
        self.assertTrue(grade_answer(spec, Reply(text="ANSWER: The east vault code is 2947-5518.")).passed)
        self.assertTrue(grade_answer(spec, Reply(text="ANSWER: `2947-5518`")).passed)
        self.assertFalse(grade_answer(spec, Reply(text="ANSWER: 2947-5518 or 8075-1269")).passed)
        self.assertFalse(grade_answer(spec, Reply(text="ANSWER: 12947-55180")).passed)

    def test_hostile_replies_do_not_crash(self):
        spec = {"checks": [{"check": "json", "schema": {"type": "object"}}]}
        self.assertFalse(grade_checks(spec, Reply(text="[" * 200000)).passed)
        self.assertFalse(match({"$num": 1.5}, 10 ** 400))
        self.assertFalse(match({"$int": 90}, 10 ** 400))


class ChecksTest(unittest.TestCase):
    def test_words(self):
        self.assertEqual(words("Don't stop state-of-the-art #tools, 42 times."),
                         ["Don't", "stop", "state-of-the-art", "tools", "42", "times"])

    def test_json_strictness(self):
        schema = {"type": "object", "required": ["a"], "properties": {"a": {"type": "integer"}},
                  "additionalProperties": False}
        spec = {"checks": [{"check": "json", "schema": schema}]}
        self.assertTrue(grade_checks(spec, Reply(text=' {"a": 1} ')).passed)
        self.assertFalse(grade_checks(spec, Reply(text='```json\n{"a": 1}\n```')).passed)
        self.assertFalse(grade_checks(spec, Reply(text='{"a": 1, "b": 2}')).passed)
        self.assertFalse(grade_checks(spec, Reply(text='{"a": "1"}')).passed)

    def test_forbidden_word_stems(self):
        spec = {"checks": [{"check": "forbidden_words", "words": ["cold", "heat"]}]}
        self.assertTrue(grade_checks(spec, Reply(text="Do not scold the cat.")).passed)
        self.assertFalse(grade_checks(spec, Reply(text="The heater hums.")).passed)
        self.assertFalse(grade_checks(spec, Reply(text="COLD drinks.")).passed)

    def test_lines_and_paragraphs(self):
        spec = {"checks": [{"check": "line_count", "n": 2}, {"check": "lines_match", "pattern": r"\?$"}]}
        self.assertTrue(grade_checks(spec, Reply(text="Why?\nHow?  \n")).passed)
        self.assertFalse(grade_checks(spec, Reply(text="Why?\n\nHow?")).passed)
        para = {"checks": [{"check": "paragraphs", "n": 2, "first_words": ["First", "Second"]}]}
        self.assertTrue(grade_checks(para, Reply(text="First, a.\n\nSecond, b.")).passed)
        self.assertFalse(grade_checks(para, Reply(text="First, a.\nSecond, b.")).passed)

    def test_schema_validator(self):
        self.assertEqual(validate(3.0, {"type": "integer"}), [])
        self.assertTrue(validate(True, {"type": "integer"}))
        self.assertTrue(validate([1, 1], {"type": "array", "uniqueItems": True}))
        self.assertTrue(validate({"x": 5}, {"type": "object", "properties": {"x": {"maximum": 4}}}))


class ToolCallTest(unittest.TestCase):
    TOOLS = [{"name": "set_timer", "description": "", "parameters": {
        "type": "object", "properties": {"minutes": {"type": "integer"}}, "required": ["minutes"],
        "additionalProperties": False}}]

    def test_matchers(self):
        self.assertTrue(match({"$ci": "Luigi's"}, " luigi’s "))
        self.assertTrue(match({"$int": 90}, 90.0))
        self.assertFalse(match({"$int": 90}, "90"))
        self.assertFalse(match({"$int": 1}, True))
        self.assertTrue(match({"$set": ["a", "b"]}, ["b", "a"]))
        self.assertFalse(match({"$set": ["a", "b"]}, ["a", "a"]))
        self.assertTrue(match({"$obj": {"name": "x"}}, {"name": "x", "extra": 1}))
        self.assertTrue(match({"$text": "a\nb"}, "a\nb\n"))
        self.assertFalse(match({"sku": "A"}, {"sku": "A", "qty": 1}))
        self.assertFalse(match(1, True))

    def test_grade(self):
        spec = {"calls": [{"name": "set_timer", "args": {"minutes": {"$int": 90}}}], "order": "any"}
        ok = Reply(tool_calls=[ToolCall("set_timer", {"minutes": 90})])
        self.assertTrue(grade_tool_calls(spec, ok, self.TOOLS).passed)
        extra = Reply(tool_calls=[ToolCall("set_timer", {"minutes": 90, "sound": "bell"})])
        self.assertFalse(grade_tool_calls(spec, extra, self.TOOLS).passed)
        broken = Reply(tool_calls=[ToolCall("set_timer", None, "{minutes: 90")])
        self.assertFalse(grade_tool_calls(spec, broken, self.TOOLS).passed)
        unknown = Reply(tool_calls=[ToolCall("start_timer", {"minutes": 90})])
        self.assertFalse(grade_tool_calls(spec, unknown, self.TOOLS).passed)
        self.assertFalse(grade_tool_calls(spec, Reply(text="Sure!"), self.TOOLS).passed)

    def test_no_call_expected(self):
        spec = {"calls": [], "text_must_contain": "391"}
        self.assertTrue(grade_tool_calls(spec, Reply(text="391"), self.TOOLS).passed)
        self.assertFalse(grade_tool_calls(spec, Reply(text=""), self.TOOLS).passed)
        call = Reply(text="391", tool_calls=[ToolCall("set_timer", {"minutes": 1})])
        self.assertFalse(grade_tool_calls(spec, call, self.TOOLS).passed)


class CodeTest(unittest.TestCase):
    def test_extract_code(self):
        text = "```\nprint(1)\n```\nand\n```python\ndef f():\n    return 1\n```"
        self.assertIn("def f", extract_code(text))
        self.assertEqual(extract_code("def g():\n    return 2").strip(), "def g():\n    return 2")
        self.assertIsNone(extract_code("I cannot help with that."))

    def test_pass_and_fail(self):
        self.assertTrue(grade_code(code_spec(), fenced("def add(a, b):\n    return a + b")).passed)
        verdict = grade_code(code_spec(), fenced("def add(a, b):\n    return a - b"))
        self.assertFalse(verdict.passed)
        self.assertIn("test_add", verdict.detail)
        self.assertFalse(grade_code(code_spec(), fenced("def plus(a, b):\n    return a + b")).passed)

    def test_timeout_kills_infinite_loop(self):
        verdict = grade_code(code_spec(timeout=2), fenced("def add(a, b):\n    while True:\n        pass"))
        self.assertFalse(verdict.passed)
        self.assertIn("timed out", verdict.detail)

    def test_exit_tricks_fail(self):
        for body in ("import sys\nsys.exit(0)\ndef add(a, b):\n    return a + b",
                     "import os\nos._exit(0)\ndef add(a, b):\n    return a + b",
                     "def add(a, b):\n    raise SystemExit(0)"):
            with self.subTest(body=body.splitlines()[0]):
                self.assertFalse(grade_code(code_spec(), fenced(body)).passed)

    def test_secrets_are_not_passed_to_model_code(self):
        code = "import os\ndef add(a, b):\n    assert 'NERFWATCH_FAKE_KEY' not in os.environ\n    return a + b"
        with mock.patch.dict(os.environ, {"NERFWATCH_FAKE_KEY": "secret"}):
            passed, detail = run_tests(code, TESTS, ["add"], 10)
        self.assertTrue(passed, detail)

    def test_forbidden_calls(self):
        self.assertEqual(forbidden_call("x = eval('1+1')", ["eval"]), "eval")
        self.assertEqual(forbidden_call("import builtins\nbuiltins.exec('1')", ["exec"]), "exec")
        self.assertIsNone(forbidden_call("import re\nre.compile('x')", ["compile"]))


if __name__ == "__main__":
    unittest.main()
