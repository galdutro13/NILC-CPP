"""Offline checks of Linux benchmark scheduling, statistics and parity gates."""

import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/phase2"))
os.environ.setdefault("D", str(Path("build").resolve()))
from paired import interval, schedule, summary
from trial import compare


class PairedTests(unittest.TestCase):
    def test_order(self):
        self.assertEqual(
            list(schedule(2)),
            [
                (-1, "base"),
                (-1, "candidate"),
                (0, "base"),
                (0, "candidate"),
                (1, "candidate"),
                (1, "base"),
            ],
        )

    def test_commands(self):
        for devices in ([], ["--devices", "0,1"]):
            lines = subprocess.check_output(
                [
                    sys.executable,
                    "tools/phase2/paired.py",
                    "official",
                    "--base",
                    "old",
                    "--candidate",
                    "new",
                    "--threads",
                    "4",
                    "--cpus",
                    "0-3",
                    "--index",
                    "same.idx",
                    "--dry-run",
                    *devices,
                ],
                text=True,
            ).splitlines()
            self.assertEqual(len(lines), 44)
            for start in (0, 22):
                group = [shlex.split(line) for line in lines[start : start + 22]]
                profile = "core" if start == 0 else "full"
                for command, (rep, side) in zip(group, schedule(10)):
                    self.assertEqual(command[:3], [profile, str(rep), side])
                    self.assertEqual(command[6], "old" if side == "base" else "new")
                    self.assertEqual(command[command.index("--profile") + 1], profile)
                    self.assertEqual(command[command.index("--index") + 2 :], devices)
                    command[6] = "exe"
                    command[command.index("--output") + 1] = "out"
                    self.assertEqual(command[3:], group[0][3:])

    def test_statistics(self):
        for rate, verdict in [
            (0.97, "regression"),
            (1, "preserved"),
            (1.1, "preserved"),
        ]:
            self.assertEqual(interval([(1, rate)] * 10)["verdict"], verdict)
        self.assertEqual(interval([(1, 2)] * 9)["verdict"], "inconclusive")
        self.assertEqual(
            interval([(1, 0.95), (1, 1.05)] * 5)["verdict"], "inconclusive"
        )
        with self.assertRaises(ValueError):
            interval([(1, float("nan"))])
        row = {
            "rate": 1.0,
            "loaded_rate": 2.0,
            "compared": 145,
            "different": 0,
            "rss_KiB": 24,
            "gpu_samples": 1,
            "gpu_util": 0,
            "gpu_peak_mib": 122,
        }
        pairs = [{"base": row, "candidate": row}] * 10
        with self.assertRaises(ValueError):
            summary(pairs, True)
        row["gpu_util"] = 70
        self.assertEqual(summary(pairs, True)["base"]["peak_gpu_mib"], 122)
        row["different"] = 1
        with self.assertRaises(ValueError):
            summary(pairs, False)

    def test_mismatch(self):
        with tempfile.TemporaryDirectory() as work:
            a, b = Path(work) / "a", Path(work) / "b"
            for dest, values in [(a, [1.0, None]), (b, [1.00001, float("nan")])]:
                pq.write_table(pa.table({"document_id": ["a", "b"], "x": values}), dest)
            self.assertEqual(compare(a, a, b, metrics=["x"]), (2, {"x": 2}))


if __name__ == "__main__":
    unittest.main()
