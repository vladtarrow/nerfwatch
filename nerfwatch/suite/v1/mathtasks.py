"""Math tasks with exact answers. Every answer is computed here, not typed in by hand."""

from __future__ import annotations

import math
from datetime import date
from fractions import Fraction

from ...types import Reply, Task
from .common import ANSWER_SUFFIX, SYSTEM


def _primes_below(n: int) -> list[int]:
    sieve = bytearray([1]) * n
    sieve[0:2] = b"\x00\x00"
    for i in range(2, int(n ** 0.5) + 1):
        if sieve[i]:
            sieve[i * i::i] = bytearray(len(sieve[i * i::i]))
    return [i for i in range(n) if sieve[i]]


def _to_base(n: int, base: int) -> str:
    digits = []
    while n:
        n, r = divmod(n, base)
        digits.append(str(r))
    return "".join(reversed(digits)) or "0"


def _solve3(rows: list[list[int]], rhs: list[int]) -> list[Fraction]:
    """Cramer's rule for a 3x3 system; raises if it has no unique solution."""

    def det(m):
        return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
                - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))

    d = det(rows)
    if d == 0:
        raise ValueError("singular system")
    out = []
    for col in range(3):
        m = [list(r) for r in rows]
        for i in range(3):
            m[i][col] = rhs[i]
        out.append(Fraction(det(m), d))
    return out


def _ways_to_climb(n: int, steps=(1, 2, 3)) -> int:
    ways = [1] + [0] * n
    for i in range(1, n + 1):
        ways[i] = sum(ways[i - s] for s in steps if i - s >= 0)
    return ways[n]


def _fib(n: int) -> int:
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _derangements(n: int) -> int:
    d = [1, 0]
    for i in range(2, n + 1):
        d.append((i - 1) * (d[i - 1] + d[i - 2]))
    return d[n]


def _decimal_digit(numerator: int, denominator: int, k: int) -> int:
    """k-th digit after the decimal point of numerator/denominator (k >= 1)."""
    remainder = numerator % denominator
    digit = 0
    for _ in range(k):
        remainder *= 10
        digit, remainder = divmod(remainder, denominator)
    return digit


def _count_divisors(n: int) -> int:
    count, p = 1, 2
    while p * p <= n:
        e = 0
        while n % p == 0:
            n //= p
            e += 1
        count *= e + 1
        p += 1
    return count * (2 if n > 1 else 1)


