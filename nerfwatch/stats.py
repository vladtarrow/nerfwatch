"""Statistics for "did it get worse?". Standard library only.

* wilson()            95% interval for one pass rate.
* exact_stratified()  exact test that the current window differs from the baseline,
                      stratified by task: within each task, under "nothing changed",
                      every attempt is equally likely to sit in either window, so the
                      number of current-window passes follows a hypergeometric law.
                      The test statistic (total current passes) is the sum over tasks,
                      and its exact null distribution is the convolution of those laws.
                      This is the exact form of the Cochran-Mantel-Haenszel test.
* bootstrap_draws()   stratified bootstrap of the paired difference (resample attempts
                      within each task and window) for a confidence interval.
* holm()              Holm-Bonferroni adjustment across the overall score and categories.
* two_proportion_z()  the classic pooled z-test, reported as a cross-check.
"""

from __future__ import annotations

import bisect
import math
import random

Z95 = 1.959963984540054
_CONV_LIMIT = 4_000_000  # above this many multiply-adds, use the normal approximation


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    if n <= 0:
        return 0.0, 1.0
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    lo = 0.0 if k == 0 else max(0.0, center - half)
    hi = 1.0 if k == n else min(1.0, center + half)
    return lo, hi


def normal_cdf(x: float) -> float:
    return 0.5 * math.erfc(-x / math.sqrt(2))


def _log_comb(n: int, k: int) -> float:
    return math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)


def hypergeom_pmf(total: int, successes: int, draws: int) -> tuple[int, list[float]]:
    """P(X = x) for x = lo..hi, X = successes among `draws` items drawn from `total`."""
    lo = max(0, draws - (total - successes))
    hi = min(draws, successes)
    logs = [_log_comb(successes, x) + _log_comb(total - successes, draws - x) - _log_comb(total, draws)
            for x in range(lo, hi + 1)]
    probs = [math.exp(v) for v in logs]
    s = sum(probs)
    return lo, [p / s for p in probs]


