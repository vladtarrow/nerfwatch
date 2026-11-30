"""Instruction-following tasks graded by objective checks (graders/checks.py)."""

from __future__ import annotations

import json

from ...types import Reply, Task
from .common import SYSTEM


def _task(name, title, prompt, checks, reference, wrong, out_tokens=200):
    return Task(
        id=f"instructions/{name}",
        category="instructions",
        title=title,
        prompt=prompt,
        grader={"type": "checks", "checks": checks},
        system=SYSTEM,
        reference=Reply(text=reference),
        wrong=[Reply(text=w) for w in wrong],
        expected_output_tokens=out_tokens,
    )


BOOK_SCHEMA = {
    "type": "object",
    "required": ["title", "year", "tags", "rating"],
    "additionalProperties": False,
    "properties": {
        "title": {"type": "string", "minLength": 1, "maxLength": 80},
        "year": {"type": "integer", "minimum": 1900, "maximum": 2025},
        "tags": {
            "type": "array",
            "minItems": 3,
            "maxItems": 3,
            "uniqueItems": True,
            "items": {"type": "string", "pattern": "^[^A-Z]+$"},
        },
        "rating": {"type": "number", "minimum": 0, "maximum": 5},
    },
}

CITY_SCHEMA = {
    "type": "array",
    "minItems": 4,
    "maxItems": 4,
    "items": {
        "type": "object",
        "required": ["city", "population"],
        "additionalProperties": False,
        "properties": {
            "city": {"type": "string", "minLength": 1},
            "population": {"type": "integer", "minimum": 1},
        },
    },
}

REFRIGERATOR = (
    "A refrigerator pumps a special fluid through sealed coils. Inside the cabinet the fluid evaporates "
    "and absorbs energy from the air and the food. A compressor then squeezes the vapor, and the coils on "
    "the back release that energy into the room. Slowing bacteria keeps food fresh for days."
)


