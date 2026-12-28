"""Direct, deliberately small controls for the independent corpus calculations."""

import hashlib
import itertools
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/validation"))
from check_supplement import SIZES, combine, public_counts
from lsa_check import evaluate, moments, normalize, projection, signature, vectors
from lsa_panel import COMBINED, ISOLATE, REV, counts, isolate, paths, progression
from lsa_replay import direct, precision, replay
from rechecks import KINDS, aggregate, decode


class TimingPanelChecks(unittest.TestCase):
    def test_transitions(self):
        scores = counts([0.25, 0, 1, 0], [0.25, 1, 0, 0.5], [0.25, 1, 1, 0.2])
        self.assertEqual(scores["equal_a"], 2)
        self.assertEqual(scores["equal_b"], 2)
        for key in ("loss", "gain", "both_different"):
            self.assertEqual(scores[key], 1)
        self.assertEqual(scores["n"], 4)
        self.assertEqual(scores["max_abs_a"], 1)
        self.assertEqual(scores["max_abs_b"], 1)
        self.assertEqual(scores["changed"], 3)

    def test_multiple_changes_until_agreement(self):
        sequence = [
            ("A", {"x": [0, 1, 1]}),
            ("middle", {"x": [0.5, 1, 0]}),
            ("final", {"x": [1, 1, 1]}),
        ]
        observed = progression(sequence, {"x": [1, 1, 1]})
        self.assertEqual(
            paths(sequence)["x"],
            [{"steps": [], "count": 1}, {"steps": ["middle", "final"], "count": 2}],
        )
        with self.assertRaises(ValueError):
            paths(sequence + [("short", {"x": [0, 1]})])
        self.assertEqual(
            observed["middle"],
            {"changed": 2, "equal_a": 2, "equal_b": 1, "gain": 0, "loss": 1},
        )
        self.assertEqual(
            observed["final"],
            {"changed": 2, "equal_a": 1, "equal_b": 3, "gain": 2, "loss": 0},
        )
        with self.assertRaises(ValueError):
            progression(sequence, {"y": [1, 1, 1]})
        with self.assertRaises(ValueError):
            progression(sequence + sequence, {"x": [1, 1, 1]})

    def test_unpaired_or_invalid(self):
        self.assertRaises(ValueError, counts, [1], [1], [])
        self.assertRaises(ValueError, counts, [], [], [])
        for x in (None, float("nan"), 0.9999999, True, "RuntimeError"):
            self.assertRaises(ValueError, counts, [0], [0], [x])

    @patch("lsa_panel.replay")
    @patch("lsa_panel.model_hashes", return_value={})
    @patch("lsa_panel.inventory", return_value={})
    def test_no_silent_factor_replacement(self, inventory, model_hashes, replay):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            binary = folder / "only25"
            artifact = b"same"
            binary.write_bytes(artifact)
            record = binary.with_suffix(".json")
            meta = {
                "source": {
                    "rev": REV["A"],
                    "override": ISOLATE["only26"],
                    "combined": COMBINED,
                },
                "artifacts": {"only25": hashlib.sha256(artifact).hexdigest()},
            }
            args = SimpleNamespace(
                check=True,
                isolate=(folder, folder, folder / "measurements"),
                input=binary,
            )
            steps = [("A", {}), ("25+26", {})]
            record.write_text(json.dumps(meta))
            with self.assertRaisesRegex(ValueError, "wrong single-change build"):
                isolate(args, [], {}, steps)
            meta["source"]["override"] = ISOLATE["only25"]
            record.write_text(json.dumps(meta))
            with self.assertRaisesRegex(ValueError, "missing single-change run"):
                isolate(args, [], {}, steps)
            binary.write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "wrong single-change build"):
                isolate(args, [], {}, steps)
            replay.assert_not_called()