def _answers() -> list[tuple[str, str, str, object, str]]:
    """(name, title, question, answer, kind)."""
    x, y, z = _solve3([[1, 1, 1], [2, -1, 1], [1, 3, -2]], [4, 8, -7])
    pipes = 1 / (Fraction(1, 6) + Fraction(1, 9) - Fraction(1, 12))
    dice_prime = Fraction(sum(1 for a in range(1, 7) for b in range(1, 7) if a + b in (2, 3, 5, 7, 11)), 36)
    return [
        ("multiply", "Exact multiplication of two 5- and 4-digit numbers",
         "Compute 48271 × 9317 exactly.", 48271 * 9317, "int"),
        ("prime_sum", "Sum of primes below 1000",
         "What is the sum of all prime numbers less than 1000?", sum(_primes_below(1000)), "int"),
        ("inclusion_exclusion", "Counting with inclusion-exclusion",
         "How many integers from 1 to 10000 inclusive are divisible by 3 or by 5, but not by 7?",
         sum(1 for n in range(1, 10001) if (n % 3 == 0 or n % 5 == 0) and n % 7 != 0), "int"),
        ("modpow", "Modular exponentiation",
         "What is the remainder when 7^2026 is divided by 1000?", pow(7, 2026, 1000), "int"),
        ("stairs", "Counting step sequences",
         "A staircase has 30 steps. You climb it taking 1, 2 or 3 steps at a time. "
         "In how many different ordered ways can you reach the top?", _ways_to_climb(30), "int"),
        ("binomial", "Binomial coefficient",
         "How many ways are there to choose 17 items from 40 distinct items, i.e. what is C(40, 17)?",
         math.comb(40, 17), "int"),
        ("digit_sum_count", "Counting 4-digit numbers by digit sum",
         "How many 4-digit positive integers (1000 to 9999) have digits that add up to exactly 20?",
         sum(1 for n in range(1000, 10000) if sum(map(int, str(n))) == 20), "int"),
        ("trailing_zeros", "Trailing zeros of a factorial",
         "How many trailing zeros does 1000! (1000 factorial) have when written in base 10?",
         len(str(math.factorial(1000))) - len(str(math.factorial(1000)).rstrip("0")), "int"),
        ("digit_sum_pow", "Digit sum of a power of two",
         "What is the sum of the decimal digits of 2^100?", sum(map(int, str(2 ** 100))), "int"),
        ("lattice_paths", "Lattice paths on a grid",
         "Moving only right or up along grid lines, how many shortest paths lead from the bottom-left "
         "corner to the top-right corner of a rectangular grid that is 10 units wide and 14 units tall?",
         math.comb(24, 10), "int"),
        ("dice_probability", "Probability as a reduced fraction",
         "Two fair six-sided dice are rolled. What is the probability that the sum is a prime number? "
         "Give the answer as a reduced fraction a/b.", dice_prime, "fraction"),
        ("divisor_count", "Number of divisors of 10!",
         "How many positive divisors does 10! have?", _count_divisors(math.factorial(10)), "int"),
        ("modular_inverse", "Modular inverse",
         "Find the integer x with 0 < x < 3120 such that 17x ≡ 1 (mod 3120).", pow(17, -1, 3120), "int"),
        ("weekday", "Day of the week for a future date",
         "What day of the week is 14 March 2031? Answer with the English name of the day.",
         date(2031, 3, 14).strftime("%A"), "text"),
        ("base_conversion", "Hexadecimal to base 7",
         "Convert the hexadecimal number 7E3 to base 7. Write the answer as base-7 digits only.",
         _to_base(0x7E3, 7), "int"),
        ("derangements", "Derangements of 8 items",
         "How many permutations of 8 distinct items leave no item in its original position?",
         _derangements(8), "int"),
        ("linear_system", "Solving a 3x3 linear system",
         "Solve the system x + y + z = 4, 2x - y + z = 8, x + 3y - 2z = -7. What is the product xyz?",
         x * y * z, "fraction"),
        ("work_rates", "Combined work rates",
         "Pipe A fills a tank in 6 hours and pipe B fills it in 9 hours, while drain C empties a full "
         "tank in 12 hours. The tank starts empty and A, B and C are all open. How many hours does it "
         "take to fill the tank? Give the answer as a reduced fraction a/b.", pipes, "fraction"),
        ("fibonacci", "Large Fibonacci number",
         "Let F(1) = F(2) = 1 and F(n) = F(n-1) + F(n-2). What is F(90)?", _fib(90), "int"),
        ("repeating_decimal", "Digit of a repeating decimal",
         "What is the 2026th digit after the decimal point in the decimal expansion of 1/7?",
         _decimal_digit(1, 7, 2026), "int"),
    ]


def _format(answer: object) -> str:
    if isinstance(answer, Fraction):
        return str(answer.numerator) if answer.denominator == 1 else f"{answer.numerator}/{answer.denominator}"
    return str(answer)


def _wrong(answer: object, kind: str) -> str:
    if kind == "text":
        return "Monday" if str(answer) != "Monday" else "Tuesday"
    if isinstance(answer, Fraction):
        return _format(answer + Fraction(1, answer.denominator + 1))
    if isinstance(answer, str):  # base-7 digits
        return answer[:-1] + ("1" if answer[-1] != "1" else "2")
    return str(int(answer) + 1)


DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _grader(kind: str, text: str) -> dict:
    grader = {"type": "answer", "kind": kind, "answer": text}
    if kind == "text":
        grader["contains_ok"] = True
        grader["reject"] = [d for d in DAYS if d != text]
    return grader


def tasks():
    out = []
    for name, title, question, answer, kind in _answers():
        text = _format(answer)
        out.append(
            Task(
                id=f"math/{name}",
                category="math",
                title=title,
                prompt=question + ANSWER_SUFFIX,
                grader=_grader(kind, text),
                system=SYSTEM,
                reference=Reply(text=f"Working it out step by step.\nANSWER: {text}"),
                wrong=[Reply(text=f"ANSWER: {_wrong(answer, kind)}"), Reply(text=f"The answer is {text}.")],
                expected_output_tokens=300,
            )
        )
    return out
