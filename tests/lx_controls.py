"""Check the distinction between exposure, a changed score and a failed tree."""

import io
import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/validation"))

from lx_census import groups, summarize
from lx_domains import categories, tabulate
from lx_inputs import group_label, measure
from lx_reference import classify, complete, diagnostic, order, reconcile
from lx_shapes import counts as compare_trees
from lx_spacing import EXTRA, inputs
from panel import LX
from spacing_effects import examples, lx_cases


class Exposure(unittest.TestCase):
    def test_no_partial_call_as_complete(self):
        group = Counter(calls=1, complete=1, reference_error=6)
        data = {"changed": group, "unchanged": Counter()}
        self.assertFalse(complete(data, 2))
        self.assertTrue(complete(data, 1))
        group["unavailable"] = 1
        self.assertFalse(complete(data, 1))
        group.update(complete=-1, unavailable=-1)
        self.assertFalse(complete(data, 1))
        self.assertFalse(complete({}, 0))

    def test_reconcile(self):
        first = {"yngve": "RuntimeError", "frazier": 1.23456}
        second = {"frazier": 1.23456, "min_noun_phrase": 0}
        self.assertEqual(reconcile(first, second), {**first, **second})
        for repeated in (
            {"frazier": 1.23455},
            {"yngve": 0},
            {"frazier": "RuntimeError"},
        ):
            with self.assertRaises(ValueError):
                reconcile(first, repeated)

    def test_tree_comparison(self):
        a, b, c = "(ROOT(N))", "(ROOT(V))", "(ROOT(NP(N)))"
        result = compare_trees([a, b, c, c], [b, c, a, c], [b, b, b, c])
        self.assertEqual(
            (result["gained"], result["lost"], result["neither"]), (1, 1, 1)
        )
        self.assertEqual((result["old_equal"], result["new_equal"]), (2, 2))
        self.assertEqual(result["changed"], 3)
        self.assertEqual(compare_trees([a], [b], "RuntimeError")["unavailable"], 1)
        with self.assertRaises(ValueError):
            compare_trees([a], [b], [])

    def test_lx_counts(self):
        mixed = [
            ["\u200bCasa\u2060", "e\u200b\u180eescola", "."],
            ["\u2060\u200b"],
            ["fim"],
        ]
        counts, old, new = measure(mixed, io.BytesIO(b"Casa e escola .\n\nfim\n"))
        self.assertEqual(group_label(counts), "dropped_and_split")
        self.assertEqual((counts["general_tokens"], counts["lx_tokens"]), (5, 5))
        self.assertEqual((counts["affected_sentences"], counts["emptied"]), (2, 1))
        self.assertEqual(
            (counts["trimmed"], counts["dropped"], counts["split"]), (1, 1, 1)
        )
        self.assertEqual((old["lx_max_tokens"], new["lx_max_tokens"]), (3, 4))
        self.assertEqual((old["lx_trees"], new["lx_trees"]), (3, 2))
        with self.assertRaises(ValueError):
            measure(mixed, io.BytesIO(b"Casa e escola .\nfim\n"))

    def test_lx_limit(self):
        for n in (698, 699, 700):
            text = "\u200b".join(["a"] * n)
            expected = (" ".join(["a"] * n) + "\n").encode()
            counts, old, new = measure([[text]], io.BytesIO(expected))
            self.assertEqual(group_label(counts), "split")
            self.assertEqual(old["lx_omitted"], 0)
            self.assertEqual(new["lx_max_tokens"], n)
            self.assertEqual(new["lx_omitted"], int(n > 699))
            self.assertEqual(new["lx_trees"], int(n <= 699))

    def test_single_boundary(self):
        for token, label, expected in (
            ("\u2060", "dropped", ""),
            ("a\u180e", "edge_only", "a"),
            ("a\u200c", "no_mark_in_tokens", "a\u200c"),
        ):
            counts, _, _ = measure([[token]], io.BytesIO((expected + "\n").encode()))
            self.assertEqual(group_label(counts), label)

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

    def test_domains(self):
        self.assertEqual(
            [
                categories({"length": i, "source": "s", "genre": "g"})["band"]
                for i in (213, 214, 2888, 2889, 90896, 90897)
            ],
            ["0", "1", "1", "2", "2", "3"],
        )
        row = {
            "uid": "unique",
            "length": 3,
            "text": "a\u200bb",
            "source": "s",
            "genre": "one",
        }
        a = dict.fromkeys(LX, 0.0)
        a.update(document_id="unique", lx_trees=1, lx_max_tokens=1, lx_omitted=0)
        b = dict(a, lx_max_tokens=2, yngve=0.12345)
        states = {"before": {}, "after": {}}
        info = summarize([row], [(a, b)], states)
        info["frame"] = {
            "size": 2,
            "n": 1,
            "marks": {"U+200B": 1, "U+2060": 0, "U+180E": 0},
        }
        size = {
            ("source", "s"): 2,
            ("band", "0"): 2,
            ("genre", "one"): 1,
            ("genre", "two"): 1,
        }
        counts = list(tabulate([row], [(a, b)], info, size))
        self.assertEqual(counts[0]["changed_per_eligible"], 0.5)
        self.assertEqual(counts[0]["changed_per_exposed"], 1)
        self.assertIsNone(counts[2]["changed_per_exposed"])
        del size["genre", "two"]
        with self.assertRaises(ValueError):
            list(tabulate([row], [(a, b)], info, size))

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

    def test_diagnostic(self):
        a = dict.fromkeys(LX, 5.0)
        rows = [
            {"length": 10 + i, "text_sha": str(i), "text": "\u200b"} for i in range(13)
        ]
        rows[7]["length"] = 20001
        rows[9]["text"] = "\u2060"
        values = [
            (a, dict(a, yngve=v)) for v in (None, 5, 5, 5, 5, 6, 6, None, 6, 5, 7, 1, 7)
        ]
        self.assertEqual(
            list(diagnostic(rows, values)),
            [
                (0, True),
                (1, False),
                (2, False),
                (3, False),
                (5, True),
                (6, True),
                (8, True),
                (9, False),
                (10, True),
                (11, True),
                (7, True),
            ],
        )


if __name__ == "__main__":
    unittest.main()
