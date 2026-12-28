"""Check that the long-document study cannot impute LSA or double-count a band."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/validation"))
from census_incidence import counts
from census_moments import (
    MEASURES,
    SCALE,
    average,
    check_counts,
    check_histogram,
    frequency,
    integer_sum,
    moments,
    totals,
)
from tail_columns import COLUMNS, DELETIONS, without_lsa


class Tail(unittest.TestCase):
    def test_private_instrumentation_is_exact(self):
        self.assertEqual(len(COLUMNS), 135)
        self.assertFalse(any(k.startswith("lsa_") for k in COLUMNS))
        self.assertEqual(sum(map(len, DELETIONS.values())), 4)
        with tempfile.TemporaryDirectory() as d:
            tree = Path(d)
            for k, calls in DELETIONS.items():
                src = tree / k
                src.parent.mkdir(exist_ok=True)
                src.write_text("before\n" + "\n".join(calls) + "\nafter\n")
            without_lsa(tree)
            for k in DELETIONS:
                self.assertEqual((tree / k).read_text(), "before\nafter\n")
            with self.assertRaises(ValueError):
                without_lsa(tree)

    def setUp(self):
        self.row = {
            "n": 2,
            "columns": {
                "m": {
                    "changes": 1,
                    "numeric": 2,
                    "increases": 0,
                    "decreases": 1,
                    "sample": 0,
                }
            },
        }
        self.ref = {
            "changed_mean": "0.4",
            "n_changed": "0",
            "changed_lo": "0.2",
            "changed_hi": "0.5",
        }

    @patch("census_incidence.TOTAL", 8)
    def test_census_and_weighted_sample_are_distinct(self):
        result = counts([self.row] * 4, "m", self.ref)
        self.assertEqual(result["changes"], 4)
        self.assertEqual(result["exact_rate"], 0.5)
        self.assertAlmostEqual(result["sample_minus_exact_pp"], -10)
        self.assertEqual(result["interval"], "within")
        self.ref["changed_hi"] = "0.49"
        self.assertEqual(counts([self.row] * 4, "m", self.ref)["interval"], "outside")
        self.ref.update(changed_hi="", changed_lo="")
        self.assertEqual(
            counts([self.row] * 4, "m", self.ref)["interval"], "unavailable"
        )
        self.ref.update(changed_lo="0.2")
        with self.assertRaises(ValueError):
            counts([self.row] * 4, "m", self.ref)

    @patch("census_incidence.TOTAL", 8)
    def test_unpaired_changes(self):
        self.row["columns"]["m"].update(numeric=1, decreases=0)
        self.assertEqual(
            counts([self.row] * 4, "m", self.ref)["changes_without_numeric_pair"], 4
        )
        self.row["columns"]["m"].update(numeric=2)
        with self.assertRaises(ValueError):
            counts([self.row] * 4, "m", self.ref)

    @patch("census_incidence.TOTAL", 8)
    def test_inconsistent_assembly(self):
        with self.assertRaises(ValueError):
            counts([self.row] * 3, "m", self.ref)
        self.ref["n_changed"] = "1"
        with self.assertRaises(ValueError):
            counts([self.row] * 4, "m", self.ref)


class CensusMoments(unittest.TestCase):
    def test_quantile_definition_and_population_sd(self):
        q = np.array([5, -3, 2, 2], dtype=np.int64) * SCALE
        result = moments(q, "a", integer_sum(q))
        self.assertEqual(
            [result[f"p{i}_a"] for i in [5, 25, 50, 75, 95, 99]], [-3, -3, 2, 2, 5, 5]
        )
        self.assertAlmostEqual(result["sd_a"], np.std(q / SCALE))
        self.assertEqual(result["squares_a"], 42 * SCALE * SCALE)

    def test_differences_and_aggregate_checks(self):
        a = np.array([5, -3, 2, 2], dtype=np.int64)
        b = np.array([4, -3, 6, 2], dtype=np.int64)
        summary = totals(a, b)
        self.assertEqual(summary, [2, 1, 1, 6, 9, 5])
        row = {
            "n": 4,
            **dict(zip(MEASURES, summary, strict=True)),
            **average(summary, 4),
        }
        self.assertEqual(check_counts(row, 4), summary)
        row["sum_absolute_delta"] = 4
        with self.assertRaises(ValueError):
            check_counts(row, 4)
        f = frequency("all", "", [2, 0, 1, 1])
        check_histogram(f, 4, [2, 2])
        with self.assertRaises(ValueError):
            check_histogram(f, 4, [3, 2])

    def test_large_integer_sum(self):
        values = np.array([2**62, 2**62, 100], np.int64)
        self.assertEqual(integer_sum(values), 2**63 + 100)


if __name__ == "__main__":
    unittest.main()
