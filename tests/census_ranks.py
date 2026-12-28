"""Cross-check tie bounds by enumerating every possible pair of selections."""

import itertools
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/validation"))
from census_ranks import bounds, correlation, ranks, screening


def selections(codes, k):
    strict = {i for i, x in enumerate(codes) if x == 2}
    tie = [i for i, x in enumerate(codes) if x == 1]
    if not 0 <= k - len(strict) <= len(tie):
        return []
    return [strict.union(x) for x in itertools.combinations(tie, k - len(strict))]


class Ranks(unittest.TestCase):
    def test_all_partitions(self):
        for n in range(1, 7):
            for pairs in itertools.combinations_with_replacement(range(9), n):
                table = np.bincount(pairs, minlength=9).reshape(3, 3).tolist()
                a = [x // 3 for x in pairs]
                b = [x % 3 for x in pairs]
                for k in range(1, n + 1):
                    left, right = selections(a, k), selections(b, k)
                    if left and right:
                        costs = [len(x - y) for x in left for y in right]
                        self.assertEqual(
                            bounds(table, n, k),
                            {"min_replaced": min(costs), "max_replaced": max(costs)},
                        )

    def test_bad_counts(self):
        with self.assertRaises(ValueError):
            bounds([[0] * 3] * 3, 2, 1)
        with self.assertRaises(ValueError):
            bounds([[0] * 3, [0] * 3, [0, 0, 2]], 2, 1)
        with self.assertRaises(ValueError):
            bounds([[2] * 3, [0, -1, 1], [0] * 3], 6, 3)

    def test_centered_with_ties(self):
        a = ranks(np.array([1, 1, 8, 3, 8]))
        self.assertEqual(a.tolist(), [-3, -3, 3, 0, 3])
        self.assertEqual(correlation(36, -36, 36, 5), -1.0)
        self.assertIsNone(correlation(36, 0, 0, 5))
        with self.assertRaises(ValueError):
            correlation(36, 37, 36, 5)
        for p in itertools.product(range(3), repeat=5):
            got = ranks(np.array(p))
            want = [sum((x > y) - (x < y) for y in p) for x in p]
            self.assertEqual(got.tolist(), want)

    def test_both_directions(self):
        a, b = np.array([-2, -1, 0, 0, 1, 2]), np.array([-1, -2, 1, 0, 3, 2])
        for sign in (-1, 1):
            qa, qb = sign, sign + 1
            out = screening(a, b, qa, qb, sign)
            old = {i for i, x in enumerate(a) if sign * x > sign * qa}
            new = {i for i, x in enumerate(b) if sign * x > sign * qa}
            self.assertEqual(
                (out["same_cut"], out["same_cut_both"]), (len(new), len(new & old))
            )
            for i, row in enumerate(out["table"]):
                for j, count in enumerate(row):
                    self.assertEqual(
                        count,
                        sum(
                            (np.sign(x - qa) * sign + 1, np.sign(y - qb) * sign + 1)
                            == (i, j)
                            for x, y in zip(a, b, strict=True)
                        ),
                    )


if __name__ == "__main__":
    unittest.main()
