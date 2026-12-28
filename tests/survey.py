"""Small finite populations with analytical answers. Uses no private data."""

import sys
import unittest
from itertools import combinations
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/validation"))

from group_means import contrast, contributions
from panel import FULL
from rank_changes import KINDS, Comparisons
from strata import contrasts
from survey import (
    Design,
    distribution,
    effective_size,
    pair_stats,
    paired_spread,
    ranks,
)


def example(groups=(("A", 2, 4), ("B", 1, 1), ("?", 2, 2))):
    return [
        {
            "uid": f"{g}{i}",
            "genre": g,
            "source": "src",
            "band": 0,
            "N": N,
            "n": n,
            "weight": N / n,
        }
        for g, n, N in groups
        for i in range(n)
    ]


class FinitePopulation(unittest.TestCase):
    def test_contrast_direction_and_missing_values(self):
        # Two matched blocks. The pooled populations have masses 20 and 60.
        rows = example((("X", 5, 8), ("Y", 5, 12), ("Z", 5, 40), ("W", 5, 20)))
        for i, r in enumerate(rows):
            r["source"] = "first" if i < 10 else "second"
            r["genre"] = "G"
            r["band"] = (i // 5) % 2
        design = Design(rows)
        _, x, y = next(c for c in contrasts(rows) if c[0]["axis"] == "band")

        def scores(steps):
            return np.repeat(np.array(steps, dtype=float), 5)[:, None]

        # 1/4 * (0.4 - 0.1) + 3/4 * (0.1 - 0.2) = 0 exactly.
        values = {
            "a": scores([0.1, 0.40001, 0.2, 0.1]),
            "b": scores([0.1, 0.39999, 0.2, 0.1]),
            "r": scores([0.1, 0.4, 0.2, 0.1]),
        }
        (r,) = contrast(design, x, y, values)
        self.assertEqual((r["a_diff"], r["b_diff"], r["r_diff"]), (2.5e-6, -2.5e-6, 0))
        self.assertEqual((r["ab_order"], r["br_order"]), ("reversed", "joined"))
        self.assertIsNone(r["ba_lo"])
        events = {
            (row["uid"], FULL[0]): [
                {"issue": "25", "before": 0.40001, "after": 0.4},
                {"issue": "26", "before": 0.4, "after": 0.39999},
            ]
            for row in rows[5:10]
        }
        steps, counts = contributions(design, x, y, events)
        self.assertEqual(float(sum(steps.values())), r["ba_diff"])
        self.assertEqual(sum(counts.values()), 10)
        values["r"][0] = np.nan
        with self.assertRaisesRegex(ValueError, "missing"):
            contrast(design, x, y, values)

    def test_paired_shift_variance(self):
        rows = example((("A", 40, 80), ("B", 40, 160)))
        _, x, y = next(contrasts(rows))
        a = np.tile([0.0, 2.0], 40)[:, None]
        b = a.copy()
        b[:40] *= 2
        b[40:] *= 3
        (r,) = contrast(Design(rows), x, y, {"a": a, "b": b, "r": a})
        # The paired movements alternate 0 and 2 on the left, 0 and 4 on the right.
        self.assertEqual(r["ba_diff"], 1.0)
        se = np.sqrt((0.5 + 0.75 * 4) / 39)
        self.assertAlmostEqual(r["ba_hi"], 1 + 1.95996398454 * se)
        self.assertAlmostEqual(r["ba_lo"], 1 - 1.95996398454 * se)

    def test_pair_inclusion(self):
        # Exhaust all samples, including a singleton census stratum.
        old = np.array([0, 0, 1, 1, 2, 2, 2])
        new = np.array([2, 1, 1, 1, 2, 2, 0])
        actual = dict.fromkeys(KINDS, 0)
        for i, j in combinations(range(len(old)), 2):
            if old[i] == old[j]:
                key = "tied" if new[i] == new[j] else "split"
            elif new[i] == new[j]:
                key = "joined"
            else:
                key = "reversed" if (old[i] < old[j]) != (new[i] < new[j]) else "steady"
            actual[key] += 1
        self.assertGreater(min(actual.values()), 0)
        p = Comparisons(Design(example()))
        self.assertEqual(p.N, 21)
        estimates = []
        for i, j in combinations(range(4), 2):
            idx = [i, j, 4, 5, 6]
            x, y = (p.orientation(v[idx]) for v in (old, new))
            summary = p.count(x, y, np.ones(5, dtype=bool))
            self.assertEqual(summary["n_pairs"], 10)
            estimates.append([p.N * summary[k] for k in KINDS])
        np.testing.assert_allclose(np.mean(estimates, axis=0), list(actual.values()))

    def test_pair_coverage(self):
        p = Comparisons(Design(example()))
        a = p.orientation(np.array([0, 1, np.nan, 0, 1]))
        b = p.orientation(np.zeros(5))
        valid = np.array([True, True, False, False, False])
        r = p.count(a, b, valid)
        self.assertAlmostEqual(r["coverage"], 6 / 21)
        self.assertEqual(r["joined"], 1)
        self.assertIsNone(r["reversed_if_strict"])
        self.assertEqual(p.count(b, a, valid)["split"], 1)
        self.assertIsNone(p.count(b, a, ~np.ones(5, dtype=bool))["tied"])

    def test_enumeration(self):
        design = Design(example())
        estimates = []
        variance = []
        for a, b in combinations([1.0, 4.0, 6.0, 10.0], 2):
            y = np.array([a, b, 3.0, 2.0, 1.0])
            estimates.append(np.average(y, weights=design.w))
            variance.append(design.variance(y))
        self.assertAlmostEqual(np.mean(estimates), 27 / 7)
        self.assertAlmostEqual(np.mean(variance), np.var(estimates))
        self.assertEqual(design.N, 7)
        np.testing.assert_allclose(design.genre_weights(), [0.5, 0.5, 1, 0, 0])
        self.assertAlmostEqual(effective_size(design.w), 49 / 11)

    def test_bootstrap(self):
        design = Design(example())
        y = np.array([1.0, 4.0, 3.0, 2.0, 1.0])
        w = design.replicates(count=10000)
        np.testing.assert_allclose(w[:, 2:], 1.0)
        np.testing.assert_allclose(w[:, :2].sum(1), 4.0)
        self.assertAlmostEqual(np.var(w @ y / 7), design.variance(y), delta=0.002)
        np.testing.assert_allclose(w, design.replicates(count=10000))
        self.assertEqual(paired_spread(y, y, w), {})
        self.assertIn("sd_hi", paired_spread(y, y**2, w))
        self.assertIsNone(design.intervals(y[:, None])[0]["lo"])
        d = Design(example((("A", 80, 100),)))
        x = (np.arange(80) % 2)[:, None]
        v = d.intervals(x, binary=True)[0]
        self.assertAlmostEqual(v["se"], np.sqrt(0.2 * 0.25 / 79))
        self.assertTrue(v["lo"] < 0.5 < v["hi"])
        self.assertIsNone(d.intervals(np.zeros((80, 1)), binary=True)[0]["hi"])

    def test_checks(self):
        for invalid in [
            [],
            example((("g", 1, 4),)),
            example() + example(),
            example()[:-1],
        ]:
            self.assertRaises(ValueError, Design, invalid)
        d = Design(example())
        self.assertRaises(ValueError, d.variance, np.arange(5), np.arange(5))
        self.assertRaises(ValueError, d.variance, np.arange(4))
        self.assertRaises(ValueError, d.intervals, np.arange(5)[:, None], binary=True)
        self.assertRaises(ValueError, d.variance, np.ones(5) * np.nan)

    def test_proportion_endpoints(self):
        design = Design(example((("a", 345, 5677), ("b", 21, 50), ("?", 8, 17))))
        observed = np.zeros((374, 3), dtype=bool)
        observed[:366, 0] = True
        observed[366:, 1] = True
        observed[0, 2] = True
        a, b, c = design.intervals(
            observed, binary=True, weights=design.genre_weights()
        )
        self.assertEqual(a["mean"], 1.0)
        self.assertEqual(b["mean"], 0.0)
        self.assertAlmostEqual(c["mean"], 1 / 690)

    def test_ties_and_direction(self):
        x = np.array([10.0, 0.0, 10.0, 1.0])
        w = np.array([1.0, 1.0, 2.0, 2.0])
        np.testing.assert_allclose(ranks(x, w), [0.75, 1 / 12, 0.75, 1 / 3])
        y = distribution(x, w)
        self.assertEqual(y["p50"], 1.0)
        self.assertAlmostEqual(y["mean"], 32 / 6)
        self.assertEqual(y["p95"], 10.0)
        p = pair_stats(x, -x, w)
        self.assertAlmostEqual(p["rank_corr"], -1.0)
        self.assertAlmostEqual(p["down"], 5 / 6)
        self.assertAlmostEqual(p["relative_mean"], -2)
        self.assertEqual(p["relative_n"], 3)
        self.assertIsNone(pair_stats(x, x * 0, w)["rank_corr"])
        self.assertRaises(ValueError, pair_stats, x, np.array([0, 1, np.nan, 3]), w)


if __name__ == "__main__":
    unittest.main()
