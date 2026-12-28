"""Failure and calibration checks for the dual-control benchmark."""

import json
import struct
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/validation/perf"))
import bench
import calibrate
import check_performance
import control_drift
import linux_stages
import platform_compare
import report
import resources
import signature
import subset
import timing
import worker_times
import workload


class Bench(unittest.TestCase):
    def test_worker_time_controls(self):
        log = (
            "startup=1 batch_work=2 other=0\n"
            "worker_seconds text=0.2 kenlm=0.05 nlpnet=2 lx=0 malt=0 metrics=1.03 "
            "run_check_wall=0 hits=3 skipped=0 trees=8\n"
        )
        parsed = worker_times.worker(log)
        self.assertEqual((parsed["metrics"], parsed["hits"]), (1.03, 3))
        for incorrect in (
            "",
            log + log,
            log.replace("lx=0", "lx=nan"),
            log.replace("trees=8", "trees=2"),
            log.replace("malt=0", "lx=0"),
            log.replace("text=0.2", "text=-0.2"),
        ):
            self.assertRaises(ValueError, worker_times.worker, incorrect)

    def test_workload_partition(self):
        data = {
            "bench": ({"x", "y"}, {"n": 2, "B_words": 17, "input_sha256": "h"}),
            "bench-ordinary": ({"x"}, {"n": 1, "B_words": 13}),
            "bench-tail": ({"y"}, {"n": 1, "B_words": 4}),
            "bench-long": ({"z"}, {"n": 1, "B_words": 30, "input_sha256": "long"}),
        }
        for name in ("bench", "bench-long"):
            ids, row = data[name]
            data["shared-" + name] = (ids, row.copy())
        with patch.object(workload, "describe", side_effect=lambda _, __, k: data[k]):
            self.assertEqual(len(workload.inventory(None, None, True)), 6)
            for name, change in (
                ("bench-long", ({"x"}, data["bench-long"][1])),
                ("bench-tail", ({"x"}, data["bench-tail"][1])),
                ("bench-tail", ({"y"}, {"n": 1, "B_words": 5})),
                ("shared-bench", ({"x", "y"}, {**data["bench"][1], "B_words": 16})),
            ):
                with self.subTest(name=name), patch.dict(data, {name: change}):
                    self.assertRaises(
                        ValueError,
                        workload.inventory,
                        None,
                        None,
                        name.startswith("shared-"),
                    )

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        self.dst = self.p / "sample"
        self.args = SimpleNamespace(
            build_a=self.p / "a",
            build_b=self.p / "b",
            models_a=self.p / "am",
            models_b=self.p / "bm",
            index_a=None,
            index_b=None,
            input=self.dst,
            controls=self.p,
            calls=1,
            profile="core",
            kind="cli",
            threads=1,
            pairs=10,
            mode="check",
            devices=None,
            host="native",
            verify_gpu=False,
        )
        for d in (self.args.build_a, self.args.build_b):
            d.mkdir()

    def test_public_recalculation(self):
        summary = []
        trials = []
        seals = {}
        for i, kind in enumerate(("cli", "cli", "api", "index")):
            name = f"run-{i}"
            options = {
                **vars(self.args),
                "mode": "confirm",
                "kind": kind,
                "threads": 2 if i == 1 else 1,
                "calls": 2 if kind == "api" else 1,
            }
            config = {
                "platform": {"system": "Darwin", "machine": "arm64", "cpus": 10},
                "options": options,
                "input": {"n": 8, "bytes": 2**20},
            }
            pairs = []
            for rep in range(10):
                pair = {}
                for rank, side in enumerate(("AB", "BA")[rep % 2]):
                    t = (2.0 + rep / 100 + (side == "B") / 2) / options["threads"]
                    calls = options["calls"]
                    pair[side] = {
                        "start": {
                            "utc": f"2026-01-01T00:00:{2 * rep + rank:02d}+00:00"
                        },
                        "background_cores": 3 if i == 1 else 0.1,
                        "wall": t + 1,
                        "startup": 0.5,
                        "loaded": t,
                        "rate": 8 * calls / (t + 1),
                        "mib_s": calls / (t + 1),
                        "complete_rate": 7 * calls / (t + 1),
                        "loaded_rate": 8 * calls / t,
                        "loaded_mib_s": calls / t,
                        "loaded_complete_rate": 7 * calls / t,
                        "eligible": 7,
                        "batch": t - 0.1,
                        "api_cpu": t,
                        "rss_mib": 256 + rep,
                        "cpu": t + 0.5,
                        "user": t,
                        "system": 0.5,
                        "major_faults": 0,
                        "minor_faults": 0,
                        "involuntary_switches": 0,
                        "gpu": {},
                    }
                pairs.append(pair)
            seals[name] = str(i) * 64
            stats, raw, _ = report.summarize(config, pairs, 0, seals[name], name)
            summary.append(stats)
            trials.extend(raw)
        curves = report.scaling(summary, dict.fromkeys(seals, "same"))
        tables = {"results": summary, "scaling": curves, "trials": trials}

        def save():
            hashes = {}
            for name, rows in tables.items():
                path = self.p / (name + ".csv")
                path.unlink(missing_ok=True)
                report.csv(path, rows)
                hashes[path.name] = signature.sha(path)
            (self.p / "manifest.json").write_text(
                json.dumps({"checksums": seals, "reports": hashes})
            )

        save()
        self.assertEqual(
            check_performance.audit(self.p),
            {"configurations": 4, "pairs": 40, "scaling": 10},
        )
        (self.p / "scaling.csv").write_text("")
        self.assertRaisesRegex(ValueError, "checksum", check_performance.audit, self.p)
        for row, key, bad in (
            (trials[0], "order", "BA"),
            (trials[10], "side", "A"),
            (trials[0], "loaded_rate", 1000),
            (trials[-1], "cpu", 99),
            (summary[0], "wall_lo", 1),
            (summary[0], "rate_verdict", "preserved"),
            (summary[1], "rate_verdict", "regression"),
            (summary[1], "pressure", "normal"),
            (summary[2], "loaded_rate_last", 2),
            (summary[3], "peak_B", 1),
            (curves[-1], "efficiency", 0),
            (curves[4], "base", "run-1"),
        ):
            with self.subTest(key=key), patch.dict(row, {key: bad}):
                save()
                self.assertRaises(ValueError, check_performance.audit, self.p)

    def test_input(self):
        def sample(ids, text):
            pq.write_table(pa.table({"document_id": ids, "text": text}), self.dst)

        sample(["a", "b"], ["Olá", "Mundo"])
        a, data = signature.source(self.dst, self.p / "encoded")
        self.assertEqual(data["content"], signature.sha(self.p / "encoded"))
        self.assertEqual(data["characters"], 8)
        self.assertEqual(data["bytes"], 9)
        sample(["a", "b"], ["Olá", "mundo"])
        b, changed = signature.source(self.dst)
        self.assertEqual(a, b)
        self.assertNotEqual(data["content"], changed["content"])
        self.assertNotEqual(data["sha256"], changed["sha256"])
        sample(["a", "a"], ["a", "b"])
        self.assertRaises(ValueError, signature.source, self.dst)
        sample(["a", "b"], ["a", None])
        self.assertRaises(ValueError, signature.source, self.dst)

    def test_value_order_and_mask(self):
        def result(x=0, ids=("a", "b"), cols=("x", "y"), mask=False):
            return signature.Outputs(
                list(ids),
                list(cols),
                np.array([[x, np.nan], [3.0, np.inf]]),
                np.array([[False, mask], [False, False]]),
            )

        old = result()
        bench.compare_output(old, result(-0.0))
        for other in [
            result(np.nextafter(0.0, 1.0)),
            result(cols=("y", "x")),
            result(ids=("b", "a")),
            result(mask=True),
        ]:
            self.assertNotEqual(old.fingerprint(), other.fingerprint())
            self.assertRaises(ValueError, bench.compare_output, other, old)
        self.assertEqual(old.cross(result(mask=True))["columns"], {"y": 1})
        self.assertRaises(ValueError, result, ids=("a", "a"))

    def test_platform_drift_cannot_hide_a_changed_cell(self):
        def result(x, missing, ids=("a", "b")):
            return signature.Outputs(
                list(ids),
                ["span"],
                np.array([[x], [np.nan]]),
                np.array([[False], [missing]]),
            )

        mac = result(0.97991, True)
        linux = result(0.9799, False)
        self.assertRaises(ValueError, bench.compare_output, linux, mac)
        report = platform_compare.compare(linux, mac)
        self.assertEqual(report["positions"], 2)
        self.assertEqual(report["columns"], {"span": 2})
        self.assertEqual(
            report["delta"],
            [[0, "span", 0.97991, 0.9799], [1, "span", "null", "nan"]],
        )
        self.assertEqual(platform_compare.compare(mac, mac)["delta"], [])
        other_order = result(0.97991, True, ("b", "a"))
        self.assertRaises(ValueError, platform_compare.compare, mac, other_order)

    def test_cross_host_steps_follow_columns(self):
        left = signature.Outputs(
            ["x", "y"],
            ["span", "words"],
            np.array([[0.1, 2], [np.nan, 3]]),
            np.array([[False, False], [False, False]]),
        )
        right = signature.Outputs(
            left.ids,
            left.names,
            np.array([[0.10001, 2], [np.nan, 3]]),
            np.array([[False, False], [True, False]]),
        )
        start = np.zeros_like(left.missing)
        diff, active = control_drift.contrast(left, right, start, left.names)
        self.assertEqual((diff["new"], diff["state"], diff["resolved"]), (2, 1, 0))
        self.assertEqual(diff["max_abs"], 0.00001)
        smaller = left.subset(["words"])
        same, _ = control_drift.contrast(smaller, smaller, active, left.names)
        self.assertEqual(same["resolved"], 0)
        self.assertEqual(same["positions"], 2)
        smaller = left.subset(["span"])
        same, _ = control_drift.contrast(smaller, smaller, active, left.names)
        self.assertEqual(same["resolved"], 2)

    def test_stage_source_verification(self):
        revision = "a" * 40
        tree = self.p / revision[:7]
        (tree / "src").mkdir(parents=True)
        (tree / "CMakeLists.txt").write_text("cmake")
        source = tree / "src/engine.cpp"
        source.write_text("original")
        path = self.p / "sources.json"
        inputs = {revision: linux_stages.inventory(tree)}
        linux_stages.save(path, inputs)
        seal = signature.sha(path)
        with patch.object(linux_stages, "REVISIONS", [revision]):
            self.assertEqual(linux_stages.verify(self.p, seal), inputs)
            self.assertRaises(ValueError, linux_stages.verify, self.p, "bad")
            source.write_text("modified")
            self.assertRaises(ValueError, linux_stages.verify, self.p, seal)
            source.unlink()
            self.assertRaises(ValueError, linux_stages.verify, self.p, seal)
            source.symlink_to(path)
            self.assertRaises(ValueError, linux_stages.verify, self.p, seal)

    def test_api_payloads(self):
        names = signature.PROFILES["full"]
        values = np.zeros(len(names), dtype="<f8")
        keys = ["yngve", "simple_word_ratio", "verbs_standard_deviation"]
        for k, payload in zip(keys, signature.SPECIAL, strict=True):
            values.view("<u8")[names.index(k)] = payload
        for name in ["verbs_min", "lsa_span_mean", "positive_words"]:
            values[names.index(name)] = np.nan
        data = (
            signature.field("NILCOUTPUT1")
            + struct.pack("<6Q", 1, len(names), 1, 2, 3, 2)
            + signature.field("abc")
        )
        data += b"".join(map(signature.field, names)) + values.tobytes()
        self.dst.write_bytes(data)

        def parse():
            return signature.api(self.dst, "full", ["abc"], 2)

        result, meta = parse()
        self.assertEqual(meta["calls"], 2)
        self.assertEqual(
            {k for i, k in enumerate(names) if result.missing[0, i]},
            set(keys) | {"verbs_min", "lsa_span_mean"},
        )
        self.assertTrue(np.isnan(result.values[0, names.index("positive_words")]))
        for bad in (data[:-1], data + b"\0", data.replace(b"abc", b"xyz")):
            self.dst.write_bytes(bad)
            self.assertRaises(ValueError, parse)

    def test_series(self):
        self.assertEqual(calibrate.select([1.01, 1, 0.99, 1])["pairs"], 10)
        for values in ([1.0, 1.0, 1.1, 1.1], [1.0, 1.09, 1.0, 1.1]):
            self.assertEqual(calibrate.select(values)["pairs"], 12)
            self.assertEqual(calibrate.select(1 / np.array(values))["pairs"], 12)
        self.assertRaises(ValueError, calibrate.select, [1, 1])
        self.assertEqual(
            list(bench.schedule(4)),
            [(-1, "AB"), (0, "AB"), (1, "BA"), (2, "AB"), (3, "BA")],
        )
        self.assertEqual(
            report.ratio([[10, 11]] * 10, confirm=True)["verdict"], "preserved"
        )
        self.assertEqual(
            report.ratio([[10, 11]] * 10, confirm=True, reverse=True)["verdict"],
            "regression",
        )
        self.assertEqual(
            report.ratio([[10, 10]] * 10, confirm=True, reverse=True)["verdict"],
            "preserved",
        )
        self.assertEqual(
            report.ratio([[10, 9]] * 10, confirm=True)["verdict"], "regression"
        )
        self.assertEqual(
            report.ratio([[10, 11]] * 9, confirm=True)["verdict"], "inconclusive"
        )
        self.assertEqual(report.ratio([[10, 11]] * 10)["verdict"], "inconclusive")
        r = report.ratio([[10, 11], [10, 9]] * 5, confirm=True)
        self.assertEqual((r["AB"], r["BA"], r["verdict"]), (1.1, 0.9, "inconclusive"))
        self.assertRaises(ValueError, report.ratio, [[1, 0]])

    def test_measures(self):
        self.assertEqual(timing.rss_mib(1048576, "Darwin"), 1)
        self.assertEqual(timing.rss_mib(1024, "Linux"), 1)
        self.assertRaises(ValueError, timing.rss_mib, 1, "unknown")
        with patch("os.cpu_count", return_value=8):
            self.assertEqual(timing.background((100, 200), (500, 600), 3, 1), 1)
            self.assertIsNone(timing.background((100, 200), (99, 200), 3, 1))
            self.assertIsNone(timing.background((100, 200), (100, 200), 3, 1))
        with patch("os.cpu_count", return_value=2):
            ticks = [3, 4, 5, 6, 7, 8, 9, 10]
            self.assertEqual(timing.processor_ticks(ticks, 2), (38, 14))
            self.assertRaises(ValueError, timing.processor_ticks, ticks, 1)
            self.assertRaises(ValueError, timing.processor_ticks, ticks[:-1], 2)
        out, err = self.p / "o", self.p / "e"
        out.write_text("10 2 5")
        err.write_text("startup=1 batch_work=0.9 other=0.1\n")
        self.assertEqual(timing.cli_times(out, err, 10, 3)["loaded"], 1)
        for row in ("11 2 5", "10 2 4", "10 -1 5", "10 inf 1"):
            out.write_text(row)
            self.assertRaises(ValueError, timing.cli_times, out, err, 10, 3)
        good = {"swaps": 0, "start": {"supply": "AC"}, "end": {"supply": "AC"}}
        self.assertIsNone(bench.valid_pair({"A": good, "B": good}))
        for bad in [
            {**good, "swaps": 1},
            {**good, "start": {"supply": "battery"}},
            {**good, "end": {"supply": "AC", "thermal": "CPU_Speed_Limit = 70"}},
        ]:
            self.assertIsNotNone(bench.valid_pair({"A": good, "B": bad}))

    def test_background(self):
        def level(values):
            pairs = [
                {"A": {"background_cores": a}, "B": {"background_cores": b}}
                for a, b in values
            ]
            return report.interference({"system": "Darwin", "cpus": 10}, pairs)[
                "pressure"
            ]

        self.assertEqual(level([(None, 0.0)]), "unknown")
        self.assertEqual(level([(1.0, 0.0)] * 4), "normal")
        self.assertEqual(level([(1.0, 0.0)] * 3 + [(3.0, 3.0)]), "high")
        self.assertEqual(level([(2.0, 2.0)] * 4), "high")

    def test_config(self):
        opts = self.args
        bench.validate(opts)
        self.assertEqual(
            bench.commands(opts, "A", self.dst)[-10:-6],
            ["--batch-size", "8192", "--prefetch", "1"],
        )
        opts.profile = "full"
        self.assertEqual(
            bench.commands(opts, "B", self.dst)[-10:-6],
            ["--batch-size", "2048", "--prefetch", "0"],
        )
        opts.kind = "api"
        self.assertEqual(
            bench.commands(opts, "B", self.dst)[1:],
            [str(self.p / "input.bin"), str(opts.models_b), "full", "-", "1", "-", "1"],
        )
        opts.mode = "confirm"
        for invalid in [
            {"pairs": 8},
            {"pairs": 11},
            {"host": "virtual"},
            {"index_b": self.dst},
            {"build_a": opts.build_b},
        ]:
            self.assertRaises(
                ValueError, bench.validate, SimpleNamespace(**{**vars(opts), **invalid})
            )
        with patch.dict(
            "os.environ", {"NILC_TRACE": "1", "OMP_DYNAMIC": "TRUE", "NILC_POOL": "1"}
        ):
            env = bench.env(opts)
            self.assertEqual(env["OMP_DYNAMIC"], "FALSE")
            self.assertNotIn("NILC_TRACE", env)
            self.assertNotIn("NILC_POOL", env)

    def test_gpu(self):
        self.assertEqual(timing.validate_cards("0,12"), [0, 12])
        for devices in ("0,0", "00", "1,", ",2", "-1"):
            self.assertRaises(ValueError, timing.validate_cards, devices)
        info = [["0", "gpu-0", "bus", "gpu", "driver", "1024", "8"]]
        sample = (0, [["0", "20", "9"]], {"gpu-0": 12})
        good = timing.summarize_gpu(info, [sample])["0"]
        self.assertEqual((good["active"], good["pid_peak_mib"]), (1, 12))
        for bad in [[], [(0, sample[1], {})], [(0, [["0", "20", "0"]], sample[2])]]:
            self.assertRaises(ValueError, timing.summarize_gpu, info, bad)

    def test_integrity(self):
        bench.write(self.dst, {"bytes": 1})
        digest = signature.sha(self.dst)
        self.assertEqual(report.log(self.dst, digest)["bytes"], 1)
        self.assertRaises(FileExistsError, bench.write, self.dst, {})
        self.dst.write_text(json.dumps({"bytes": 2}))
        self.assertRaises(ValueError, report.log, self.dst, digest)
        (self.p / "seal.json").write_bytes(self.dst.read_bytes())
        self.assertRaises(ValueError, bench.controls, self.p, digest, self.dst)

    def test_file_identity(self):
        expected = {"source": ("f", 1, 2, 3, 4, 5)}
        with patch.object(bench, "stat", return_value=expected):
            bench.check_stat(None, expected, "pre")
        for change, current in [
            ("inode", {"source": ("f", 1, 7, 3, 4, 5)}),
            ("ctime", {"source": ("f", 1, 2, 3, 4, 7)}),
            ("file set", {}),
        ]:
            with patch.object(bench, "stat", return_value=current):
                self.assertRaisesRegex(
                    ValueError, change, bench.check_stat, None, expected, "during"
                )

    def test_convert_preserves_alternatives(self):
        dest = self.p / "converted"
        dest.mkdir()
        for name in ("brwac", "hyp", "nouns", "delaf"):
            mode = "2691373903" if name == "brwac" else "preferred"
            rows = "x\tV\tir\t0\nx\tV\tser\t1\nx\tN\tteste\t1\n"
            (self.p / (name + ".tsv")).write_text(
                f"#nilc-{name}-v2\t{mode}\n" + (rows if name == "delaf" else "á\t1\n")
            )
        self.assertEqual(
            resources.convert(self.p, dest),
            {"selected": 2, "different_fallback": 1, "delaf_records": 3},
        )
        self.assertEqual((dest / "brwac.tsv").read_text(), "á\t1\n")
        self.assertEqual(
            (dest / "delaf.tsv").read_text(),
            "x\tV\tser\nx\tN\tteste\nx\tV\tir\n",
        )
        for name, data in (("duplicate", "1"), ("absent", "0")):
            out = self.p / name
            out.mkdir()
            (self.p / "delaf.tsv").write_text(
                "#nilc-delaf-v2\tpreferred\n" + f"x\tV\tir\t{data}\nx\tV\tser\t{data}\n"
            )
            self.assertRaises(ValueError, resources.convert, self.p, out)

    def test_split(self):
        fake = (None, None, None, {"B": {"failed_rows": []}}, {})
        with patch.object(subset, "controls", return_value=fake):

            def project(indices):
                subset.extract(
                    self.dst, indices, self.p, "sealed", self.dst, self.p / "out"
                )

            for bad in ([], [1, 1], [-1], [2, 1]):
                self.assertRaisesRegex(ValueError, "bad selection", project, bad)
            self.dst.write_bytes(b"preserve")
            self.assertRaisesRegex(ValueError, "output exists", project, [1])
            self.assertEqual(self.dst.read_bytes(), b"preserve")
            fake[3]["B"]["failed_rows"] = [1]
            self.assertRaisesRegex(ValueError, "syntax failure", project, [1])

    def test_scaling(self):
        row = {
            "run": "one",
            "mode": "confirm",
            "host": "native",
            "os": "Linux",
            "arch": "aarch64",
            "devices": "cpu",
            "input": "bench",
            "profile": "core",
            "kind": "api",
            "indexed": True,
            "shared": False,
            "calls": 1,
            "threads": 1,
            "loaded_rate_A": 10,
            "loaded_rate_B": 12,
        }
        two = {
            **row,
            "threads": 2,
            "run": "two",
            "loaded_rate_A": 15,
            "loaded_rate_B": 24,
        }
        key = {"one": "a", "two": "a"}
        result = report.scaling([two, row], key)
        self.assertEqual(
            [
                (r["side"], r["speedup"], r["efficiency"])
                for r in result
                if r["threads"] == 2
            ],
            [("A", 1.5, 0.75), ("B", 2.0, 1.0)],
        )
        self.assertRaises(ValueError, report.scaling, [row, row], key)
        self.assertEqual(len(report.scaling([row, two], {**key, "two": "b"})), 2)
        for override in (
            {"shared": True},
            {"calls": 2},
            {"profile": "full"},
            {"indexed": False},
        ):
            self.assertEqual(len(report.scaling([row, {**two, **override}], key)), 2)


if __name__ == "__main__":
    unittest.main()