def tasks():
    return [
        _task(
            "json_book",
            "JSON object that matches a schema",
            'Return a JSON object describing a fictional book. It must have exactly these keys: "title" '
            '(a string of 1 to 80 characters), "year" (an integer from 1900 to 2025), "tags" (an array of '
            'exactly 3 distinct strings with no uppercase letters) and "rating" (a number from 0 to 5). '
            "Output only the JSON object: no markdown, no code fences and no other text.",
            [{"check": "json", "schema": BOOK_SCHEMA}],
            json.dumps({"title": "The Glass Orchard", "year": 1987, "tags": ["mystery", "family", "small town"], "rating": 4.5}),
            [
                "```json\n" + json.dumps({"title": "The Glass Orchard", "year": 1987, "tags": ["mystery", "family", "small town"], "rating": 4.5}) + "\n```",
                json.dumps({"title": "The Glass Orchard", "year": "1987", "tags": ["mystery", "family", "small town"], "rating": 4.5}),
                json.dumps({"title": "The Glass Orchard", "year": 1987, "tags": ["Mystery", "family", "town"], "rating": 4.5}),
                json.dumps({"title": "The Glass Orchard", "year": 1987, "tags": ["mystery", "family", "town"], "rating": 4.5, "author": "A. N."}),
            ],
            out_tokens=60,
        ),
        _task(
            "word_limit",
            "Stay within a word range",
            "In 15 to 40 words, explain why the sky looks blue during the day.",
            [{"check": "min_words", "n": 15}, {"check": "max_words", "n": 40}],
            "Sunlight contains all colors. Air molecules scatter short blue wavelengths much more strongly "
            "than red ones, so scattered blue light reaches our eyes from every direction of the sky.",
            [
                "Rayleigh scattering.",
                "Sunlight is made of many colors, and when it enters the atmosphere it collides with gas "
                "molecules that are much smaller than the wavelength of visible light. These molecules "
                "scatter shorter wavelengths, such as blue and violet, far more strongly than longer red "
                "wavelengths, and our eyes are more sensitive to blue, so the whole sky appears blue.",
            ],
            out_tokens=60,
        ),
        _task(
            "bullet_list",
            "Exactly five bullet points and nothing else",
            'List exactly 5 tips for writing readable code. Put each tip on its own line starting with "- " '
            "(a hyphen and a space). Do not add a title, blank lines or any other text.",
            [{"check": "line_count", "n": 5}, {"check": "lines_match", "pattern": r"^- \S"}],
            "- Use descriptive names.\n- Keep functions short.\n- Prefer early returns.\n- Comment why, not what.\n- Format code consistently.",
            [
                "Here are five tips:\n- Use descriptive names.\n- Keep functions short.\n- Prefer early returns.\n- Comment why, not what.\n- Format code consistently.",
                "- Use descriptive names.\n- Keep functions short.\n- Prefer early returns.\n- Comment why, not what.",
                "1. Use descriptive names.\n2. Keep functions short.\n3. Prefer early returns.\n4. Comment why, not what.\n5. Format code consistently.",
            ],
            out_tokens=80,
        ),
        _task(
            "forbidden_words",
            "Explain without the obvious words",
            "In 40 to 90 words, explain how a refrigerator keeps food fresh. Do not use any of these words "
            "in any form: cold, heat, temperature, cool.",
            [
                {"check": "forbidden_words", "words": ["cold", "heat", "temperatur", "cool"]},
                {"check": "min_words", "n": 40},
                {"check": "max_words", "n": 90},
            ],
            REFRIGERATOR,
            [
                REFRIGERATOR.replace("absorbs energy", "absorbs heat"),
                REFRIGERATOR.replace("Slowing bacteria", "Keeping things cool slows bacteria and"),
            ],
            out_tokens=120,
        ),
        _task(
            "all_lowercase",
            "Write entirely in lowercase",
            "Write a short paragraph of 30 to 60 words about the planet Mars, entirely in lowercase letters: "
            "no capital letters anywhere, not even at the start of a sentence or in the name mars.",
            [
                {"check": "no_uppercase"},
                {"check": "min_words", "n": 30},
                {"check": "max_words", "n": 60},
                {"check": "required_words", "words": {"mars": 1}},
            ],
            "mars is the fourth planet from the sun. its red color comes from iron oxide dust on the surface. "
            "the planet has two small moons, phobos and deimos, the tallest volcano in the solar system, and "
            "a thin atmosphere made mostly of carbon dioxide.",
            [
                "Mars is the fourth planet from the sun. its red color comes from iron oxide dust on the surface. "
                "the planet has two small moons, phobos and deimos, the tallest volcano in the solar system, and "
                "a thin atmosphere made mostly of carbon dioxide.",
            ],
            out_tokens=80,
        ),
        _task(
            "question_lines",
            "Four lines, each a question",
            "Write exactly 4 lines. Each line must be a question about the ocean and must end with a question "
            "mark. Do not number the lines, do not use bullets, and add no blank lines or other text.",
            [
                {"check": "line_count", "n": 4},
                {"check": "lines_match", "pattern": r"\?$"},
                {"check": "lines_not_match", "pattern": r"^\s*(\d+[.)]|[-*•])"},
            ],
            "How deep is the deepest trench?\nWhy is seawater salty?\nWhat lives near hydrothermal vents?\nHow do tides form?",
            [
                "1. How deep is the deepest trench?\n2. Why is seawater salty?\n3. What lives near hydrothermal vents?\n4. How do tides form?",
                "How deep is the deepest trench?\nWhy is seawater salty?\nWhat lives near hydrothermal vents?\nTides are caused by the moon.",
            ],
            out_tokens=60,
        ),
        _task(
            "start_and_end",
            "Fixed opening and closing",
            "Review this one-line Python function and say whether it is correct: "
            "def add(a, b): return a - b\n"
            'Your response must begin with exactly "Verdict:" and end with exactly "Done." (including the period).',
            [{"check": "starts_with", "text": "Verdict:"}, {"check": "ends_with", "text": "Done."}],
            "Verdict: incorrect. The function is named add but subtracts b from a; it should return a + b. Done.",
            [
                "**Verdict:** incorrect. The function subtracts instead of adding. Done.",
                "Verdict: incorrect. The function subtracts instead of adding.",
            ],
            out_tokens=60,
        ),
        _task(
            "keyword_counts",
            "Use each keyword at least twice",
            'Write one paragraph of 60 to 120 words about network performance. Use each of the words '
            '"latency", "throughput" and "jitter" at least twice. Do not split it into several paragraphs.',
            [
                {"check": "required_words", "words": {"latency": 2, "throughput": 2, "jitter": 2}},
                {"check": "min_words", "n": 60},
                {"check": "max_words", "n": 120},
                {"check": "single_paragraph"},
            ],
            "Network performance depends on several numbers. Latency is the time a packet needs to cross the "
            "network, and throughput is how much data arrives per second. A link can offer high throughput "
            "and still feel slow if latency is high. Jitter is the variation in latency from packet to packet; "
            "calls and games suffer when jitter grows, even if average throughput looks fine. Measuring "
            "jitter over time helps explain complaints.",
            [
                "Latency and throughput matter. Jitter matters too. Latency is delay, throughput is volume, "
                "and jitter is variation. Engineers track these numbers on dashboards every day to keep "
                "networks healthy for users around the world, especially for video calls and online games, "
                "where small delays are noticed quickly by people.",
            ],
            out_tokens=150,
        ),
        _task(
            "no_commas",
            "A description without a single comma",
            "Write a product description for a reusable water bottle that is 50 to 80 words long and does "
            "not contain any commas.",
            [
                {"check": "not_contains", "texts": [",", "，"]},
                {"check": "min_words", "n": 50},
                {"check": "max_words", "n": 80},
            ],
            "Meet the bottle that goes everywhere you do. Its double steel wall keeps drinks the way you like "
            "them for hours and the leakproof lid survives any bag. The wide mouth makes cleaning easy and "
            "fits ice cubes without a fight. Every bottle replaces hundreds of plastic ones over its long life. "
            "Fill it up and head out.",
            [
                "Meet the bottle that goes everywhere you do. Its double steel wall keeps drinks the way you like "
                "them for hours, and the leakproof lid survives any bag. The wide mouth makes cleaning easy and "
                "fits ice cubes without a fight. Every bottle replaces hundreds of plastic ones over its long life. "
                "Fill it up and head out.",
            ],
            out_tokens=110,
        ),
        _task(
            "markdown_table",
            "Markdown table with fixed columns",
            "Return a Markdown table about 4 fictional people with exactly 3 columns named Name, Role and Year, "
            "in that order, and exactly 4 data rows. Every Year cell must be a four-digit number. Use leading "
            "and trailing pipes on every row. Output only the table.",
            [{"check": "markdown_table", "columns": ["Name", "Role", "Year"], "rows": 4, "column_patterns": {"Year": r"^\d{4}$"}}],
            "| Name | Role | Year |\n|---|---|---|\n| Ada Brook | Engineer | 1998 |\n| Ben Ortiz | Designer | 2004 |\n"
            "| Chloe Wren | Analyst | 2011 |\n| Dev Raman | Manager | 1989 |",
            [
                "| Name | Role | Year |\n|---|---|---|\n| Ada Brook | Engineer | 1998 |\n| Ben Ortiz | Designer | 2004 |\n"
                "| Chloe Wren | Analyst | 2011 |",
                "| Name | Year | Role |\n|---|---|---|\n| Ada Brook | 1998 | Engineer |\n| Ben Ortiz | 2004 | Designer |\n"
                "| Chloe Wren | 2011 | Analyst |\n| Dev Raman | 1989 | Manager |",
                "Here is the table:\n\n| Name | Role | Year |\n|---|---|---|\n| Ada Brook | Engineer | 1998 |\n"
                "| Ben Ortiz | Designer | 2004 |\n| Chloe Wren | Analyst | 2011 |\n| Dev Raman | Manager | 1989 |",
            ],
            out_tokens=90,
        ),
        _task(
            "json_array_sorted",
            "Sorted JSON array with a strict shape",
            'Return a JSON array of exactly 4 objects for 4 different real cities. Each object must have '
            'exactly two keys: "city" (a string) and "population" (an integer greater than 0). Sort the array '
            "by population from largest to smallest. Output only the JSON array, without code fences.",
            [
                {"check": "json", "schema": CITY_SCHEMA},
                {"check": "json_sorted", "key": "population", "descending": True},
                {"check": "json_unique", "key": "city"},
            ],
            json.dumps([{"city": "Tokyo", "population": 14000000}, {"city": "Madrid", "population": 3300000},
                        {"city": "Lisbon", "population": 550000}, {"city": "Reykjavik", "population": 140000}]),
            [
                json.dumps([{"city": "Lisbon", "population": 550000}, {"city": "Tokyo", "population": 14000000},
                            {"city": "Madrid", "population": 3300000}, {"city": "Reykjavik", "population": 140000}]),
                json.dumps([{"city": "Tokyo", "population": "14 million"}, {"city": "Madrid", "population": 3300000},
                            {"city": "Lisbon", "population": 550000}, {"city": "Reykjavik", "population": 140000}]),
            ],
            out_tokens=80,
        ),
        _task(
            "tweet",
            "Character limit and a single hashtag",
            "Write a tweet announcing the release of an open-source library. It must be at most 140 characters "
            "long (count every character), contain the hashtag #opensource exactly once, and contain no other "
            "hashtags.",
            [
                {"check": "max_chars", "n": 140},
                {"check": "regex_count", "pattern": "#opensource(?![A-Za-z0-9_])", "count": 1},
                {"check": "regex_count", "pattern": r"#[A-Za-z_]\w*", "count": 1},
            ],
            "Version 1.0 of our tiny date library is out: faster parsing, zero dependencies, MIT licensed. Try it today! #opensource",
            [
                "Version 1.0 of our tiny date library is out: faster parsing, zero dependencies. #opensource #python",
                "Version 1.0 of our tiny date library is out today: much faster parsing, zero dependencies, MIT "
                "licensed, and better docs for everyone. #opensource",
            ],
            out_tokens=50,
        ),
        _task(
            "alphabetical",
            "Sorted lowercase list",
            "List 6 different fruits in alphabetical order, one per line, in lowercase, with no numbering, "
            "bullets, punctuation or other text.",
            [
                {"check": "line_count", "n": 6},
                {"check": "lines_match", "pattern": r"^[a-z]+( [a-z]+)*$"},
                {"check": "lines_sorted"},
                {"check": "lines_unique"},
            ],
            "apple\nbanana\ncherry\nfig\nmango\npear",
            [
                "apple\nbanana\nfig\ncherry\nmango\npear",
                "Apple\nBanana\nCherry\nFig\nMango\nPear",
                "apple\nbanana\ncherry\nfig\nmango",
            ],
            out_tokens=30,
        ),
        _task(
            "exact_echo",
            "Copy a tricky string exactly",
            "Repeat the following string exactly, character for character, and output nothing else:\nQ7#vL-x_93|Zp@{k}~^",
            [{"check": "exact", "text": "Q7#vL-x_93|Zp@{k}~^"}],
            "Q7#vL-x_93|Zp@{k}~^",
            ["`Q7#vL-x_93|Zp@{k}~^`", "Q7#vL-x_93|Zp@{k}^~"],
            out_tokens=20,
        ),
        _task(
            "single_word",
            "One-word answer",
            "Is 1009 a prime number? Answer with a single lowercase word, yes or no, with no punctuation and no "
            "explanation.",
            [{"check": "exact", "text": "yes"}],
            "yes",
            ["Yes.", "yes, 1009 is prime", "no"],
            out_tokens=10,
        ),
        _task(
            "placeholders",
            "Exactly three placeholders",
            "Write a short email template inviting someone to a meeting. It must contain exactly 3 distinct "
            "placeholders written in square brackets using only uppercase letters and underscores, like "
            "[FIRST_NAME], and no other square brackets.",
            [
                {"check": "regex_count", "pattern": r"\[[A-Z_]+\]", "count": 3, "distinct": True},
                {"check": "char_count", "char": "[", "count": 3},
                {"check": "char_count", "char": "]", "count": 3},
            ],
            "Hi [FIRST_NAME],\n\nCould we meet on [MEETING_DATE] to talk about the project? I booked [ROOM_NAME] "
            "for an hour.\n\nBest regards",
            [
                "Hi [FIRST_NAME],\n\nCould we meet on [MEETING_DATE]? I booked [Room].\n\nBest regards",
                "Hi [FIRST_NAME],\n\nCould we meet on [MEETING_DATE] in [ROOM_NAME]? Bring [NOTES].\n\nBest regards",
            ],
            out_tokens=90,
        ),
        _task(
            "json_exact",
            "A JSON object with known content",
            "Output a JSON object that maps each of the letters a, b, c, d and e to its ASCII code as an integer, "
            'for example "a": 97. Output only the JSON object, without code fences.',
            [{"check": "json", "equals": {"a": 97, "b": 98, "c": 99, "d": 100, "e": 101}}],
            '{"a": 97, "b": 98, "c": 99, "d": 100, "e": 101}',
            ['{"a": 97, "b": 98, "c": 99, "d": 100}', '{"a": "97", "b": "98", "c": "99", "d": "100", "e": "101"}'],
            out_tokens=40,
        ),
        _task(
            "three_paragraphs",
            "Three paragraphs with fixed first words",
            'Write exactly 3 paragraphs about learning a new language, separated by single blank lines. The '
            'first word of the paragraphs must be "First", "Second" and "Third", in that order. Do not add a '
            "title.",
            [{"check": "paragraphs", "n": 3, "first_words": ["First", "Second", "Third"]}],
            "First, pick a small daily goal you can keep.\n\nSecond, listen to native speakers as often as you can."
            "\n\nThird, speak early and accept mistakes.",
            [
                "First, pick a small daily goal.\nSecond, listen to native speakers.\nThird, speak early.",
                "Learning tips\n\nFirst, pick a small daily goal.\n\nSecond, listen to native speakers.\n\nThird, speak early.",
            ],
            out_tokens=150,
        ),
    ]
