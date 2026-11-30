"""Token and cost estimates shown before a run, and spend tracking during it."""

from __future__ import annotations

import json
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

from .providers import PROVIDERS, split_spec
from .suite import Suite
from .types import Task
from .util import slugify


def estimate_input_tokens(task: Task) -> int:
    chars = len(task.system) + len(task.prompt)
    if task.tools:
        chars += len(json.dumps(task.tools))
    return chars // 4 + 12


@dataclass
class Price:
    input_per_m: float
    output_per_m: float
    source: str

    def cost(self, input_tokens: float, output_tokens: float) -> float:
        return (input_tokens * self.input_per_m + output_tokens * self.output_per_m) / 1_000_000


def load_price_table() -> dict[str, tuple[float, float, str]]:
    text = resources.files("nerfwatch").joinpath("prices.json").read_text(encoding="utf-8")
    table = {}
    for group in json.loads(text)["groups"]:
        for name, (inp, out) in group["models"].items():
            table[name] = (inp, out, group["as_of"])
    return table


def find_price(spec: str, price_in: float | None = None, price_out: float | None = None) -> Price | None:
    if price_in is not None or price_out is not None:
        return Price(price_in or 0.0, price_out or 0.0, "your --price-in/--price-out")
    provider, model = split_spec(spec)
    if PROVIDERS[provider].get("local"):
        return Price(0.0, 0.0, "local, no API cost")
    entry = load_price_table().get(f"{provider}:{model}")
    if entry:
        return Price(entry[0], entry[1], f"built-in table, {entry[2]}")
    return None


def measured_tokens(results_dir: Path, series: str) -> tuple[dict[str, tuple[float, float]], str] | None:
    """Mean input/output tokens per task from the newest run of this series, if there is one."""
    folder = Path(results_dir) / slugify(series)
    if not folder.is_dir():
        return None
    files = sorted(folder.glob("*.jsonl"))
    for path in reversed(files):
        sums: dict[str, list[float]] = {}
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if rec.get("series") != series or rec.get("in_tokens") is None or rec.get("out_tokens") is None:
                    continue
                s = sums.setdefault(rec["task"], [0.0, 0.0, 0])
                s[0] += rec["in_tokens"]
                s[1] += rec["out_tokens"]
                s[2] += 1
        if sums:
            return {k: (v[0] / v[2], v[1] / v[2]) for k, v in sums.items()}, path.name
    return None


@dataclass
class Estimate:
    series: str
    calls: int
    input_tokens: int
    output_tokens: int
    usd: float | None
    price: Price | None
    token_source: str


def estimate(spec: str, series: str, suite: Suite, repeats: int, results_dir: Path,
             price_in: float | None = None, price_out: float | None = None) -> Estimate:
    measured = measured_tokens(results_dir, series)
    per_task = measured[0] if measured else {}
    inp = out = 0.0
    for task in suite.tasks:
        if task.id in per_task:
            i, o = per_task[task.id]
        else:
            i, o = estimate_input_tokens(task), task.expected_output_tokens
        inp += i
        out += o
    inp *= repeats
    out *= repeats
    price = find_price(spec, price_in, price_out)
    usd = price.cost(inp, out) if price else None
    source = f"measured in {measured[1]}" if measured else "estimated (chars/4; outputs of a non-reasoning model)"
    return Estimate(series, len(suite.tasks) * repeats, int(inp), int(out), usd, price, source)

