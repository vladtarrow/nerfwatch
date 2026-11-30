"""Small helpers shared by the suite, runner and report: a portable PRNG, time, names."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date, datetime, timezone

MASK64 = (1 << 64) - 1


class SplitMix64:
    """Tiny deterministic PRNG.

    The suite generators use this instead of :mod:`random` so that the generated
    tasks are byte-identical on every platform and Python version.
    """

    def __init__(self, seed: int) -> None:
        self.state = seed & MASK64

    def next_u64(self) -> int:
        self.state = (self.state + 0x9E3779B97F4A7C15) & MASK64
        z = self.state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK64
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK64
        return z ^ (z >> 31)

    def below(self, n: int) -> int:
        """Uniform integer in [0, n)."""
        if n <= 0:
            raise ValueError("n must be positive")
        return self.next_u64() % n  # bias is < n / 2**64, irrelevant here

    def randint(self, lo: int, hi: int) -> int:
        """Uniform integer in [lo, hi]."""
        return lo + self.below(hi - lo + 1)

    def random(self) -> float:
        return (self.next_u64() >> 11) / float(1 << 53)

    def choice(self, seq):
        return seq[self.below(len(seq))]

    def shuffle(self, items: list) -> None:
        for i in range(len(items) - 1, 0, -1):
            j = self.below(i + 1)
            items[i], items[j] = items[j], items[i]


def stable_seed(*parts: object) -> int:
    """A 64-bit seed derived from arbitrary parts, stable across runs and platforms."""
    text = "\x1f".join(str(p) for p in parts)
    return int.from_bytes(hashlib.sha256(text.encode("utf-8")).digest()[:8], "big")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_utc(ts: datetime) -> str:
    return ts.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso_utc(text: str) -> datetime:
    """Parse the timestamps nerfwatch writes (Python 3.10 has no 'Z' support)."""
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    ts = datetime.fromisoformat(text)
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(timezone.utc)


def day_of(ts_text: str) -> date:
    return parse_iso_utc(ts_text).date()


_SLUG_BAD = re.compile(r"[^A-Za-z0-9._-]+")


def slugify(series: str) -> str:
    """File-system-safe name for a series such as 'openrouter:meta-llama/llama-3.3-70b'."""
    slug = _SLUG_BAD.sub("-", series).strip("-.")
    return slug or "series"


def canonical_json(value: object) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def truncate_middle(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    half = max(1, (limit - 20) // 2)
    return text[:half] + f"\n…[{len(text) - 2 * half} chars cut]…\n" + text[-half:]
