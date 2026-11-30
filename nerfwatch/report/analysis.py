"""Turn result lines into per-day scores and drop tests. Output is plain JSON-ready data."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import date, timedelta
from pathlib import Path

from .. import __version__
from ..stats import (bootstrap_ci, bootstrap_draws, exact_stratified, holm, median, paired_delta,
                     two_proportion_z, wilson)
from ..util import canonical_json, day_of, iso_utc, utc_now

SEVERITY = {"drop": 4, "possible drop": 3, "improved": 2, "ok": 1, "baseline": 0}


@dataclass
class ReportSettings:
    baseline: str = "first"  # "first": the first N days of data; "rolling": the N days before the window
    baseline_days: int = 7
    window_days: int = 1
    alpha: float = 0.01
    min_drop: float = 0.03  # as a fraction: 0.03 = 3 percentage points
    confirm_days: int = 2  # a drop turns red once it is significant on this many consecutive days
    resamples: int = 2000


def load_records(results_dir) -> tuple[list[dict], list[str]]:
    records, warnings = [], []
    root = Path(results_dir)
    if not root.exists():
        return records, [f"{root} does not exist"]
    for path in sorted(root.rglob("*.jsonl")):
        with open(path, encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                    if rec.get("v") != 1 or not all(k in rec for k in ("series", "task", "ts", "suite_hash")):
                        raise ValueError("not a nerfwatch v1 record")
                    rec["_day"] = day_of(rec["ts"]).isoformat()
                except (ValueError, TypeError, AttributeError) as exc:
                    warnings.append(f"{path.name}:{lineno}: skipped ({exc})")
                    continue
                records.append(rec)
    return records, warnings


def _d(text: str) -> date:
    return date.fromisoformat(text)


def _windows(days: list[str], index: int, settings: ReportSettings) -> tuple[list[str], list[str]]:
    current_day = _d(days[index])
    window = [d for d in days[: index + 1] if _d(d) > current_day - timedelta(days=settings.window_days)]
    start = _d(window[0])
    if settings.baseline == "rolling":
        base = [d for d in days if start - timedelta(days=settings.baseline_days) <= _d(d) < start]
    else:
        first = _d(days[0])
        base = [d for d in days if _d(d) < first + timedelta(days=settings.baseline_days) and _d(d) < start]
    return base, window


def _cells(task_day: dict, tasks: list[str], base: list[str], window: list[str]) -> dict[str, tuple]:
    cells = {}
    for task in tasks:
        xb = nb = xc = nc = 0
        for d in base:
            k, n = task_day.get((task, d), (0, 0))
            xb, nb = xb + k, nb + n
        for d in window:
            k, n = task_day.get((task, d), (0, 0))
            xc, nc = xc + k, nc + n
        if nb and nc:
            cells[task] = (xb, nb, xc, nc)
    return cells


def _significant_drop(scope: dict, settings: ReportSettings) -> bool:
    delta = scope["delta"]
    return delta is not None and scope["p_drop_holm"] < settings.alpha and delta <= -settings.min_drop


def _flag(scope: dict, settings: ReportSettings, streak: int) -> str:
    """streak: consecutive tested days, ending today, on which this scope dropped significantly."""
    delta = scope["delta"]
    if delta is None:
        return "baseline"
    if streak >= settings.confirm_days:
        return "drop"
    if streak >= 1:
        return "possible drop"
    if scope["p_rise_holm"] < settings.alpha and delta >= settings.min_drop:
        return "improved"
    return "ok"


def _test(task_day, tasks_by_scope, base, window, settings, streaks, with_ci=False, seed=0, exact=True):
    all_tasks = tasks_by_scope["overall"]
    cells = _cells(task_day, all_tasks, base, window)
    draws = bootstrap_draws(cells, settings.resamples, seed) if with_ci else None
    scopes = {}
    for scope, tasks in tasks_by_scope.items():
        chosen = [cells[t] for t in tasks if t in cells]
        if not chosen:
            continue
        result = exact_stratified(chosen, exact=exact)
        scopes[scope] = {
            "tasks": len(chosen),
            "base": sum(xb / nb for xb, nb, _, _ in chosen) / len(chosen),
            "cur": sum(xc / nc for _, _, xc, nc in chosen) / len(chosen),
            "delta": paired_delta(chosen),
            "p_drop": result["p_drop"],
            "p_rise": result["p_rise"],
            "method": result["method"],
            "attempts_base": sum(c[1] for c in chosen),
            "attempts_cur": sum(c[3] for c in chosen),
        }
        if draws is not None:
            ci = bootstrap_ci(draws, [t for t in tasks if t in cells])
            scopes[scope]["ci"] = list(ci) if ci else None
    names = list(scopes)
    for key in ("p_drop", "p_rise"):
        adjusted = holm([scopes[n][key] for n in names])
        for n, value in zip(names, adjusted):
            scopes[n][key + "_holm"] = value
    for n in names:
        streak = streaks.get(n, 0) + 1 if _significant_drop(scopes[n], settings) else 0
        scopes[n]["streak"] = streak
        scopes[n]["flag"] = _flag(scopes[n], settings, streak)
    flag = max((scopes[n]["flag"] for n in names), key=lambda f: SEVERITY[f], default="baseline")
    return {"scopes": scopes, "flag": flag, "cells": cells}


def analyze_series(name: str, recs: list[dict], settings: ReportSettings) -> dict:
    recs = sorted(recs, key=lambda r: r["ts"])
    suite_hash = recs[-1]["suite_hash"]
    older = sum(1 for r in recs if r["suite_hash"] != suite_hash)
    recs = [r for r in recs if r["suite_hash"] == suite_hash]
    days = sorted({r["_day"] for r in recs})
    categories = sorted({r["category"] for r in recs})
    tasks = sorted({r["task"] for r in recs})
    task_category = {r["task"]: r["category"] for r in recs}
    tasks_by_scope = {"overall": tasks}
    for cat in categories:
        tasks_by_scope[cat] = [t for t in tasks if task_category[t] == cat]

    by_day: dict[str, list[dict]] = {}
    for r in recs:
        by_day.setdefault(r["_day"], []).append(r)
    task_day: dict[tuple[str, str], list[int]] = {}
    day_rows = []
    previous_served = previous_params = None
    annotations = []
    for d in days:
        rows = by_day[d]
        graded = [r for r in rows if r.get("pass") is not None]
        for r in graded:
            cell = task_day.setdefault((r["task"], d), [0, 0])
            cell[0] += 1 if r["pass"] else 0
            cell[1] += 1
        k = sum(1 for r in graded if r["pass"])
        n = len(graded)
        lo, hi = wilson(k, n)
        cats = {}
        for cat in categories:
            cg = [r for r in graded if r["category"] == cat]
            ck = sum(1 for r in cg if r["pass"])
            clo, chi = wilson(ck, len(cg))
            cats[cat] = {"k": ck, "n": len(cg), "score": ck / len(cg) if cg else None, "lo": clo, "hi": chi}
        served = sorted({r["served_model"] for r in graded if r.get("served_model")})
        params = sorted({canonical_json(r.get("params")) for r in rows})
        if previous_served is not None and served and served != previous_served:
            annotations.append({"day": d, "text": f"served model: {', '.join(previous_served)} → {', '.join(served)}"})
        if previous_params is not None and params != previous_params:
            annotations.append({"day": d, "text": "request settings changed: " + "; ".join(params)[:200]})
        previous_served = served or previous_served
        previous_params = params
        day_rows.append({
            "day": d, "k": k, "n": n, "errors": len(rows) - n, "score": k / n if n else None, "lo": lo, "hi": hi,
            "tokens_median": median(r.get("out_tokens") for r in graded),
            "latency_median": median(r.get("latency_ms") for r in graded),
            "served_models": served,
            "served_by": sorted({r["served_by"] for r in graded if r.get("served_by")}),
            "runs": len({r["run"] for r in rows}),
            "categories": cats,
        })

    # A confirmation must come from the previous, non-overlapping window: the window that ended
    # exactly window_days calendar days earlier. A gap in the data resets the streak.
    streak_by_day: dict[str, dict[str, int]] = {}

    def streaks_before(day: str) -> dict[str, int]:
        prev = (_d(day) - timedelta(days=settings.window_days)).isoformat()
        return streak_by_day.get(prev, {})

    for i, row in enumerate(day_rows):
        base, window = _windows(days, i, settings)
        if not base:
            row["flag"] = "baseline"
            row["flags"] = {}
            continue
        before = streaks_before(row["day"])
        # Exact tests for the recent past; older timeline points use the normal approximation (speed).
        result = _test(task_day, tasks_by_scope, base, window, settings, before, exact=i >= len(day_rows) - 60)
        streak_by_day[row["day"]] = {s: v["streak"] for s, v in result["scopes"].items()}
        row["_streaks_before"] = before
        row["flag"] = result["flag"]
        row["flags"] = {s: v["flag"] for s, v in result["scopes"].items()}
        overall = result["scopes"].get("overall")
        if overall:
            row["delta"] = overall["delta"]
            row["p_drop"] = overall["p_drop"]
        row["flagged_scopes"] = [s for s, v in result["scopes"].items() if v["flag"] in ("drop", "possible drop")]

    latest = {"day": days[-1], "status": "baseline", "consecutive_drop_days": 0}
    base, window = _windows(days, len(days) - 1, settings)
    if base:
        before = day_rows[-1].get("_streaks_before", {})
        result = _test(task_day, tasks_by_scope, base, window, settings, before, with_ci=True, seed=len(days))
        cells = result.pop("cells")
        overall_cells = list(cells.values())
        xb = sum(c[0] for c in overall_cells)
        nb = sum(c[1] for c in overall_cells)
        xc = sum(c[2] for c in overall_cells)
        nc = sum(c[3] for c in overall_cells)
        z, pz = two_proportion_z(xb, nb, xc, nc)
        changes = []
        for task, (tb, tnb, tc, tnc) in cells.items():
            changes.append({"task": task, "category": task_category[task], "base": tb / tnb, "cur": tc / tnc,
                            "delta": tc / tnc - tb / tnb, "base_n": tnb, "cur_n": tnc})
        changes.sort(key=lambda c: (c["delta"], c["task"]))
        streak = 0
        for row in reversed(day_rows):
            if row.get("flag") != "drop":
                break
            streak += 1
        cur_rows = [r for d in window for r in by_day[d] if r.get("pass") is not None]
        base_rows = [r for d in base for r in by_day[d] if r.get("pass") is not None]
        tok_base = median(r.get("out_tokens") for r in base_rows)
        tok_cur = median(r.get("out_tokens") for r in cur_rows)
        all_cur = [r for d in window for r in by_day[d]]
        latest.update({
            "status": result["flag"],
            "consecutive_drop_days": streak,
            "baseline": {"from": base[0], "to": base[-1], "days": len(base)},
            "window": {"from": window[0], "to": window[-1], "days": len(window)},
            "scopes": result["scopes"],
            "z_check": {"z": z, "p_drop": pz},
            "task_changes": [c for c in changes if c["delta"] < 0][:10],
            "task_gains": [c for c in reversed(changes) if c["delta"] > 0][:5],
            "tokens": {"base_median": tok_base, "cur_median": tok_cur,
                       "change_pct": (tok_cur / tok_base - 1) * 100 if tok_base and tok_cur is not None else None},
            "error_rate": (len(all_cur) - len(cur_rows)) / len(all_cur) if all_cur else 0.0,
        })

    for row in day_rows:
        row.pop("_streaks_before", None)
    first = recs[0]
    return {
        "name": name,
        "provider": first.get("provider"),
        "model": first.get("model"),
        "suite": first.get("suite"),
        "suite_hash": suite_hash,
        "synthetic": any(r.get("synthetic") for r in recs),
        "tasks": len(tasks),
        "categories": categories,
        "first_day": days[0],
        "last_day": days[-1],
        "runs": len({r["run"] for r in recs}),
        "attempts": len(recs),
        "older_suite_records": older,
        "days": day_rows,
        "latest": latest,
        "annotations": annotations,
    }


def analyze(records: list[dict], settings: ReportSettings | None = None) -> dict:
    settings = settings or ReportSettings()
    by_series: dict[str, list[dict]] = {}
    for rec in records:
        by_series.setdefault(rec["series"], []).append(rec)
    series = [analyze_series(name, recs, settings) for name, recs in sorted(by_series.items())]
    return {
        "generated": iso_utc(utc_now()),
        "nerfwatch": __version__,
        "settings": asdict(settings),
        "synthetic": any(s["synthetic"] for s in series),
        "series": series,
    }
