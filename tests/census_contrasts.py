"""Check the contrast re-count without reading a single corpus document."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/validation"))
from census_contrasts import (
    REPORT,
    cross_steps,
    direct,
    fields,
    input_tables,
    order,
    sum_scores,
    support,
    weighted,
)
from extend_census import SOURCE, USP, selected


class Domains(unittest.TestCase):
    def test_inclusion(self):
        def choice(n, g="PRODUCT_REVIEW_COM_W", s=SOURCE):
            return selected({"length": n, "genre": g, "source": s})

        self.assertEqual(
            [choice(n) for n in (213, 214, 2888, 2889, 90896, 90897)],
            [None, "extra", "extra", "third", "third", None],
        )
        self.assertIsNone(choice(215, s="other"))
        self.assertEqual(choice(215, "USP_RADIO_JOU_W", USP), "extra")
        self.assertEqual(choice(215, "SECTION_JOU_W", USP), "extra")
        self.assertIsNone(choice(215, "OTHER", USP))

    def test_available_columns(self):
        rows, sizes = input_tables()
        self.assertEqual(len(sizes), 10)
        self.assertEqual(sum(n for n, _ in sizes.values()), 382822)
        self.assertEqual(sum(n for _, n in sizes.values()), 881)
        unseen = [
            r
            for r in rows
            if not all(r["metric"] in fields(k) for p in support(r) for k in p)
        ]
        self.assertEqual(len(unseen), 14)
        self.assertEqual({r["support"] for r in unseen if r["axis"] == "genre"}, {"2"})
        self.assertEqual({r["a"] for r in unseen if r["axis"] == "band"}, {"1"})

    def test_quantization_and_missing(self):
        matrix = np.array([[0.00001, 2.0], [-3.0, 1.5], [0, np.nan]])
        mask = np.array([True, False, False])
        missing = np.zeros_like(matrix, dtype=bool)
        missing[1, 0] = True
        self.assertEqual(
            sum_scores(matrix, missing, mask).tolist(), [[1, 1, 1], [350000, 200000, 1]]
        )
        with self.assertRaises(ValueError):
            sum_scores(matrix, missing, ~mask)
        matrix[0, 0] = 0.000001
        with self.assertRaises(ValueError):
            sum_scores(matrix, missing, mask)

    def test_same_mass_for_both_sides(self):
        rows = {
            "l1": (2, 0, 2),
            "r1": (8, 2, 1),
            "l2": (1, 10, 10),
            "r2": (4, 10, 10),
        }
        records = {
            k: {"N": n, "n": 1, "totals": {"z": [a * n, a, 0, b * n, b, 0]}}
            for k, (n, a, b) in rows.items()
        }
        pairs = [("l1", "r1"), ("l2", "r2")]
        result = weighted(records, pairs, "z", False)
        self.assertEqual(result, weighted(records, pairs, "z", True))
        # Each first block has common mass 10/15. Scores are in units of 1e-5.
        self.assertEqual(result["a_diff"], 4 / 300000)
        self.assertEqual(result["b_diff"], -2 / 300000)
        self.assertEqual(result["ba_diff"], -2 / 100000)
        self.assertEqual(result["order"], "reversed")
        records["r2"]["totals"]["z"][2] = 1
        self.assertIsNone(weighted(records, pairs, "z", False))
        self.assertEqual(result, weighted(records, pairs, "z", True))

    def test_ties(self):
        self.assertEqual(
            [order(a, b) for a, b in [(0, 0), (0, 1), (-1, 0), (-1, -2), (1, -1)]],
            ["tie", "split", "joined", "preserved", "reversed"],
        )

    def test_source_sums_across_experiments(self):
        def group(label, size, a, b):
            return {
                "key": ["PRODUCT_REVIEW_COM_W", label, 0],
                "N": size,
                "totals": {"positive_words": [a, 0, 0, b, 0, 0]},
            }

        steps = {
            "N": [7, 4],
            "sources": ["a", "b"],
            "metrics": ["positive_words"],
            "sums": {"A": [[10], [12]], "final": [[5], [10]]},
        }
        records = [group("b", 4, 12, 10), group("a", 7, 10, 5)]
        cross_steps(records, steps)
        with self.assertRaises(ValueError):
            cross_steps(records[:1], steps)
        for index in (0, 2, 3, 5):
            counts = records[1]["totals"]["positive_words"]
            counts[index] += 1
            with self.assertRaises(ValueError):
                cross_steps(records, steps)
            counts[index] -= 1


class DirectChecks(unittest.TestCase):
    def test_invalid_reference_summaries(self):
        root = REPORT.parent
        files = ("census-lx", "census-usp", "soft-hyphen")
        support_file = root / "census-support.json"

        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch)
            for stem in files:
                dest = path / (stem + ".json")
                dest.write_bytes((root / dest.name).read_bytes())
            direct(path, support_file)

            def reject(stem, change):
                dest = path / (stem + ".json")
                original = dest.read_bytes()
                record = json.loads(original)
                change(record)
                dest.write_text(json.dumps(record))
                with self.assertRaises(ValueError):
                    direct(path, support_file)
                dest.write_bytes(original)

            for stem in files:
                reject(stem, lambda r: r["reference"].update(ref="0" * 40))
            reject("soft-hyphen", lambda r: r["equal"].update(frazier=4))
            reject("census-lx", lambda r: r["counts"]["both"].update(n=1))
            reject("census-lx", lambda r: r["counts"]["old_only"].update(lost=3))
            reject("census-usp", lambda r: r.update(support="0" * 64))
            reject(
                "census-usp",
                lambda r: r["metrics"]["SECTION_JOU_W"]["negative_words"].update(
                    sum_R=0
                ),
            )
            reject(
                "census-usp",
                lambda r: r["metrics"]["USP_RADIO_JOU_W"]["words"].update(gain=40),
            )


if __name__ == "__main__":
    unittest.main()
