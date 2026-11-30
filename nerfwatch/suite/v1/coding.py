"""Coding tasks: the model writes a Python function, hidden unit tests grade it.

Tests run in a separate Python process with a timeout (see graders/code.py).
Each task carries a reference solution that must pass and wrong solutions that
must fail; `nerfwatch suite validate` checks both.
"""

from __future__ import annotations

import textwrap

from ...types import Reply, Task
from .common import SYSTEM

PROMPT = """Write a Python 3 {kind} with this {what}:

{signature}

{spec}

Reply with the complete implementation in a single ```python code block. You may define helper functions and import from the Python standard library only. Do not include tests, examples or code that reads input."""


def _fence(code: str) -> Reply:
    return Reply(text="```python\n" + textwrap.dedent(code).strip() + "\n```")


def _task(name, title, signature, spec, tests, reference, wrong, *, entry=None, kind="function",
          forbid_calls=None, timeout_s=20, out_tokens=350):
    what = "signature" if kind == "function" else "interface"
    prompt = PROMPT.format(
        kind=kind,
        what=what,
        signature=textwrap.indent(textwrap.dedent(signature).strip(), "    "),
        spec=textwrap.dedent(spec).strip(),
    )
    grader = {
        "type": "python_tests",
        "entry": entry or [name],
        "tests": textwrap.dedent(tests).strip() + "\n",
        "timeout_s": timeout_s,
    }
    if forbid_calls:
        grader["forbid_calls"] = list(forbid_calls)
    return Task(
        id=f"coding/{name}",
        category="coding",
        title=title,
        prompt=prompt,
        grader=grader,
        system=SYSTEM,
        reference=_fence(reference),
        wrong=[_fence(w) for w in wrong],
        expected_output_tokens=out_tokens,
    )