class SupplementChecks(unittest.TestCase):
    def row(self, panel, lo, hi, part="all"):
        n = hi - lo
        r = {
            "part": part,
            "panel": panel,
            "first": lo,
            "stop": hi,
            "B": 2 * n,
            "R": 2 * n,
            "documents": n,
        }
        if part == "all":
            r.update(
                dd=n,
                ds=2 * n,
                sd=2 * n,
                ss=n,
                pairs=6 * n,
                inspected=n,
                sentences=4 * n,
            )
        else:
            r.update(skipped=n, slots=257 * n)
        return r

    def test_split_and_separate_coverage(self):
        rows = [self.row(p, 0, n) for p, n in SIZES.items() if p != "main-extreme"]
        rows += [self.row("official", 0, 12, k) for k in ("given", "span")]
        rows += [self.row("main-extreme", 0, 16), self.row("main-extreme", 16, 24)]
        rows[-1]["R"] = 0
        result = combine(rows)
        self.assertEqual(result["carolina"]["all"]["R"], 2384)
        self.assertEqual(result["carolina"]["all"]["B"], 2400)
        self.assertNotIn("span", result["carolina"])
        self.assertEqual(public_counts(result), result["carolina"]["all"])
        self.assertRaises(ValueError, combine, rows[:-1])
        self.assertRaises(ValueError, combine, rows[1:])
        self.assertRaises(
            ValueError, combine, rows + [self.row("main-extreme", 15, 17)]
        )

    def test_inconsistent_subset(self):
        x = self.row("main-extreme", 0, 8)
        y = self.row("main-extreme", 10, 11, "span")
        for r in (
            dict(x, pairs=0),
            dict(x, inspected=49),
            dict(x, R=17),
            dict(x, documents=7),
            dict(x, B=0),
            dict(y, slots=256),
        ):
            self.assertRaises(ValueError, combine, [r], True)
        self.assertFalse(combine([x, y], True)["complete_enumeration"])

    def test_shards_without_direct_observations(self):
        rows = [self.row(p, 0, n) for p, n in SIZES.items()]
        rows += [self.row("official", 0, 12, k) for k in ("given", "span")]
        for i in (7, 9):
            rows.append(dict(self.row("main-extreme", i, i + 1, "given"), R=0))
        data = combine(rows)
        self.assertEqual(public_counts(data)["B"], 2400)
        self.assertEqual(data["carolina"]["given"]["R"], 0)
        self.assertEqual(data["carolina"]["given"]["B"], 4)
        for invalid in (
            dict(data, complete_enumeration=False),
            dict(data, ranges=sorted(data["ranges"] + [data["ranges"][0]])),
            dict(data, ranges=data["ranges"][1:]),
            dict(data, carolina={"all": data["carolina"]["all"]}),
        ):
            self.assertRaises(ValueError, public_counts, invalid)
        self.assertRaises(ValueError, combine, [dict(rows[0], dd=-1, ss=73)], True)
        del rows[-1]["R"]
        self.assertRaisesRegex(ValueError, "missing count", combine, rows)


class ProbeChecks(unittest.TestCase):
    def row(self, n=24, attempted=1, accepted=1, **overrides):
        calls = dict.fromkeys(KINDS, (0, 0))
        calls.update(pairs=(1, 31), span=(1, 2000), quick=(1, 800))
        calls.update(overrides)
        fields = [str(x) for k in KINDS for x in calls[k]]
        return " ".join(["counts", str(n), str(attempted), str(accepted), *fields])

    def test_reject_bad_trace(self):
        for value in [
            self.row(23),
            self.row(attempted=0),
            self.row(accepted=0, replay=(1, 1)),
            self.row(pairs=(2, 31)),
            self.row(span=(0, 0)),
            self.row(stable=(0, 1)),
            self.row(solve=(1, -1)),
            self.row() + " 0",
        ]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                decode(value)

    def test_nested_timers(self):
        rows = [
            dict(decode(self.row(22, 0, 0)), band=0),
            dict(decode(self.row(accepted=0, stable=(1, 600))), band=1),
            dict(decode(self.row()), band=2),
            dict(
                decode(self.row(replay=(1, 500), stable=(1, 450), solve=(2, 300))),
                band=3,
            ),
        ]
        with self.assertRaisesRegex(ValueError, "empty band"):
            list(aggregate("B", rows[:-1]))
        all_rows = {r["kind"]: r for r in aggregate("B", rows) if r["band"] == "all"}
        self.assertEqual(set(all_rows), set(KINDS))
        self.assertEqual(all_rows["span"]["sentences"], 94)
        self.assertEqual(all_rows["quick"]["attempted"], 3)
        self.assertEqual(all_rows["quick"]["accepted"], 2)
        self.assertEqual(all_rows["quick"]["calls"], 3)
        self.assertEqual(all_rows["solve"]["calls"], 2)
        self.assertEqual(all_rows["solve"]["documents"], 1)
        self.assertAlmostEqual(all_rows["solve"]["ms_per_call"], 0.00015)
        self.assertAlmostEqual(all_rows["span"]["thread_cpu_ms"], 0.008)
        self.assertIsNone(all_rows["mean_replay"]["ms_per_call"])


