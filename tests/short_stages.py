"""The sequence can pass through the endpoint more than once."""

import json
import sys
import unittest
from collections import Counter
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/validation"))
from perf.signature import Outputs
from short_factors import counts, exposure
from short_stages import OTHER, SOURCE, add, quantized, source_diff, stage_stats, verify


def sample():
    return Outputs(["x", "y", "z"], ["field"], np.zeros((3, 1)), np.zeros((3, 1), bool))


class Transitions(unittest.TestCase):
    def test_repeated_transitions(self):
        before, middle, after = sample(), sample(), sample()
        middle.values[:3, 0] = [1, 2, 3]
        after.values[:3, 0] = [0, 2, 4]
        key = before.names[0]
        first, second = stage_stats(), stage_stats()
        x = add(first, before, middle, after)
        y = add(second, middle, after, after)
        self.assertEqual((first["affected"], second["affected"]), (3, 2))
        self.assertEqual(first["left"][key], 1)
        self.assertEqual(first["reached"][key], 1)
        self.assertEqual(second["reached"][key], 2)
        self.assertEqual(int((x & y).sum()), 2)
        self.assertEqual(int(((x | y) & ~before.delta(after)).sum()), 1)
        with patch("short_stages.SIZES", [2, 4]):
            self.assertEqual(float(source_diff([20, 41])), 0.0000025)
        with self.assertRaises(ValueError):
            quantized(np.array([0.000001]))

    def setUp(self):
        self.report = Mock()
        self.report.read_text.return_value = json.dumps(
            {
                "bands": [
                    {
                        "n": 3,
                        "columns": {
                            "positive_words": {"changes": 2},
                            "negative_words": {"changes": 0},
                        },
                    }
                ]
            }
        )
        self.data = {
            "report": "00" * 32,
            "controls": "11" * 32,
            "receipts": "22" * 32,
            "sources": [SOURCE, OTHER],
            "N": [2, 1],
            "metrics": ["positive_words", "negative_words"],
            "sequence": ["1", "2"],
            "revisions": {"a": "33" * 32, "b": "44" * 32},
            "changes": {"positive_words": 2},
            "cancelled": {"positive_words": 1},
            "histogram": {"0": 3, "1": 1, "2": 2},
            "steps": {
                "1": {
                    "affected": 3,
                    "changes": {"positive_words": 3},
                    "left": {"positive_words": 1},
                    "reached": {"positive_words": 1},
                },
                "2": {
                    "affected": 2,
                    "changes": {"positive_words": 2},
                    "left": {},
                    "reached": {"positive_words": 2},
                },
            },
            "sums": {
                "A": [[0, 0], [0, 0]],
                "1": [[200000, 0], [100000, 0]],
                "2": [[100000, 0], [50000, 0]],
                "final": [[100000, 0], [50000, 0]],
            },
        }

    def check(self, data):
        with (
            patch.multiple(
                "short_stages",
                SIZES=self.data["N"],
                SEQUENCE=self.data["sequence"],
                CORE=self.data["metrics"],
                STAGES=[{"revision": rev} for rev in self.data["revisions"]],
                published_report=Mock(),
                sha=Mock(return_value=self.data["report"]),
            ),
            redirect_stdout(StringIO()),
        ):
            verify(data, self.report)

    def test_valid_path(self):
        self.check(self.data)

    def test_inconsistent_summaries(self):
        for key, change in (
            ("recorded twice", lambda d: d["histogram"].update({"01": 1})),
            ("missing step", lambda d: d["steps"].pop("2")),
            ("wrong total", lambda d: d["sums"]["1"][0].__setitem__(0, 200001)),
            ("untouched", lambda d: d["sums"]["1"][1].__setitem__(1, 1)),
            ("wrong column", lambda d: d.update(cancelled={"negative_words": 1})),
            ("too few texts", lambda d: d["steps"]["1"].update(affected=2)),
            ("impossible", lambda d: d["steps"]["1"].update(left={})),
            ("wrong digest", lambda d: d.update(receipts="abc")),
            ("endpoint", lambda d: d["sums"]["final"][0].__setitem__(0, 99999)),
            ("wrong type", lambda d: d["steps"]["2"].update(affected=2.0)),
        ):
            with self.subTest(fault=key), self.assertRaises(ValueError):
                data = deepcopy(self.data)
                change(data)
                self.check(data)


class Factors(unittest.TestCase):
    def test_all_orders_and_cancellation(self):
        totals = {"columns": {}, "documents": Counter()}
        a, left, right, both = sample(), sample(), sample(), sample()
        # The first document is changed by either fix in isolation,
        # the second only by their interaction, the third only by #1.
        left.values[:, 0] = [1, 0, 3]
        right.values[:, 0] = [2, 0, 0]
        both.values[:, 0] = [0, 4, 3]
        exposure(a, left, right, both, totals)
        self.assertEqual(counts(totals["columns"]["field"]), [2, 2, 1, 3, 2])
        self.assertEqual(counts(totals["documents"]), [2, 2, 1, 3, 2])
        self.assertEqual(totals["documents"]["15"], 1)

    def test_union_and_missing_state(self):
        totals = {"columns": {}, "documents": Counter()}

        def double():
            return Outputs(
                ["doc"], ["x", "y"], np.zeros((1, 2)), np.zeros((1, 2), bool)
            )

        a, left, right, both = double(), double(), double(), double()
        left.values[0, 0] = both.values[0, 0] = 1
        right.missing[0, 1] = both.missing[0, 1] = True
        exposure(a, left, right, both, totals)
        self.assertEqual(counts(totals["documents"]), [1, 1, 1, 1, 1])
        self.assertEqual(counts(totals["columns"]["x"]), [1, 0, 0, 1, 1])
        self.assertEqual(counts(totals["columns"]["y"]), [0, 1, 1, 0, 1])


if __name__ == "__main__":
    unittest.main()
