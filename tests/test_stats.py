import itertools
import math
import random
import unittest

from nerfwatch.stats import (bootstrap_ci, bootstrap_draws, exact_stratified, holm, hypergeom_pmf, median,
                             paired_delta, two_proportion_z, wilson)


def brute_force_p_drop(cells):
    """Enumerate every assignment of each task's attempts to the two windows."""
    per_task = []
    for xb, nb, xc, nc in cells:
        outcomes = [1] * (xb + xc) + [0] * (nb - xb + nc - xc)
        counts = {}
        combos = list(itertools.combinations(range(len(outcomes)), nc))
        for combo in combos:
            s = sum(outcomes[i] for i in combo)
            counts[s] = counts.get(s, 0) + 1
        per_task.append({k: v / len(combos) for k, v in counts.items()})
    dist = {0: 1.0}
    for task in per_task:
        new = {}
        for a, pa in dist.items():
            for b, pb in task.items():
                new[a + b] = new.get(a + b, 0.0) + pa * pb
        dist = new
    observed = sum(c[2] for c in cells)
    return sum(p for s, p in dist.items() if s <= observed)


class StatsTest(unittest.TestCase):
    def test_wilson(self):
        lo, hi = wilson(8, 10)
        self.assertAlmostEqual(lo, 0.4902, places=3)
        self.assertAlmostEqual(hi, 0.9433, places=3)
        self.assertEqual(wilson(0, 0), (0.0, 1.0))
        lo, hi = wilson(10, 10)
        self.assertLess(lo, 1.0)
        self.assertEqual(hi, 1.0)

    def test_hypergeom(self):
        lo, pmf = hypergeom_pmf(10, 4, 3)
        self.assertEqual(lo, 0)
        self.assertAlmostEqual(sum(pmf), 1.0)
        self.assertAlmostEqual(pmf[0], math.comb(6, 3) / math.comb(10, 3))

    def test_exact_matches_enumeration(self):
        cells = [(5, 6, 1, 3), (2, 4, 0, 2), (3, 3, 2, 3), (0, 5, 1, 2)]
        result = exact_stratified(cells)
        self.assertEqual(result["method"], "exact")
        self.assertAlmostEqual(result["p_drop"], brute_force_p_drop(cells), places=12)

    def test_deterministic_tasks_carry_no_evidence(self):
        cells = [(21, 21, 3, 3)] * 30 + [(0, 21, 0, 3)] * 10
        result = exact_stratified(cells)
        self.assertEqual(result["p_drop"], 1.0)
        self.assertEqual(result["p_rise"], 1.0)

    def test_type_one_error_is_controlled(self):
        rng = random.Random(7)
        hits = 0
        trials = 400
        for _ in range(trials):
            cells = []
            for _ in range(40):
                p = rng.random()
                xb = sum(rng.random() < p for _ in range(21))
                xc = sum(rng.random() < p for _ in range(3))
                cells.append((xb, 21, xc, 3))
            if exact_stratified(cells)["p_drop"] < 0.05:
                hits += 1
        self.assertLessEqual(hits / trials, 0.07)

    def test_detects_a_real_drop(self):
        rng = random.Random(3)
        cells = []
        for _ in range(60):
            xb = sum(rng.random() < 0.9 for _ in range(21))
            xc = sum(rng.random() < 0.6 for _ in range(3))
            cells.append((xb, 21, xc, 3))
        result = exact_stratified(cells)
        self.assertLess(result["p_drop"], 1e-4)
        approx = exact_stratified(cells, exact=False)
        self.assertEqual(approx["method"], "normal approximation")
        self.assertLess(approx["p_drop"], 1e-4)

    def test_paired_delta_and_bootstrap(self):
        cells = {"a": (18, 20, 1, 3), "b": (10, 20, 3, 3), "c": (20, 20, 3, 3)}
        delta = paired_delta(list(cells.values()))
        self.assertAlmostEqual(delta, ((1 / 3 - 0.9) + (1 - 0.5) + 0) / 3)
        draws = bootstrap_draws(cells, resamples=500, seed=1)
        lo, hi = bootstrap_ci(draws, ["a", "b", "c"])
        self.assertLess(lo, delta)
        self.assertGreater(hi, delta)
        perfect = bootstrap_draws({"x": (20, 20, 3, 3)}, resamples=200, seed=1)
        lo, hi = bootstrap_ci(perfect, ["x"])
        self.assertLess(lo, 0)  # a task that always passed still has some uncertainty

    def test_holm(self):
        adjusted = holm([0.01, 0.04, 0.03, 0.005])
        self.assertEqual([round(a, 3) for a in adjusted], [0.03, 0.06, 0.06, 0.02])

    def test_two_proportion_z(self):
        z, p = two_proportion_z(90, 100, 60, 100)
        self.assertLess(z, 0)
        self.assertLess(p, 0.001)
        self.assertEqual(two_proportion_z(0, 0, 1, 1), (0.0, 1.0))

    def test_median(self):
        self.assertEqual(median([3, None, 1, 2]), 2.0)
        self.assertEqual(median([1, 2, 3, 4]), 2.5)
        self.assertIsNone(median([None]))


if __name__ == "__main__":
    unittest.main()
