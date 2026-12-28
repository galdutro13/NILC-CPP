"""Check the supplemental census without any corpus data."""

import json
import sys
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/validation"))
from perf.signature import Outputs
from short_reference import FIELDS, check_summary
from short_reference import compare as compare_eight
from short_stable import compare
from short_texts import (
    CORE,
    FULL,
    LX,
    MORPH,
    REPORTS,
    accumulate,
    band,
    check_controls,
    checked_band,
    chunks,
    compare_sample,
    counts,
    detect,
    no_words,
    sha,
)


def sample():
    keys = sorted(FULL)
    ids = ["0", "1", "2", "3", "4"]
    shape = (len(ids), len(keys))
    return Outputs(ids, keys, np.zeros(shape), np.zeros(shape, bool))


class ShortTexts(unittest.TestCase):
    def test_all_reference_transitions(self):
        rows = {k: Counter() for k in FIELDS}
        for after, before in ((1, 1), (0, 0), (1, 0), (0, 1), (2, 3)):
            compare_eight(
                dict.fromkeys(FIELDS, 1),
                dict.fromkeys(FIELDS, before),
                dict.fromkeys(FIELDS, after),
                rows,
            )
        source = {"columns": {k: {"changes": 3} for k in FIELDS}}
        with patch("short_reference.EXPECTED", [5]):
            check_summary(rows, source)
            self.assertTrue(all(len(t) == 5 for t in rows.values()))
            source["columns"]["words"]["changes"] = 4
            with self.assertRaises(ValueError):
                check_summary(rows, source)
        with self.assertRaises(ValueError):
            compare_eight(
                dict.fromkeys(FIELDS, None),
                dict.fromkeys(FIELDS, 0),
                dict.fromkeys(FIELDS, 0),
                rows,
            )

    def test_conditioned_controls(self):
        path = REPORTS / "short-texts.json"
        report = json.loads(path.read_text())
        digest = sha(path)
        core = json.loads((REPORTS / "short-stable.json").read_text())
        syntax = json.loads((REPORTS / "short-syntax.json").read_text())
        check_controls(report, digest, core, syntax)
        with self.assertRaises(ValueError):
            check_controls(report, digest, syntax, core)
        with self.assertRaises(ValueError):
            check_controls(report, "0" * 64, core, syntax)
        broken = syntax["scores"]["B"]
        broken["counts"]["equal"] -= 1
        with self.assertRaises(ValueError):
            check_controls(report, digest, core, syntax)
        broken["counts"]["different"] = 1
        broken["differences"]["words"] = 1
        with self.assertRaises(ValueError):
            check_controls(report, digest, core, syntax)

    def test_reference_is_a_separate_comparison(self):
        a = {"a": 0, "b": 1, "c": None, "d": np.nan, "e": 0}
        b = {"a": 0, "b": 1.00001, "c": 0, "d": np.nan, "e": "ValueError"}
        totals, diff = compare(a, b)
        self.assertEqual(totals, {"equal": 1, "different": 1, "unpaired": 3})
        self.assertEqual(diff, {"b": 1})
        with self.assertRaises(ValueError):
            compare(a, {"a": 0})

    def test_survey_and_census_agree(self):
        rows = [
            {"metric": k, "band": 1, "N": 5, "n": 1, "n_changed": 0, "proportion": 0}
            for k in FULL
        ]
        survey = [{"profile": "core", "band": 1, "n_changed": 0, "count_mean": 0}]

        def tables(filename):
            return rows if filename == "group-metrics.csv" else survey

        a = sample().subset(CORE)
        b = sample().subset(CORE)
        b.values[0, 0] = 1
        with patch("short_texts.tables", tables), patch("short_texts.EXPECTED", [5, 5]):
            for index in (1, 0):
                output = counts(1)
                accumulate(output, a, b, np.zeros(5, bool), [{}] * 5, [index], [5.0])
                if index:
                    row = checked_band(1, output)
                    self.assertEqual(row["core"]["histogram"], {"0": 4, "1": 1})
                    self.assertNotIn("full", row)
                else:
                    with self.assertRaises(ValueError):
                        checked_band(1, output)

    def test_empty_morphology(self):
        output = sample()
        pos = output.names.index("words")
        output.values[1:, pos] = 2
        for field in MORPH:
            output.missing[0, output.names.index(field)] = True
        self.assertEqual(no_words(output), 1)
        i = output.names.index("adverbs_min")
        output.missing[1, i] = True
        with self.assertRaises(ValueError):
            no_words(output)
        output.missing[1, i] = False
        output.missing[0, i] = False
        with self.assertRaises(ValueError):
            no_words(output)

    def test_length_and_batches(self):
        self.assertEqual(
            [band(n) for n in [1, 213, 214, 2888, 2889]], [0, 0, 1, 1, None]
        )
        with self.assertRaises(ValueError):
            band(0)
        blocks = list(chunks(Path("work"), 0, 16385))
        self.assertEqual([(a, b) for a, b, _ in blocks], [(0, 16384), (16384, 16385)])
        self.assertNotEqual(blocks[0][2], blocks[1][2])

    def test_core_band_never_implies_syntax_is_stable(self):
        a = sample().subset(sorted(CORE))
        b = sample().subset(sorted(CORE))
        b.values[2, 0] = 1
        result = counts(1)
        flags = np.zeros(5, bool)
        empty = [{} for _ in flags]
        accumulate(result, a, b, flags, empty, [2], [1])
        self.assertEqual(result["core"][1], 1)
        self.assertNotIn("full", result)
        self.assertNotIn("invalid_b", result)
        self.assertNotIn("dep_distance", result["columns"])
        with self.assertRaises(ValueError):
            accumulate(counts(), a, b, flags, empty, [], [])
        with self.assertRaises(ValueError):
            detect(a, b, ~flags, empty)

    def test_diagnostics_and_numeric_states(self):
        a, b = sample(), sample()
        col = a.names.index("dep_distance")
        u, v = (a.names.index(k) for k in CORE[:2])
        a.values[0, u] = b.values[0, u] = np.nan
        a.values[1, v] = 1.00001
        b.values[1, v] = 1.0
        a.values[2, u] = -1
        b.missing[2, v] = True
        b.missing[4, col] = True
        partial = np.array([False, False, False, True, False])
        errors = [{}, {}, {}, {}, {"dep_distance": "dep_incomplete"}]
        changed, valid, up, down = detect(a, b, partial, errors)
        self.assertEqual(changed.sum(axis=1).tolist(), [0, 1, 2, len(LX), 1])
        self.assertEqual(int(up.sum()), 1)
        self.assertEqual(int(down.sum()), 1)
        self.assertEqual(int((~valid).sum()), 3)
        result = counts()
        accumulate(result, a, b, partial, errors, [0, 3], [4, 3])
        self.assertEqual(result["core"][0], 3)
        self.assertEqual(result["full"][0], 1)
        self.assertEqual(result["core_sample"], 0)
        self.assertEqual(result["full_sample"], 1)
        self.assertEqual(result["columns"][min(LX)]["mass"], 3)
        with self.assertRaises(ValueError):
            detect(a, b, partial, errors[1:])
        with self.assertRaises(ValueError):
            accumulate(counts(), a, b, partial, errors, [0, 3], [7])

    def test_sample_replay(self):
        a, b = sample(), sample()
        lookup = {side: {"1": dict.fromkeys(a.names, 0.0)} for side in "AB"}
        survey = {"1": {"band": 1}}
        self.assertEqual(compare_sample(a, b, survey, lookup, 1), [1])
        with self.assertRaises(ValueError):
            compare_sample(a, b, survey, lookup, 0)
        b.missing[1, 0] = True
        with self.assertRaises(ValueError):
            compare_sample(a, b, survey, lookup, 1)
        b.missing[1, 0] = False
        a.values[1, 0] = 0.00001
        with self.assertRaises(ValueError):
            compare_sample(a, b, survey, lookup, 1)


if __name__ == "__main__":
    unittest.main()