class NumericalChecks(unittest.TestCase):
    def test_all_pairs(self):
        rng = np.random.default_rng(612)
        for n in [0, 1, 2, 3, 7, 29, 65]:
            x = rng.normal(size=(n, 6))
            x[1::4] = 0
            direct = []
            for a, b in itertools.combinations(x, 2):
                den = np.linalg.norm(a) * np.linalg.norm(b)
                direct.append(float((a @ b) / den) if den else 0)
            expected = (np.mean(direct), np.std(direct)) if direct else (0.0, 0.0)
            np.testing.assert_allclose(moments(normalize(x)), expected, atol=2e-14)
        x = np.tile(np.array([1.0, 0.0]), (9, 1))
        self.assertEqual(moments(x), (1.0, 0.0))

    def test_mixed_precision(self):
        ids = np.array([0, 2, -1, 0, 1])
        ends = np.array([1, 2, 2, 3, 5])
        flags = precision(ids, ends)
        np.testing.assert_array_equal(flags[0], [1, 1, 0, 0, 1])
        np.testing.assert_array_equal(flags[1], [1, 1, 1, 0, 0])
        rows = np.array(
            [[1.0, 0.0], [1.0, 1.0], [0.0, 0.0], [0.001, 0.001], [2.0, 0.0]]
        )
        history = np.array(
            [
                [1.0, 0.0],
                [1.0, 0.5],
                [1.0, 0.5],
                [2.001 / 3, 1.001 / 3],
                [6.001 / 5, 1.001 / 5],
            ]
        )
        all_pairs = direct("all", rows, history, flags)
        self.assertEqual(len(all_pairs), 10)
        self.assertEqual(all_pairs[0], float(np.float32(1) / np.sqrt(np.float32(2))))
        self.assertEqual(all_pairs[1], 0)
        self.assertAlmostEqual(all_pairs[2], 1 / np.sqrt(2), places=14)
        self.assertNotEqual(all_pairs[0], all_pairs[2])
        self.assertEqual(all_pairs[3], 1)
        result = replay(
            rows, history, flags, ["lsa_adj_mean", "lsa_givenness_std", "lsa_all_mean"]
        )
        self.assertEqual(result["lsa_adj_mean"]["published"], 0.35355)
        self.assertEqual(
            result["lsa_all_mean"]["published"], round(float(all_pairs.mean()), 5)
        )
        self.assertGreater(result["lsa_givenness_std"]["published"], 0)
        with self.assertRaisesRegex(ValueError, "span"):
            replay(rows, history, flags, ["lsa_span_mean"])

    def test_cumulative_precision(self):
        # Unknown words promote the complete prefix, even earlier known rows.
        model = np.array([[2.0**24, 1.0], [1.0, 3.0], [-(2.0**24), 1.0]])
        ids = np.array([0, 1, 2, -1, 1], dtype=np.int32)
        ends = np.array([0, 2, 3, 4, 4, 5])

        def avg(which):
            if not len(which):
                return np.zeros(2)
            return np.array(
                [
                    model[t].astype(np.float32) if t >= 0 else np.full(2, 0.001)
                    for t in which
                ]
            ).mean(0)

        expected = [avg(ids[a:b]) for a, b in zip([0, *ends[:-1]], ends, strict=True)]
        prefix = [avg(ids[:b]) for b in ends]
        meta = {
            "sentences": hashlib.sha256(b"".join(map(signature, expected))).hexdigest(),
            "prefixes": {
                str(i + 1): hashlib.sha256(signature(x)).hexdigest()
                for i, x in enumerate(prefix)
            },
        }
        x, past = vectors(ids, ends, model, meta)
        np.testing.assert_array_equal(x, expected)
        np.testing.assert_array_equal(past, prefix)
        self.assertEqual(past[2, 0], 0)
        self.assertEqual(past[3, 0], 1.001 / 4)
        with self.assertRaisesRegex(ValueError, "prefix sum"):
            vectors(ids, ends, model + 1, meta)

    def test_independent_projection(self):
        rng = np.random.default_rng(612)
        for n, d, h in [
            (0, 3, 0),
            (1, 3, 0),
            (8, 3, 1),
            (19, 5, 0),
            (21, 5, 2),
            (85, 7, 0),
        ]:
            x = rng.normal(size=(n, d))
            if h:
                x[:, :h] = 0
            x[::9] = 0
            history = np.cumsum(x, axis=0) / np.arange(1, n + 1)[:, None]
            scores, bound = projection(x, history)
            direct = []
            for i in range(1, n):
                a = x[:i].T.copy()
                if i > d:
                    a[:, 0] = history[i - d - 1]
                coef = np.linalg.lstsq(a, x[i], rcond=None)[0]
                y = a @ coef
                den = np.linalg.norm(y) * np.linalg.norm(x[i])
                direct.append(x[i] @ y / den if den else 0.0)
            np.testing.assert_allclose(scores, direct, atol=1.0e-12)
            if h:
                self.assertEqual(bound, 0)
            if n == 85:
                self.assertGreater(bound, d)
            if n < 2:
                self.assertTrue(all(v == 0 for v in evaluate(x, history)[0].values()))

    def test_first_column(self):
        # At equality use all d past sentences, only later replace column 0.
        x = np.array([[1.0, 0.0], [0.0, 1.0], [1.0, 0.0], [0.0, 0.0], [1.0, 0.0]])
        history = np.cumsum(x, axis=0) / np.arange(1, 6)[:, None]
        np.testing.assert_allclose(projection(x, history)[0], [0, 1, 0, 1])
        example = evaluate(x, history)[0]
        self.assertAlmostEqual(
            example["lsa_givenness_mean"], (1 / np.sqrt(2) + 2 / np.sqrt(5)) / 4
        )


if __name__ == "__main__":
    unittest.main()