def _convolve(a: list[float], b: list[float]) -> list[float]:
    out = [0.0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        if x == 0.0:
            continue
        for j, y in enumerate(b):
            out[i + j] += x * y
    return out


def exact_stratified(cells, exact: bool = True) -> dict:
    """cells: iterable of (passes_base, n_base, passes_cur, n_cur), one per task.

    Returns p_drop = P(S <= observed) and p_rise = P(S >= observed) under "no change",
    where S is the number of passes in the current window. With exact=False, or when
    the convolution would be very large, a continuity-corrected normal approximation
    with the same exact null mean and variance is used instead.
    """
    dist = [1.0]
    offset = 0
    observed = 0
    mean = var = 0.0
    work = 0
    use_normal = not exact
    strata = 0
    for xb, nb, xc, nc in cells:
        if nb <= 0 or nc <= 0:
            continue
        strata += 1
        total, succ = nb + nc, xb + xc
        observed += xc
        mean += nc * succ / total
        if total > 1:
            var += nc * succ * (total - succ) * (total - nc) / (total * total * (total - 1))
        lo, pmf = hypergeom_pmf(total, succ, nc)
        offset += lo
        if len(pmf) == 1 or use_normal:
            continue
        work += len(dist) * len(pmf)
        if work > _CONV_LIMIT:
            use_normal = True
            continue
        dist = _convolve(dist, pmf)
    if strata == 0:
        return {"p_drop": 1.0, "p_rise": 1.0, "observed": 0, "expected": 0.0, "method": "none"}
    if use_normal:
        sd = math.sqrt(var)
        if sd == 0:
            p_drop = p_rise = 1.0
        else:
            p_drop = normal_cdf((observed + 0.5 - mean) / sd)
            p_rise = 1 - normal_cdf((observed - 0.5 - mean) / sd)
        method = "normal approximation"
    else:
        idx = observed - offset
        p_drop = sum(dist[: idx + 1]) if idx >= 0 else 0.0
        p_rise = sum(dist[idx:]) if idx < len(dist) else 0.0
        method = "exact"
    return {
        "p_drop": min(1.0, max(0.0, p_drop)),
        "p_rise": min(1.0, max(0.0, p_rise)),
        "observed": observed,
        "expected": mean,
        "method": method,
    }


def paired_delta(cells) -> float | None:
    """Mean over tasks of (current pass rate - baseline pass rate); tasks in both windows only."""
    diffs = [xc / nc - xb / nb for xb, nb, xc, nc in cells if nb > 0 and nc > 0]
    return sum(diffs) / len(diffs) if diffs else None


def _binomial_cdf(n: int, p: float) -> list[float]:
    if p <= 0.0:
        return [1.0] * (n + 1)
    if p >= 1.0:
        return [0.0] * n + [1.0]
    cdf, acc = [], 0.0
    for k in range(n + 1):
        acc += math.exp(_log_comb(n, k) + k * math.log(p) + (n - k) * math.log1p(-p))
        cdf.append(acc)
    cdf[-1] = 1.0
    return cdf


def bootstrap_draws(cells_by_task: dict, resamples: int = 2000, seed: int = 0) -> dict[str, list[float]]:
    """Per task, `resamples` stratified bootstrap draws of (current rate - baseline rate).

    Each window's attempts are resampled within the task. The spread comes from
    add-one smoothed rates, (passes + 1) / (attempts + 2), and is added to the observed
    rate, so a task that passed every time still carries some uncertainty and the
    interval stays centred on the observed change.
    """
    rng = random.Random(seed)
    tables: dict[tuple[int, int], tuple[list[float], float]] = {}

    def table(x: int, n: int):
        key = (x, n)
        if key not in tables:
            p = (x + 1) / (n + 2)
            tables[key] = (_binomial_cdf(n, p), p)
        return tables[key]

    out: dict[str, list[float]] = {}
    for task in sorted(cells_by_task):
        xb, nb, xc, nc = cells_by_task[task]
        if nb <= 0 or nc <= 0:
            continue
        cdf_b, pb = table(xb, nb)
        cdf_c, pc = table(xc, nc)
        observed = xc / nc - xb / nb
        draws = []
        for _ in range(resamples):
            b = min(bisect.bisect_left(cdf_b, rng.random()), nb) / nb - pb
            c = min(bisect.bisect_left(cdf_c, rng.random()), nc) / nc - pc
            draws.append(observed + c - b)
        out[task] = draws
    return out


def percentile(sorted_values: list[float], q: float) -> float:
    if not sorted_values:
        return float("nan")
    pos = q * (len(sorted_values) - 1)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return sorted_values[lo]
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def bootstrap_ci(draws: dict[str, list[float]], tasks, level: float = 0.95) -> tuple[float, float] | None:
    chosen = [draws[t] for t in tasks if t in draws]
    if not chosen:
        return None
    count = len(chosen)
    means = sorted(sum(column) / count for column in zip(*chosen))
    tail = (1 - level) / 2
    return percentile(means, tail), percentile(means, 1 - tail)


def holm(pvalues: list[float]) -> list[float]:
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    adjusted = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


def two_proportion_z(xb: int, nb: int, xc: int, nc: int) -> tuple[float, float]:
    """Pooled z statistic and one-sided p-value for 'current is lower'."""
    if nb == 0 or nc == 0:
        return 0.0, 1.0
    pooled = (xb + xc) / (nb + nc)
    se = math.sqrt(pooled * (1 - pooled) * (1 / nb + 1 / nc))
    if se == 0:
        return 0.0, 1.0
    z = (xc / nc - xb / nb) / se
    return z, normal_cdf(z)


def median(values) -> float | None:
    values = sorted(v for v in values if v is not None)
    if not values:
        return None
    mid = len(values) // 2
    return float(values[mid]) if len(values) % 2 else (values[mid - 1] + values[mid]) / 2
