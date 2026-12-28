"""Check the distinction between exposure, a changed score and a failed tree."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/validation"))

from lx_census import groups, summarize
from lx_reference import classify, order
from lx_spacing import EXTRA, inputs
from panel import LX
from spacing_effects import examples, lx_cases


class Exposure(unittest.TestCase):
    def test_cases(self):
        all_cases, pairs = examples()
        keys = lx_cases(all_cases)
        self.assertEqual(len(keys), 30)
        self.assertEqual(len(set(inputs()) & set(all_cases)), 30)
        self.assertEqual(len(inputs()), 50)
        self.assertTrue(set(pairs) < keys)
        for key in keys:
            self.assertEqual(inputs()[key], all_cases[key])

    def test_partition(self):
        records = [
            {"length": n} for n in (14, 500, 15_000, 1_490_000, 1_500_000, 2_800_000)
        ]
        buckets = list(groups(records))
        self.assertEqual([len(batch) for _, batch in buckets], [3, 1, 1, 1])
        self.assertEqual([r for _, batch in buckets for r in batch], records)
        self.assertEqual(list(groups([])), [])

    def test_diagnostics(self):
        rows = [
            {"uid": i, "text": f"a{ch}b"}
            for i, ch in enumerate([EXTRA[1], EXTRA[1], EXTRA[2], "".join(EXTRA)])
        ]
        template = dict.fromkeys(LX, 1.0)
        example = dict(template, lx_trees=1, lx_omitted=0, lx_max_tokens=3)
        values = [
            (dict(example, document_id=i), dict(example, document_id=i))
            for i in range(len(rows))
        ]
        # No change, only an audit change, real changes, then invalidation.
        values[1][1]["lx_max_tokens"] += 1
        values[2][1].update(frazier=0.99999, yngve=2)
        values[3][1].update(dict.fromkeys(LX))
        values[3][1]["lx_trees"] = 0
        states = {"before": {}, "after": {3: dict.fromkeys(LX, "lx_incomplete")}}
        result = summarize(rows, values, states)
        self.assertEqual(result["documents_by_character"]["U+200B"], 2)
        self.assertEqual(result["changed_documents"], 2)
        self.assertEqual(result["changed_cells"], 8)
        self.assertEqual(result["changed_status_documents"], 1)
        self.assertEqual(result["changed_audit_documents"], 2)
        self.assertEqual(result["lx"]["frazier"]["max_absolute"], 0.00001)
        self.assertEqual(result["lx"]["frazier"]["decreases"], 1)
        self.assertEqual(result["lx"]["yngve"]["increases"], 1)
        self.assertEqual(result["lx"]["yngve"]["numeric"], 1)
        self.assertEqual(result["lx"]["std_noun_phrase"]["numeric"], 0)
        self.assertIsNone(result["lx"]["std_noun_phrase"]["mean_delta_changed"])
        with self.assertRaises(ValueError):
            summarize(rows, values[::-1], states)
        with self.assertRaises(ValueError):
            summarize(rows, values[:-1], states)

    def test_partial_reference(self):
        a, b = dict.fromkeys(LX, 0.0), dict.fromkeys(LX, 1.0)
        b["mean_noun_phrase"] = None
        partial = {
            "yngve": 0.0,
            "frazier": 1.0,
            "max_noun_phrase": 2.0,
            "mean_noun_phrase": "RuntimeError",
        }
        result = classify(a, b, partial)
        self.assertEqual(result["published"], 3)
        self.assertEqual(result["unavailable"], 2)
        self.assertEqual(result["both_failed"], 1)
        self.assertEqual(result["reference_error"], 1)
        self.assertEqual(result["neither"], 1)
        self.assertEqual(result["gained"], 1)
        self.assertEqual(result["lost"], 1)
        with self.assertRaises(ValueError):
            classify(a, b, {"yngve": None})

    def test_changed_priority(self):
        a, b = dict.fromkeys(LX, 0.0), dict.fromkeys(LX, 1.0)
        rows = [{"length": i, "text_sha": str(i)} for i in range(7)]
        values = [(a, b if i in (0, 2, 3) else a) for i in range(7)]
        self.assertEqual(
            list(order(rows, values)),
            [
                (0, True),
                (3, True),
                (2, True),
                (1, False),
                (6, False),
                (4, False),
                (5, False),
            ],
        )


if __name__ == "__main__":
    unittest.main()
