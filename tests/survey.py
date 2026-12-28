"""Small finite populations with analytical answers. Uses no private data."""

import sys
import unittest
from itertools import combinations
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/validation"))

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