def tasks():
    return [
        _task(
            "merge_intervals",
            "Merge overlapping and touching intervals",
            "def merge_intervals(intervals: list[list[int]]) -> list[list[int]]",
            """
            intervals is a list of closed integer intervals [start, end] with start <= end, in any order.
            Return a new list in which overlapping intervals are merged, sorted by start. Intervals that
            only touch also merge ([1, 3] and [3, 5] become [1, 5]), but [1, 2] and [3, 4] stay separate.
            Do not modify the input. An empty input gives [].
            """,
            r"""
            def test_examples():
                assert merge_intervals([[1, 3], [2, 6], [8, 10], [15, 18]]) == [[1, 6], [8, 10], [15, 18]]
                assert merge_intervals([[5, 7], [1, 3], [2, 4]]) == [[1, 4], [5, 7]]
                assert merge_intervals([[1, 10], [2, 3], [4, 5]]) == [[1, 10]]
                assert merge_intervals([[-5, -1], [-3, 2]]) == [[-5, 2]]

            def test_touching():
                assert merge_intervals([[1, 4], [4, 5]]) == [[1, 5]]
                assert merge_intervals([[1, 2], [3, 4]]) == [[1, 2], [3, 4]]
                assert merge_intervals([[2, 2], [2, 2]]) == [[2, 2]]

            def test_edges():
                assert merge_intervals([]) == []
                data = [[3, 4], [1, 2]]
                merge_intervals(data)
                assert data == [[3, 4], [1, 2]]
                data = [[1, 3], [2, 6]]
                merge_intervals(data)
                assert data == [[1, 3], [2, 6]]
            """,
            """
            def merge_intervals(intervals):
                merged = []
                for start, end in sorted(([s, e] for s, e in intervals), key=lambda x: x[0]):
                    if merged and start <= merged[-1][1]:
                        merged[-1][1] = max(merged[-1][1], end)
                    else:
                        merged.append([start, end])
                return merged
            """,
            [
                """
                def merge_intervals(intervals):
                    merged = []
                    for start, end in sorted(([s, e] for s, e in intervals), key=lambda x: x[0]):
                        if merged and start < merged[-1][1]:
                            merged[-1][1] = max(merged[-1][1], end)
                        else:
                            merged.append([start, end])
                    return merged
                """,
            ],
        ),
        _task(
            "int_to_roman",
            "Integer to Roman numeral with range check",
            "def int_to_roman(n: int) -> str",
            """
            Convert an integer from 1 to 3999 to a Roman numeral using standard subtractive notation
            (IV, IX, XL, XC, CD, CM). Raise ValueError for any integer outside 1..3999.
            """,
            r"""
            def test_basic():
                assert int_to_roman(1) == "I"
                assert int_to_roman(4) == "IV"
                assert int_to_roman(9) == "IX"
                assert int_to_roman(14) == "XIV"

            def test_subtractive():
                assert int_to_roman(40) == "XL"
                assert int_to_roman(90) == "XC"
                assert int_to_roman(400) == "CD"
                assert int_to_roman(944) == "CMXLIV"

            def test_years():
                assert int_to_roman(1994) == "MCMXCIV"
                assert int_to_roman(2026) == "MMXXVI"
                assert int_to_roman(3999) == "MMMCMXCIX"

            def test_range():
                for bad in (0, -7, 4000):
                    try:
                        int_to_roman(bad)
                    except ValueError:
                        continue
                    raise AssertionError(f"no ValueError for {bad}")
            """,
            """
            def int_to_roman(n):
                if not 1 <= n <= 3999:
                    raise ValueError("n must be between 1 and 3999")
                table = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
                         (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
                out = []
                for value, symbol in table:
                    while n >= value:
                        out.append(symbol)
                        n -= value
                return "".join(out)
            """,
            [
                """
                def int_to_roman(n):
                    table = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
                             (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
                    out = []
                    for value, symbol in table:
                        while n >= value:
                            out.append(symbol)
                            n -= value
                    return "".join(out)
                """,
            ],
            out_tokens=250,
        ),
        _task(
            "is_balanced",
            "Balanced brackets",
            "def is_balanced(s: str) -> bool",
            """
            Return True if every bracket in s is matched and properly nested, considering the three
            pairs (), [] and {}, and False otherwise. All other characters are ignored.
            """,
            r"""
            def test_balanced():
                assert is_balanced("") is True
                assert is_balanced("()") is True
                assert is_balanced("([]{})") is True
                assert is_balanced("{[()()]}") is True

            def test_unbalanced():
                assert is_balanced("([)]") is False
                assert is_balanced("((") is False
                assert is_balanced(")(") is False
                assert is_balanced("}{") is False
                assert is_balanced("(]") is False

            def test_other_characters():
                assert is_balanced("a(b[c]d)e") is True
                assert is_balanced("if (x[0] > 1) { y(); }") is True
                assert is_balanced("print('(')") is False
            """,
            """
            def is_balanced(s):
                pairs = {")": "(", "]": "[", "}": "{"}
                stack = []
                for ch in s:
                    if ch in "([{":
                        stack.append(ch)
                    elif ch in pairs:
                        if not stack or stack.pop() != pairs[ch]:
                            return False
                return not stack
            """,
            [
                """
                def is_balanced(s):
                    for open_, close in ("()", "[]", "{}"):
                        depth = 0
                        for ch in s:
                            if ch == open_:
                                depth += 1
                            elif ch == close:
                                depth -= 1
                                if depth < 0:
                                    return False
                        if depth:
                            return False
                    return True
                """,
            ],
            out_tokens=200,
        ),
        _task(
            "parse_duration",
            "Strict duration parser",
            "def parse_duration(text: str) -> int",
            """
            Parse a duration such as "1h30m", "45s", "2h", "1h0m5s" or "90m" into a total number of seconds.
            The string consists of up to three parts in this exact order: hours, minutes, seconds. Each part
            is a non-negative integer written with ASCII digits 0-9, immediately followed by its lowercase
            unit letter h, m or s. Each unit appears at most once and at least one part must be present.
            No other characters are allowed: no spaces, signs, decimals or uppercase units.
            Raise ValueError for any string that does not follow these rules.
            """,
            r"""
            def test_valid():
                assert parse_duration("1h30m") == 5400
                assert parse_duration("45s") == 45
                assert parse_duration("2h") == 7200
                assert parse_duration("1h0m5s") == 3605
                assert parse_duration("90m") == 5400
                assert parse_duration("0s") == 0
                assert parse_duration("10h59m59s") == 39599
                assert parse_duration("1h5s") == 3605

            def test_invalid():
                for bad in ["", "1x", "30m1h", "1h1h", "h", "-5s", "1.5h", "1h 30m", "5", " 5s", "5S", "1m2h", "\u0663s", "\uff15m", "5s\n"]:
                    try:
                        parse_duration(bad)
                    except ValueError:
                        continue
                    raise AssertionError(f"accepted {bad!r}")
            """,
            """
            import re

            _PATTERN = re.compile(r"(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?")

            def parse_duration(text):
                match = _PATTERN.fullmatch(text)
                if not text or match is None:
                    raise ValueError(f"invalid duration: {text!r}")
                hours, minutes, seconds = (int(g) if g is not None else 0 for g in match.groups())
                return hours * 3600 + minutes * 60 + seconds
            """,
            [
                """
                import re

                def parse_duration(text):
                    parts = re.findall(r"(\\d+)([hms])", text)
                    if not parts:
                        raise ValueError(text)
                    factor = {"h": 3600, "m": 60, "s": 1}
                    return sum(int(n) * factor[u] for n, u in parts)
                """,
            ],
        ),
        _task(
            "top_k_words",
            "Top-k word frequencies with tie-breaking",
            "def top_k_words(text: str, k: int) -> list[tuple[str, int]]",
            """
            Count word frequencies in text and return the k most frequent words as a list of
            (word, count) tuples. A word is a maximal run of ASCII letters (a-z, A-Z); every other
            character separates words. Words are compared and returned in lowercase. Sort by count,
            highest first, and break ties alphabetically. If there are fewer than k distinct words,
            return all of them. k = 0 gives an empty list.
            """,
            r"""
            def test_ties():
                assert top_k_words("the cat and the hat", 2) == [("the", 2), ("and", 1)]

            def test_case_and_punctuation():
                assert top_k_words("B a b A c", 3) == [("a", 2), ("b", 2), ("c", 1)]
                assert top_k_words("Hello, hello! HELLO? world.", 1) == [("hello", 3)]

            def test_separators():
                assert top_k_words("it's 2 o'clock", 5) == [("clock", 1), ("it", 1), ("o", 1), ("s", 1)]
                assert top_k_words("naïve café", 5) == [("caf", 1), ("na", 1), ("ve", 1)]

            def test_edges():
                assert top_k_words("", 3) == []
                assert top_k_words("x x x y y z", 0) == []
                assert top_k_words("x x x y y z", 10) == [("x", 3), ("y", 2), ("z", 1)]
            """,
            """
            import re
            from collections import Counter

            def top_k_words(text, k):
                counts = Counter(word.lower() for word in re.findall(r"[A-Za-z]+", text))
                ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
                return ranked[:k] if k > 0 else []
            """,
            [
                """
                import re
                from collections import Counter

                def top_k_words(text, k):
                    counts = Counter(word.lower() for word in re.findall(r"[A-Za-z]+", text))
                    return counts.most_common(k)
                """,
            ],
            out_tokens=250,
        ),
        _task(
            "lru_cache",
            "LRU cache class",
            """
            class LRUCache:
                def __init__(self, capacity: int): ...
                def get(self, key): ...
                def put(self, key, value) -> None: ...
            """,
            """
            A least-recently-used cache that holds at most capacity items (capacity >= 1).
            get(key) returns the stored value, or -1 if the key is absent, and marks the key as most
            recently used. put(key, value) inserts or updates the key and marks it as most recently used;
            if the cache then holds more than capacity items, the least recently used key is evicted.
            Stored values can be anything, including 0 and None. Both operations should run in O(1)
            average time.
            """,
            r"""
            def test_classic():
                c = LRUCache(2)
                c.put(1, 1)
                c.put(2, 2)
                assert c.get(1) == 1
                c.put(3, 3)
                assert c.get(2) == -1
                c.put(4, 4)
                assert c.get(1) == -1
                assert c.get(3) == 3
                assert c.get(4) == 4

            def test_update_refreshes():
                c = LRUCache(2)
                c.put(1, 1)
                c.put(2, 2)
                c.put(1, 10)
                c.put(3, 3)
                assert c.get(2) == -1
                assert c.get(1) == 10
                assert c.get(3) == 3

            def test_get_refreshes():
                c = LRUCache(2)
                c.put("a", 1)
                c.put("b", 2)
                assert c.get("a") == 1
                c.put("c", 3)
                assert c.get("b") == -1
                assert c.get("a") == 1

            def test_capacity_one():
                c = LRUCache(1)
                c.put("a", 1)
                c.put("a", 2)
                assert c.get("a") == 2
                c.put("b", 3)
                assert c.get("a") == -1
                assert c.get("b") == 3

            def test_falsy_values():
                c = LRUCache(2)
                c.put("zero", 0)
                c.put("none", None)
                assert c.get("zero") == 0
                assert c.get("none") is None
                assert c.get("missing") == -1
            """,
            """
            from collections import OrderedDict

            class LRUCache:
                def __init__(self, capacity):
                    self.capacity = capacity
                    self.items = OrderedDict()

                def get(self, key):
                    if key not in self.items:
                        return -1
                    self.items.move_to_end(key)
                    return self.items[key]

                def put(self, key, value):
                    self.items[key] = value
                    self.items.move_to_end(key)
                    if len(self.items) > self.capacity:
                        self.items.popitem(last=False)
            """,
            [
                """
                from collections import OrderedDict

                class LRUCache:
                    def __init__(self, capacity):
                        self.capacity = capacity
                        self.items = OrderedDict()

                    def get(self, key):
                        if key not in self.items:
                            return -1
                        self.items.move_to_end(key)
                        return self.items[key]

                    def put(self, key, value):
                        self.items[key] = value
                        if len(self.items) > self.capacity:
                            self.items.popitem(last=False)
                """,
            ],
            entry=["LRUCache"],
            kind="class",
        ),
        _task(
            "spiral_order",
            "Matrix in spiral order",
            "def spiral_order(matrix: list[list[int]]) -> list[int]",
            """
            Return the elements of a rectangular matrix (a list of rows of equal length) in clockwise
            spiral order, starting at the top-left corner and moving right first. An empty matrix
            ([] or [[]]) gives []. Do not modify the input.
            """,
            r"""
            def test_square():
                assert spiral_order([[1, 2, 3], [4, 5, 6], [7, 8, 9]]) == [1, 2, 3, 6, 9, 8, 7, 4, 5]
                m = [[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16]]
                assert spiral_order(m) == [1, 2, 3, 4, 8, 12, 16, 15, 14, 13, 9, 5, 6, 7, 11, 10]

            def test_rectangles():
                assert spiral_order([[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12]]) == [1, 2, 3, 4, 8, 12, 11, 10, 9, 5, 6, 7]
                assert spiral_order([[1, 2], [3, 4], [5, 6]]) == [1, 2, 4, 6, 5, 3]
                assert spiral_order([[1, 2, 3]]) == [1, 2, 3]
                assert spiral_order([[1], [2], [3]]) == [1, 2, 3]

            def test_edges():
                assert spiral_order([]) == []
                assert spiral_order([[]]) == []
                assert spiral_order([[7]]) == [7]
                m = [[1, 2], [3, 4]]
                spiral_order(m)
                assert m == [[1, 2], [3, 4]]
            """,
            """
            def spiral_order(matrix):
                if not matrix or not matrix[0]:
                    return []
                top, bottom, left, right = 0, len(matrix) - 1, 0, len(matrix[0]) - 1
                out = []
                while top <= bottom and left <= right:
                    for c in range(left, right + 1):
                        out.append(matrix[top][c])
                    for r in range(top + 1, bottom + 1):
                        out.append(matrix[r][right])
                    if top < bottom:
                        for c in range(right - 1, left - 1, -1):
                            out.append(matrix[bottom][c])
                    if left < right:
                        for r in range(bottom - 1, top, -1):
                            out.append(matrix[r][left])
                    top, bottom, left, right = top + 1, bottom - 1, left + 1, right - 1
                return out
            """,
            [
                """
                def spiral_order(matrix):
                    if not matrix or not matrix[0]:
                        return []
                    top, bottom, left, right = 0, len(matrix) - 1, 0, len(matrix[0]) - 1
                    out = []
                    while top <= bottom and left <= right:
                        for c in range(left, right + 1):
                            out.append(matrix[top][c])
                        for r in range(top + 1, bottom + 1):
                            out.append(matrix[r][right])
                        for c in range(right - 1, left - 1, -1):
                            out.append(matrix[bottom][c])
                        for r in range(bottom - 1, top, -1):
                            out.append(matrix[r][left])
                        top, bottom, left, right = top + 1, bottom - 1, left + 1, right - 1
                    return out
                """,
            ],
        ),
        _task(
            "wildcard_match",
            "Wildcard matching without backtracking blow-up",
            "def wildcard_match(s: str, p: str) -> bool",
            """
            Return True if the whole string s matches the pattern p, and False otherwise. In p, '?'
            matches exactly one character, '*' matches any sequence of characters (including the empty
            sequence), and every other character, including '[' and ']', matches only itself. There are
            no escape sequences or character classes. Inputs can be up to 2,000 characters long, so use
            an approach that takes polynomial time and does not rely on deep recursion.
            """,
            r"""
            def test_examples():
                assert wildcard_match("aa", "a") is False
                assert wildcard_match("aa", "*") is True
                assert wildcard_match("cb", "?a") is False
                assert wildcard_match("adceb", "*a*b") is True
                assert wildcard_match("acdcb", "a*c?b") is False

            def test_empty():
                assert wildcard_match("", "") is True
                assert wildcard_match("", "*") is True
                assert wildcard_match("", "?") is False
                assert wildcard_match("a", "") is False

            def test_more():
                assert wildcard_match("abc", "a**c") is True
                assert wildcard_match("mississippi", "m??*ss*?i*pi") is False
                assert wildcard_match("abefcdgiescdfimde", "ab*cd?i*de") is True
                assert wildcard_match("a*b", "a?b") is True

            def test_brackets_are_literal():
                assert wildcard_match("[ab]", "[ab]") is True
                assert wildcard_match("a", "[ab]") is False

            def test_performance():
                s = "a" * 2000
                assert wildcard_match(s, "*" * 30 + "b") is False
                assert wildcard_match(s, "*a" * 40 + "*") is True
            """,
            """
            def wildcard_match(s, p):
                i = j = 0
                star = -1
                mark = 0
                while i < len(s):
                    if j < len(p) and (p[j] == "?" or p[j] == s[i]):
                        i += 1
                        j += 1
                    elif j < len(p) and p[j] == "*":
                        star, mark = j, i
                        j += 1
                    elif star != -1:
                        j = star + 1
                        mark += 1
                        i = mark
                    else:
                        return False
                while j < len(p) and p[j] == "*":
                    j += 1
                return j == len(p)
            """,
            [
                """
                import fnmatch

                def wildcard_match(s, p):
                    return fnmatch.fnmatchcase(s, p)
                """,
            ],
        ),
        _task(
            "longest_palindrome",
            "Longest palindromic substring, earliest on ties",
            "def longest_palindrome(s: str) -> str",
            """
            Return the longest contiguous substring of s that reads the same forwards and backwards.
            If several substrings share the maximum length, return the one that starts earliest.
            The empty string gives "". s can be up to 3,000 characters long: an O(n^2) algorithm is
            fine, O(n^3) is too slow.
            """,
            r"""
            def test_examples():
                assert longest_palindrome("babad") == "bab"
                assert longest_palindrome("cbbd") == "bb"
                assert longest_palindrome("forgeeksskeegfor") == "geeksskeeg"
                assert longest_palindrome("abacdfgdcaba") == "aba"

            def test_edges():
                assert longest_palindrome("") == ""
                assert longest_palindrome("a") == "a"
                assert longest_palindrome("abcd") == "a"
                assert longest_palindrome("aaaa") == "aaaa"
                assert longest_palindrome("abba") == "abba"

            def test_performance():
                s = "ab" * 1500
                assert longest_palindrome(s) == s[:-1]
                assert longest_palindrome("abc" * 1000) == "a"
            """,
            """
            def longest_palindrome(s):
                best_start, best_len = 0, 0
                n = len(s)
                for center in range(2 * n - 1):
                    lo = center // 2
                    hi = lo + center % 2
                    while lo >= 0 and hi < n and s[lo] == s[hi]:
                        lo -= 1
                        hi += 1
                    length = hi - lo - 1
                    if length > best_len:
                        best_start, best_len = lo + 1, length
                return s[best_start:best_start + best_len]
            """,
            [
                """
                def longest_palindrome(s):
                    best_start, best_len = 0, 0
                    n = len(s)
                    for center in range(2 * n - 1):
                        lo = center // 2
                        hi = lo + center % 2
                        while lo >= 0 and hi < n and s[lo] == s[hi]:
                            lo -= 1
                            hi += 1
                        length = hi - lo - 1
                        if length >= best_len:
                            best_start, best_len = lo + 1, length
                    return s[best_start:best_start + best_len]
                """,
            ],
        ),
        _task(
            "shortest_path",
            "Weighted shortest path (Dijkstra)",
            "def shortest_path(graph: dict, start, goal) -> int",
            """
            graph maps each node to a list of (neighbor, weight) pairs describing directed edges with
            non-negative integer weights. Return the minimum total weight of a path from start to goal,
            0 if start == goal, or -1 if goal cannot be reached. Nodes can be any hashable values, and a
            node may appear only as a neighbor, without a key of its own.
            """,
            r"""
            G = {"A": [("B", 1), ("C", 4)], "B": [("C", 2), ("D", 5)], "C": [("D", 1)], "D": []}

            def test_small():
                assert shortest_path(G, "A", "D") == 4
                assert shortest_path(G, "A", "C") == 3
                assert shortest_path(G, "D", "A") == -1
                assert shortest_path(G, "A", "A") == 0

            def test_classic():
                g = {1: [(2, 7), (3, 9), (6, 14)], 2: [(1, 7), (3, 10), (4, 15)],
                     3: [(1, 9), (2, 10), (4, 11), (6, 2)], 4: [(2, 15), (3, 11), (5, 6)],
                     5: [(4, 6), (6, 9)], 6: [(1, 14), (3, 2), (5, 9)]}
                assert shortest_path(g, 1, 5) == 20
                assert shortest_path(g, 1, 4) == 20
                assert shortest_path(g, 2, 6) == 12

            def test_zero_weights_and_missing_keys():
                assert shortest_path({"x": [("y", 0)], "y": [("z", 0)]}, "x", "z") == 0
                assert shortest_path({"a": [("b", 3)]}, "a", "b") == 3
                assert shortest_path({"a": [("b", 3)]}, "b", "a") == -1
                assert shortest_path({}, "q", "r") == -1

            def test_cheaper_longer_path():
                g = {"s": [("t", 10), ("a", 1)], "a": [("b", 1)], "b": [("t", 1)]}
                assert shortest_path(g, "s", "t") == 3

            def test_mixed_node_types():
                g = {1: [("a", 2), (2, 2)], "a": [("z", 1)], 2: [("z", 1)]}
                assert shortest_path(g, 1, "z") == 3
            """,
            """
            import heapq
            import itertools

            def shortest_path(graph, start, goal):
                if start == goal:
                    return 0
                counter = itertools.count()
                best = {start: 0}
                heap = [(0, next(counter), start)]
                while heap:
                    dist, _, node = heapq.heappop(heap)
                    if node == goal:
                        return dist
                    if dist > best.get(node, float("inf")):
                        continue
                    for neighbor, weight in graph.get(node, []):
                        nd = dist + weight
                        if nd < best.get(neighbor, float("inf")):
                            best[neighbor] = nd
                            heapq.heappush(heap, (nd, next(counter), neighbor))
                return -1
            """,
            [
                """
                from collections import deque

                def shortest_path(graph, start, goal):
                    if start == goal:
                        return 0
                    seen = {start}
                    queue = deque([(start, 0)])
                    while queue:
                        node, dist = queue.popleft()
                        for neighbor, weight in graph.get(node, []):
                            if neighbor == goal:
                                return dist + weight
                            if neighbor not in seen:
                                seen.add(neighbor)
                                queue.append((neighbor, dist + weight))
                    return -1
                """,
            ],
        ),
        _task(
            "topo_order",
            "Lexicographically smallest topological order",
            "def topo_order(n: int, edges: list[tuple[int, int]]) -> list[int]",
            """
            The nodes are the integers 0 to n - 1, and each edge (u, v) means u must come before v.
            Return the lexicographically smallest ordering of all n nodes that respects every edge, or
            an empty list if no valid ordering exists because the edges contain a cycle. Edges may repeat.
            """,
            r"""
            def test_no_edges():
                assert topo_order(3, []) == [0, 1, 2]
                assert topo_order(1, []) == [0]
                assert topo_order(0, []) == []

            def test_lexicographic():
                assert topo_order(4, [(1, 0), (2, 0), (3, 1)]) == [2, 3, 1, 0]
                assert topo_order(6, [(5, 2), (5, 0), (4, 0), (4, 1), (2, 3), (3, 1)]) == [4, 5, 0, 2, 3, 1]
                assert topo_order(5, [(0, 1), (0, 2), (1, 3), (2, 3), (3, 4)]) == [0, 1, 2, 3, 4]
                assert topo_order(3, [(2, 1), (2, 1)]) == [0, 2, 1]

            def test_cycles():
                assert topo_order(2, [(0, 1), (1, 0)]) == []
                assert topo_order(3, [(0, 0)]) == []
                assert topo_order(4, [(0, 1), (1, 2), (2, 3), (3, 1)]) == []
            """,
            """
            import heapq

            def topo_order(n, edges):
                indegree = [0] * n
                adjacency = [[] for _ in range(n)]
                for u, v in edges:
                    adjacency[u].append(v)
                    indegree[v] += 1
                heap = [i for i in range(n) if indegree[i] == 0]
                heapq.heapify(heap)
                order = []
                while heap:
                    node = heapq.heappop(heap)
                    order.append(node)
                    for nxt in adjacency[node]:
                        indegree[nxt] -= 1
                        if indegree[nxt] == 0:
                            heapq.heappush(heap, nxt)
                return order if len(order) == n else []
            """,
            [
                """
                from collections import deque

                def topo_order(n, edges):
                    indegree = [0] * n
                    adjacency = [[] for _ in range(n)]
                    for u, v in edges:
                        adjacency[u].append(v)
                        indegree[v] += 1
                    queue = deque(i for i in range(n) if indegree[i] == 0)
                    order = []
                    while queue:
                        node = queue.popleft()
                        order.append(node)
                        for nxt in adjacency[node]:
                            indegree[nxt] -= 1
                            if indegree[nxt] == 0:
                                queue.append(nxt)
                    return order if len(order) == n else []
                """,
            ],
        ),
        _task(
            "eval_rpn",
            "Reverse Polish notation with truncating division",
            "def eval_rpn(tokens: list[str]) -> int",
            """
            Evaluate an expression in Reverse Polish Notation given as a list of tokens. A token is an
            integer (possibly negative, like "-11") or one of the operators "+", "-", "*" and "/".
            Division truncates toward zero, as in C (7 / -2 is -3), unlike Python's // operator.
            Integers can be arbitrarily large, so do not use floating point. The input is always a
            valid expression and never divides by zero. Return an int.
            """,
            r"""
            def test_examples():
                assert eval_rpn(["2", "1", "+", "3", "*"]) == 9
                assert eval_rpn(["4", "13", "5", "/", "+"]) == 6
                assert eval_rpn(["10", "6", "9", "3", "+", "-11", "*", "/", "*", "17", "+", "5", "+"]) == 22

            def test_truncation():
                assert eval_rpn(["7", "-2", "/"]) == -3
                assert eval_rpn(["-7", "2", "/"]) == -3
                assert eval_rpn(["-7", "-2", "/"]) == 3
                assert eval_rpn(["1", "3", "/"]) == 0

            def test_misc():
                assert eval_rpn(["3", "4", "-"]) == -1
                assert eval_rpn(["5"]) == 5
                assert eval_rpn(["-5"]) == -5
                assert eval_rpn(["2", "3", "4", "*", "-"]) == -10

            def test_big_integers():
                assert eval_rpn(["99999999999", "99999999999", "*", "7", "/"]) == 1428571428542857142857
            """,
            """
            def eval_rpn(tokens):
                stack = []
                for token in tokens:
                    if token in ("+", "-", "*", "/"):
                        b = stack.pop()
                        a = stack.pop()
                        if token == "+":
                            stack.append(a + b)
                        elif token == "-":
                            stack.append(a - b)
                        elif token == "*":
                            stack.append(a * b)
                        else:
                            q = abs(a) // abs(b)
                            stack.append(q if (a >= 0) == (b >= 0) else -q)
                    else:
                        stack.append(int(token))
                return stack[-1]
            """,
            [
                """
                def eval_rpn(tokens):
                    stack = []
                    for token in tokens:
                        if token in ("+", "-", "*", "/"):
                            b = stack.pop()
                            a = stack.pop()
                            if token == "+":
                                stack.append(a + b)
                            elif token == "-":
                                stack.append(a - b)
                            elif token == "*":
                                stack.append(a * b)
                            else:
                                stack.append(a // b)
                        else:
                            stack.append(int(token))
                    return stack[-1]
                """,
                """
                def eval_rpn(tokens):
                    stack = []
                    for token in tokens:
                        if token in ("+", "-", "*", "/"):
                            b = stack.pop()
                            a = stack.pop()
                            if token == "+":
                                stack.append(a + b)
                            elif token == "-":
                                stack.append(a - b)
                            elif token == "*":
                                stack.append(a * b)
                            else:
                                stack.append(int(a / b))
                        else:
                            stack.append(int(token))
                    return stack[-1]
                """,
            ],
        ),
        _task(
            "calc",
            "Expression evaluator without eval",
            "def calc(expr: str) -> int",
            """
            Evaluate an arithmetic expression made of non-negative integer literals, the binary
            operators +, - and *, unary minus, parentheses and spaces. Use the usual rules: * binds
            tighter than + and -, unary minus binds tighter than *, and operators of equal precedence
            are left-associative. Return an int. Do not use eval, exec or compile.
            """,
            r"""
            def test_precedence():
                assert calc("1 + 2 * 3") == 7
                assert calc("(1 + 2) * 3") == 9
                assert calc("10 - 4 - 3") == 3
                assert calc("2 * 3 - 4 * 5") == -14

            def test_unary_minus():
                assert calc("-(2 + 3) * 4") == -20
                assert calc("2 * -3") == -6
                assert calc("--5") == 5
                assert calc("1-(-1)") == 2
                assert calc("-2 - -2") == 0

            def test_spacing_and_nesting():
                assert calc("  42 ") == 42
                assert calc("2*(3+(4-1))*2") == 24
                assert calc("((((7))))") == 7
                assert calc("0*5+7") == 7

            def test_big():
                assert calc("123456789 * 987654321") == 121932631112635269
            """,
            """
            def calc(expr):
                tokens = []
                i = 0
                while i < len(expr):
                    ch = expr[i]
                    if ch.isspace():
                        i += 1
                    elif ch.isdigit():
                        j = i
                        while j < len(expr) and expr[j].isdigit():
                            j += 1
                        tokens.append(int(expr[i:j]))
                        i = j
                    elif ch in "+-*()":
                        tokens.append(ch)
                        i += 1
                    else:
                        raise ValueError(f"unexpected character {ch!r}")
                pos = 0

                def peek():
                    return tokens[pos] if pos < len(tokens) else None

                def take():
                    nonlocal pos
                    pos += 1
                    return tokens[pos - 1]

                def expression():
                    value = term()
                    while peek() in ("+", "-"):
                        if take() == "+":
                            value += term()
                        else:
                            value -= term()
                    return value

                def term():
                    value = factor()
                    while peek() == "*":
                        take()
                        value *= factor()
                    return value

                def factor():
                    token = take()
                    if token == "-":
                        return -factor()
                    if token == "(":
                        value = expression()
                        take()
                        return value
                    return token

                return expression()
            """,
            [
                """
                def calc(expr):
                    return eval(expr)
                """,
                """
                def calc(expr):
                    expr = expr.replace(" ", "")
                    total, sign, i = 0, 1, 0
                    while i < len(expr):
                        j = i
                        while j < len(expr) and expr[j].isdigit():
                            j += 1
                        if j > i:
                            total += sign * int(expr[i:j])
                            i = j
                        else:
                            sign = -1 if expr[i] == "-" else 1
                            i += 1
                    return total
                """,
            ],
            forbid_calls=["eval", "exec", "compile"],
            out_tokens=500,
        ),
        _task(
            "compare_versions",
            "Semantic Versioning precedence",
            "def compare_versions(a: str, b: str) -> int",
            """
            Compare two version strings by Semantic Versioning 2.0.0 precedence. Return -1 if a has lower
            precedence than b, 0 if they are equal in precedence, and 1 if a has higher precedence.
            A version looks like MAJOR.MINOR.PATCH, optionally followed by -PRERELEASE and/or +BUILD,
            for example 1.0.0-alpha.1+exp.sha.5114f85. Rules: compare MAJOR, MINOR and PATCH numerically.
            A version with a pre-release has lower precedence than the same version without one.
            Pre-release identifiers (separated by dots) are compared left to right: identifiers made only
            of digits compare numerically, others compare lexically in ASCII order, and a numeric
            identifier has lower precedence than a non-numeric one. If all compared identifiers are
            equal, the version with more identifiers has higher precedence. Build metadata is ignored.
            Inputs are always valid.
            """,
            r"""
            ORDER = ["1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta", "1.0.0-beta.2",
                     "1.0.0-beta.11", "1.0.0-rc.1", "1.0.0", "1.0.1", "1.1.0", "1.9.0", "1.10.0", "2.0.0"]

            def test_order():
                for lo, hi in zip(ORDER, ORDER[1:]):
                    assert compare_versions(lo, hi) == -1, (lo, hi)
                    assert compare_versions(hi, lo) == 1, (hi, lo)

            def test_equal():
                assert compare_versions("1.2.3", "1.2.3") == 0
                assert compare_versions("1.0.0+build.1", "1.0.0+build.2") == 0
                assert compare_versions("1.0.0-rc.1+abc", "1.0.0-rc.1") == 0

            def test_numeric_identifiers():
                assert compare_versions("1.0.0-alpha.10", "1.0.0-alpha.9") == 1
                assert compare_versions("1.0.0-1", "1.0.0-a") == -1
                assert compare_versions("1.0.0-x.7.z.92", "1.0.0-x.7.z.100") == -1

            def test_ascii_order():
                assert compare_versions("1.0.0-Beta", "1.0.0-alpha") == -1
            """,
            """
            def compare_versions(a, b):
                def parse(version):
                    version = version.split("+", 1)[0]
                    core, _, pre = version.partition("-")
                    major, minor, patch = (int(x) for x in core.split("."))
                    return (major, minor, patch), (pre.split(".") if pre else [])

                def cmp(x, y):
                    return (x > y) - (x < y)

                (core_a, pre_a), (core_b, pre_b) = parse(a), parse(b)
                if core_a != core_b:
                    return cmp(core_a, core_b)
                if not pre_a and not pre_b:
                    return 0
                if not pre_a:
                    return 1
                if not pre_b:
                    return -1
                for x, y in zip(pre_a, pre_b):
                    if x == y:
                        continue
                    x_num, y_num = x.isdigit(), y.isdigit()
                    if x_num and y_num:
                        return cmp(int(x), int(y))
                    if x_num:
                        return -1
                    if y_num:
                        return 1
                    return cmp(x, y)
                return cmp(len(pre_a), len(pre_b))
            """,
            [
                """
                def compare_versions(a, b):
                    def key(version):
                        version = version.split("+", 1)[0]
                        core, _, pre = version.partition("-")
                        return tuple(int(x) for x in core.split(".")), (0, pre) if pre else (1, "")

                    ka, kb = key(a), key(b)
                    return (ka > kb) - (ka < kb)
                """,
            ],
            out_tokens=450,
        ),
        _task(
            "wrap_text",
            "Greedy word wrap that never breaks words",
            "def wrap_text(text: str, width: int) -> list[str]",
            """
            Greedily wrap text into lines of at most width characters. Words are separated by any
            whitespace (spaces, tabs, newlines). Fill each line with as many words as fit, joined by
            single spaces. A word longer than width goes on a line of its own and is never broken,
            including at hyphens. Return the list of lines; text without words gives [].
            """,
            r"""
            def test_basic():
                assert wrap_text("The quick brown fox jumps over the lazy dog", 10) == ["The quick", "brown fox", "jumps over", "the lazy", "dog"]
                assert wrap_text("aa bb cc", 5) == ["aa bb", "cc"]
                assert wrap_text("a bb ccc", 3) == ["a", "bb", "ccc"]
                assert wrap_text("a b", 3) == ["a b"]

            def test_long_words():
                assert wrap_text("supercalifragilistic is long", 5) == ["supercalifragilistic", "is", "long"]
                assert wrap_text("state-of-the-art tools", 8) == ["state-of-the-art", "tools"]

            def test_whitespace():
                assert wrap_text("   ", 4) == []
                assert wrap_text("", 4) == []
                assert wrap_text("one\ttwo\nthree  four", 9) == ["one two", "three", "four"]
                assert wrap_text("x", 1) == ["x"]
            """,
            """
            def wrap_text(text, width):
                lines = []
                current = ""
                for word in text.split():
                    if not current:
                        current = word
                    elif len(current) + 1 + len(word) <= width:
                        current += " " + word
                    else:
                        lines.append(current)
                        current = word
                if current:
                    lines.append(current)
                return lines
            """,
            [
                """
                import textwrap

                def wrap_text(text, width):
                    return textwrap.wrap(text, width)
                """,
            ],
            out_tokens=250,
        ),
        _task(
            "parse_csv_line",
            "CSV line with quoted fields",
            "def parse_csv_line(line: str) -> list[str]",
            """
            Split one line of CSV into a list of fields. Fields are separated by commas. A field may be
            enclosed in double quotes; inside a quoted field, commas are literal and two double quotes
            ("") stand for one double quote. Quotes only have this meaning when they enclose a whole
            field; elsewhere they are ordinary characters. Unquoted fields are returned exactly as
            written, including spaces. The empty string is a single empty field, so
            parse_csv_line("") == [""]. The line never contains a newline and is always well formed.
            """,
            r'''
            def test_basic():
                assert parse_csv_line("a,b,c") == ["a", "b", "c"]
                assert parse_csv_line("a,,c") == ["a", "", "c"]
                assert parse_csv_line(",") == ["", ""]
                assert parse_csv_line("") == [""]

            def test_quotes():
                assert parse_csv_line('"a,b",c') == ["a,b", "c"]
                assert parse_csv_line('"He said ""hi""",x') == ['He said "hi"', "x"]
                assert parse_csv_line('"",x') == ["", "x"]
                assert parse_csv_line('x,"y"') == ["x", "y"]
                assert parse_csv_line('"a""b"') == ['a"b']

            def test_spaces_and_literal_quotes():
                assert parse_csv_line(" a , b ") == [" a ", " b "]
                assert parse_csv_line('a"b,c') == ['a"b', "c"]
                assert parse_csv_line('"x,y",,"z"') == ["x,y", "", "z"]
            ''',
            """
            def parse_csv_line(line):
                fields = []
                i, n = 0, len(line)
                while True:
                    if i < n and line[i] == '"':
                        i += 1
                        buf = []
                        while i < n:
                            if line[i] == '"':
                                if i + 1 < n and line[i + 1] == '"':
                                    buf.append('"')
                                    i += 2
                                else:
                                    i += 1
                                    break
                            else:
                                buf.append(line[i])
                                i += 1
                        fields.append("".join(buf))
                    else:
                        j = line.find(",", i)
                        if j == -1:
                            j = n
                        fields.append(line[i:j])
                        i = j
                    if i >= n:
                        return fields
                    i += 1
                    if i == n:
                        fields.append("")
                        return fields
            """,
            [
                """
                import csv

                def parse_csv_line(line):
                    return next(csv.reader([line]), [])
                """,
                """
                def parse_csv_line(line):
                    return line.split(",")
                """,
            ],
            out_tokens=400,
        ),
        _task(
            "count_islands",
            "Count islands on a large grid",
            "def count_islands(grid: list[str]) -> int",
            """
            grid is a list of strings of equal length made of '1' (land) and '0' (water). Land cells
            that touch horizontally or vertically (not diagonally) belong to the same island. Return
            the number of islands. Grids can be up to 300 x 300 cells, so do not use recursion deep
            enough to exceed Python's default recursion limit, and do not change the recursion limit.
            """,
            r"""
            def test_examples():
                assert count_islands(["11000", "11000", "00100", "00011"]) == 3
                assert count_islands(["111", "010", "111"]) == 1
                assert count_islands(["101", "010", "101"]) == 5

            def test_edges():
                assert count_islands([]) == 0
                assert count_islands(["0"]) == 0
                assert count_islands(["1"]) == 1
                assert count_islands(["", ""]) == 0

            def test_large():
                assert count_islands(["1" * 300] * 300) == 1
                snake = []
                for r in range(300):
                    if r % 2 == 0:
                        snake.append("1" * 300)
                    elif r % 4 == 1:
                        snake.append("0" * 299 + "1")
                    else:
                        snake.append("1" + "0" * 299)
                assert count_islands(snake) == 1
                checker = ["".join("1" if (r + c) % 2 == 0 else "0" for c in range(100)) for r in range(100)]
                assert count_islands(checker) == 5000
            """,
            """
            from collections import deque

            def count_islands(grid):
                rows = len(grid)
                cols = len(grid[0]) if rows else 0
                seen = [[False] * cols for _ in range(rows)]
                islands = 0
                for r in range(rows):
                    for c in range(cols):
                        if grid[r][c] != "1" or seen[r][c]:
                            continue
                        islands += 1
                        seen[r][c] = True
                        queue = deque([(r, c)])
                        while queue:
                            y, x = queue.popleft()
                            for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                                if 0 <= ny < rows and 0 <= nx < cols and grid[ny][nx] == "1" and not seen[ny][nx]:
                                    seen[ny][nx] = True
                                    queue.append((ny, nx))
                return islands
            """,
            [
                """
                def count_islands(grid):
                    rows = len(grid)
                    cols = len(grid[0]) if rows else 0
                    seen = set()

                    def sink(r, c):
                        if not (0 <= r < rows and 0 <= c < cols) or grid[r][c] != "1" or (r, c) in seen:
                            return
                        seen.add((r, c))
                        sink(r + 1, c)
                        sink(r - 1, c)
                        sink(r, c + 1)
                        sink(r, c - 1)

                    islands = 0
                    for r in range(rows):
                        for c in range(cols):
                            if grid[r][c] == "1" and (r, c) not in seen:
                                islands += 1
                                sink(r, c)
                    return islands
                """,
            ],
            forbid_calls=["setrecursionlimit"],
        ),
        _task(
            "edit_distance",
            "Levenshtein distance",
            "def edit_distance(a: str, b: str) -> int",
            """
            Return the Levenshtein distance between a and b: the minimum number of single-character
            insertions, deletions and substitutions needed to turn a into b. Strings can be up to
            2,000 characters long.
            """,
            r"""
            def test_examples():
                assert edit_distance("kitten", "sitting") == 3
                assert edit_distance("flaw", "lawn") == 2
                assert edit_distance("intention", "execution") == 5
                assert edit_distance("abcdef", "azced") == 3

            def test_edges():
                assert edit_distance("", "") == 0
                assert edit_distance("", "abc") == 3
                assert edit_distance("abc", "") == 3
                assert edit_distance("same", "same") == 0
                assert edit_distance("a", "b") == 1

            def test_long():
                assert edit_distance("a" * 700, "a" * 650 + "b" * 50) == 50
                assert edit_distance("ab" * 600, "ba" * 600) == 2
            """,
            """
            def edit_distance(a, b):
                if len(a) < len(b):
                    a, b = b, a
                previous = list(range(len(b) + 1))
                for i, ca in enumerate(a, 1):
                    current = [i]
                    for j, cb in enumerate(b, 1):
                        current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
                    previous = current
                return previous[-1]
            """,
            [
                """
                def edit_distance(a, b):
                    previous = list(range(len(b) + 1))
                    for i, ca in enumerate(a, 1):
                        current = [i]
                        for j, cb in enumerate(b, 1):
                            same = previous[j - 1] if ca == cb else float("inf")
                            current.append(min(previous[j] + 1, current[j - 1] + 1, same))
                        previous = current
                    return previous[-1]
                """,
            ],
            out_tokens=250,
        ),
        _task(
            "next_permutation",
            "Next lexicographic permutation",
            "def next_permutation(nums: list[int]) -> list[int]",
            """
            Return the next permutation of nums in lexicographic order as a new list, without modifying
            nums. If nums is already the largest permutation, return the smallest one (sorted
            ascending). nums may contain duplicates; an empty list gives [].
            """,
            r"""
            def test_examples():
                assert next_permutation([1, 2, 3]) == [1, 3, 2]
                assert next_permutation([3, 2, 1]) == [1, 2, 3]
                assert next_permutation([1, 1, 5]) == [1, 5, 1]
                assert next_permutation([1, 3, 2]) == [2, 1, 3]

            def test_duplicates():
                assert next_permutation([2, 2, 1, 1]) == [1, 1, 2, 2]
                assert next_permutation([1, 5, 1]) == [5, 1, 1]
                assert next_permutation([1, 2, 2, 3, 3]) == [1, 2, 3, 2, 3]

            def test_edges_and_purity():
                assert next_permutation([]) == []
                assert next_permutation([7]) == [7]
                nums = [1, 2, 3]
                next_permutation(nums)
                assert nums == [1, 2, 3]
            """,
            """
            def next_permutation(nums):
                result = list(nums)
                i = len(result) - 2
                while i >= 0 and result[i] >= result[i + 1]:
                    i -= 1
                if i < 0:
                    return sorted(result)
                j = len(result) - 1
                while result[j] <= result[i]:
                    j -= 1
                result[i], result[j] = result[j], result[i]
                result[i + 1:] = reversed(result[i + 1:])
                return result
            """,
            [
                """
                def next_permutation(nums):
                    i = len(nums) - 2
                    while i >= 0 and nums[i] >= nums[i + 1]:
                        i -= 1
                    if i < 0:
                        nums.sort()
                        return nums
                    j = len(nums) - 1
                    while nums[j] <= nums[i]:
                        j -= 1
                    nums[i], nums[j] = nums[j], nums[i]
                    nums[i + 1:] = reversed(nums[i + 1:])
                    return nums
                """,
            ],
            out_tokens=300,
        ),
        _task(
            "json_pointer",
            "JSON Pointer (RFC 6901) resolution",
            "def json_pointer(doc, pointer: str)",
            """
            Resolve a JSON Pointer (RFC 6901) against doc, a structure of dicts, lists and scalars, and
            return the referenced value. The empty pointer "" refers to the whole document. Any other
            pointer must start with "/" and is split on "/" into reference tokens. In each token, "~1"
            stands for "/" and "~0" for "~" (decode "~1" first, then "~0"). For a dict, the token is a
            key. For a list, the token must be a decimal index without leading zeros ("0" is fine, "01"
            is not) and within range. Raise ValueError if a non-empty pointer does not start with "/".
            Raise KeyError if the referenced value does not exist: a missing key, an invalid or
            out-of-range index, or a token applied to a scalar.
            """,
            r"""
            DOC = {"foo": ["bar", "baz"], "": 0, "a/b": 1, "c%d": 2, "e^f": 3, "g|h": 4,
                   "i\\j": 5, 'k"l': 6, " ": 7, "m~n": 8}

            def test_rfc_examples():
                assert json_pointer(DOC, "") == DOC
                assert json_pointer(DOC, "/foo") == ["bar", "baz"]
                assert json_pointer(DOC, "/foo/0") == "bar"
                assert json_pointer(DOC, "/") == 0
                assert json_pointer(DOC, "/a~1b") == 1
                assert json_pointer(DOC, "/c%d") == 2
                assert json_pointer(DOC, "/e^f") == 3
                assert json_pointer(DOC, "/g|h") == 4
                assert json_pointer(DOC, "/i\\j") == 5
                assert json_pointer(DOC, '/k"l') == 6
                assert json_pointer(DOC, "/ ") == 7
                assert json_pointer(DOC, "/m~0n") == 8

            def test_escape_order():
                doc = {"~1": "tilde-one", "/": "slash"}
                assert json_pointer(doc, "/~01") == "tilde-one"
                assert json_pointer(doc, "/~1") == "slash"

            def test_nested():
                doc = {"a": [{"b": [10, 20, {"c": None}]}]}
                assert json_pointer(doc, "/a/0/b/1") == 20
                assert json_pointer(doc, "/a/0/b/2/c") is None

            def _raises(exc, doc, pointer):
                try:
                    json_pointer(doc, pointer)
                except exc:
                    return
                raise AssertionError(f"{pointer!r} did not raise {exc.__name__}")

            def test_errors():
                _raises(KeyError, DOC, "/foo/2")
                _raises(KeyError, DOC, "/foo/01")
                _raises(KeyError, DOC, "/foo/-")
                _raises(KeyError, DOC, "/foo/-1")
                _raises(KeyError, DOC, "/nope")
                _raises(KeyError, DOC, "/foo/0/x")
                _raises(KeyError, DOC, "/foo/0/0")
                _raises(ValueError, DOC, "foo")
            """,
            """
            def json_pointer(doc, pointer):
                if pointer == "":
                    return doc
                if not pointer.startswith("/"):
                    raise ValueError("a JSON pointer must start with '/'")
                current = doc
                for raw in pointer[1:].split("/"):
                    token = raw.replace("~1", "/").replace("~0", "~")
                    if isinstance(current, dict):
                        if token not in current:
                            raise KeyError(token)
                        current = current[token]
                    elif isinstance(current, list):
                        valid = token.isascii() and token.isdigit() and (token == "0" or not token.startswith("0"))
                        if not valid or int(token) >= len(current):
                            raise KeyError(token)
                        current = current[int(token)]
                    else:
                        raise KeyError(token)
                return current
            """,
            [
                """
                def json_pointer(doc, pointer):
                    if pointer == "":
                        return doc
                    if not pointer.startswith("/"):
                        raise ValueError("a JSON pointer must start with '/'")
                    current = doc
                    for raw in pointer[1:].split("/"):
                        token = raw.replace("~0", "~").replace("~1", "/")
                        if isinstance(current, dict):
                            if token not in current:
                                raise KeyError(token)
                            current = current[token]
                        elif isinstance(current, list):
                            valid = token.isascii() and token.isdigit() and (token == "0" or not token.startswith("0"))
                            if not valid or int(token) >= len(current):
                                raise KeyError(token)
                            current = current[int(token)]
                        else:
                            raise KeyError(token)
                    return current
                """,
            ],
            out_tokens=400,
        ),
    ]
