"""Recompute a public benchmark table from paired trials alone.

Each input directory must represent one campaign per hardware / input /
configuration. No private documents, stage receipts, build or runner imports.
"""

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from statistics import median

import numpy as np


def require(ok, message):
    if not ok:
        raise ValueError(message)


def rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        table = csv.DictReader(f)
        require(
            len(table.fieldnames) == len(set(table.fieldnames)),
            f"duplicate field in {path.name}",
        )
        for row in table:
            require(
                None not in row and None not in row.values(),
                f"ragged row in {path.name}",
            )
            yield row


def verify(row, field, expected):
    actual = row[field]
    if isinstance(expected, (float, int)):
        ok = (
            actual
            and math.isfinite(float(actual))
            and math.isclose(float(actual), expected, rel_tol=1e-12)
        )
    else:
        ok = actual == ("" if expected is None else expected)
    require(ok, f"{row['run']} {field}: got {actual!r}, expected {expected!r}")


@lru_cache(maxsize=8)
def resample(n):
    return np.random.default_rng(2026).integers(n, size=(10_000, n))


def interval(ratios):
    # Compute medians from sorted order statistics, then linearly interpolate
    # the two percentiles. Draw whole A/B pairs, never the two sides separately.
    n = len(ratios)
    sorted_rows = np.sort(np.asarray(ratios)[resample(n)], axis=1)
    boot = np.sort((sorted_rows[:, (n - 1) // 2] + sorted_rows[:, n // 2]) / 2)

    def value(q):
        i, frac = divmod((len(boot) - 1) * q, 1)
        a, b = boot[int(i) : int(i) + 2]
        return (
            float(a + (b - a) * frac) if frac < 0.5 else float(b - (b - a) * (1 - frac))
        )

    return value(0.025), value(0.975)


def check_stat(row, field, a, b, confirm):
    require(
        all(math.isfinite(x) and x > 0 for x in a + b),
        f"{row['run']} {field} positive values",
    )
    ratios = [y / x for x, y in zip(a, b, strict=True)]
    lo, hi = interval(ratios)
    half = len(ratios) // 2
    for label, vector in (
        ("A", a),
        ("B", b),
        ("median", ratios),
        ("AB", ratios[::2]),
        ("BA", ratios[1::2]),
        ("first", ratios[:half]),
        ("last", ratios[half:]),
    ):
        verify(row, field + "_" + label, median(vector) if vector else None)
    verify(row, field + "_lo", lo)
    verify(row, field + "_hi", hi)
    verdict = "inconclusive"
    if confirm:
        left, right = (
            (lo, hi) if field.endswith(("rate", "mib_s")) else (2 - hi, 2 - lo)
        )
        if right < 1:
            verdict = "regression"
        elif left >= 1:
            verdict = "preserved"
    verify(row, field + "_statistical_verdict", verdict)
    if row["pressure"] in ("high", "unknown"):
        verdict = "inconclusive"
    verify(row, field + "_verdict", verdict)


def check_rates(row, trial):
    verify(trial, "cpu", float(trial["user"]) + float(trial["system"]))
    if row["kind"] == "index":
        return
    n = int(row["n"])
    eligible = int(row["complete_" + trial["side"]])
    require(0 <= eligible <= n, f"{row['run']} eligible")
    require(
        float(trial["startup"]) + float(trial["loaded"])
        <= 1.00002 * float(trial["wall"]),
        f"{row['run']} timers",
    )
    scale = {"loaded_": "loaded"}
    if row["kind"] == "cli":
        scale[""] = "wall"
    for prefix, timer in scale.items():
        per_sec = int(row["calls"]) / float(trial[timer])
        verify(trial, prefix + "rate", n * per_sec)
        verify(trial, prefix + "complete_rate", eligible * per_sec)
        verify(trial, prefix + "mib_s", int(row["bytes"]) * per_sec / 2**20)


def check_run(row, trials, cpus):
    name = row["run"]
    n = int(row["pairs"])
    confirm = row["mode"] == "confirm" and row["host"] == "native"
    require(n > 0 and (not confirm or n >= 10 and n % 2 == 0), f"{name} pair count")
    require(len(trials) == 2 * n, f"{name} trials")
    require(row["kind"] in ("api", "cli", "index"), f"{name} kind")
    require(row["kind"] == "api" or int(row["calls"]) == 1, f"{name} calls")
    bg = []
    previous = None
    for j in range(n):
        order = ("AB", "BA")[j % 2]
        for side in order:
            t = trials[j, side]
            verify(t, "order", order)
            start = datetime.fromisoformat(t["start"])
            require(previous is None or start > previous, f"{name} chronology")
            previous = start
            check_rates(row, t)
            if t["background_cores"]:
                bg.append(float(t["background_cores"]))
    verify(row, "background_median", median(bg) if bg else None)
    verify(row, "background_max", max(bg, default=None))
    pressure = "unclassified"
    if row["os"] == "Darwin":
        if len(bg) != 2 * n:
            pressure = "unknown"
        else:
            busy = sum(x >= cpus * 0.3 for x in bg)
            pressure = (
                "high" if median(bg) >= cpus * 0.2 or 4 * busy >= 2 * n else "normal"
            )
    verify(row, "pressure", pressure)
    keys = "wall cpu rss_mib"
    if row["kind"] != "index":
        keys += " startup loaded loaded_rate loaded_mib_s loaded_complete_rate"
        keys += (
            " api_cpu" if row["kind"] == "api" else " rate mib_s complete_rate batch"
        )
    for field in keys.split():
        a, b = ([float(trials[j, side][field]) for j in range(n)] for side in "AB")
        if field == "rss_mib":
            verify(row, "peak_A", max(a))
            verify(row, "peak_B", max(b))
        if field.endswith("complete_rate") and min(a + b) == 0:
            require(not row.get(field + "_median"), f"{name} unexpected estimate")
            continue
        check_stat(row, field, a, b, confirm)


def curves(results):
    by_setting = defaultdict(dict)
    for row in results.values():
        if row["kind"] == "index":
            continue
        fields = (
            "mode host os arch devices input n bytes profile kind indexed shared calls"
        )
        group = by_setting[tuple(row[k] for k in fields.split())]
        threads = int(row["threads"])
        require(threads > 0 and threads not in group, f"{row['run']} ambiguous series")
        group[threads] = row
    expected = {}
    for group in by_setting.values():
        if 1 not in group:
            continue
        base = group[1]
        for t, row in group.items():
            for field in (
                ("rate", "loaded_rate") if row["kind"] == "cli" else ("loaded_rate",)
            ):
                for side in "AB":
                    key = field + "_" + side
                    speed = float(row[key]) / float(base[key])
                    expected[row["run"], side, field] = (
                        base["run"],
                        t,
                        speed,
                        speed / t,
                    )
    return expected


def audit(root, cpus=10):
    manifest = json.loads((root / "manifest.json").read_text())
    files = manifest["reports"]
    require(
        {"results.csv", "trials.csv"}
        <= files.keys()
        <= {"results.csv", "trials.csv", "scaling.csv", "devices.csv"},
        "unexpected files",
    )
    require(set(files) == {p.name for p in root.glob("*.csv")}, "CSV inventory")
    for name, digest in files.items():
        require(
            hashlib.sha256((root / name).read_bytes()).hexdigest() == digest,
            f"{name} checksum",
        )
    results = {}
    for row in rows(root / "results.csv"):
        run = row["run"]
        require(run and run not in results, f"{run} duplicate run")
        verify(row, "receipt", manifest["checksums"][run])
        results[run] = row
    trials = defaultdict(dict)
    for row in rows(root / "trials.csv"):
        key = int(row["rep"]), row["side"]
        group = trials[row["run"]]
        require(key not in group, f"{row['run']} duplicate trial")
        group[key] = row
    require(
        results and results.keys() == trials.keys() == manifest["checksums"].keys(),
        "run inventory",
    )
    for run, row in results.items():
        check_run(row, trials[run], cpus)
    expected = curves(results)
    count = len(expected)
    require(bool(expected) == ("scaling.csv" in files), "scaling table")
    if expected:
        for row in rows(root / "scaling.csv"):
            k = row["run"], row["side"], row["measure"]
            require(k in expected, f"unexpected curve {k}")
            for field, value in zip(
                ("base", "threads", "speedup", "efficiency"),
                expected.pop(k),
                strict=True,
            ):
                verify(row, field, value)
    require(not expected, "incomplete curves")
    return {
        "configurations": len(results),
        "pairs": sum(map(len, trials.values())) // 2,
        "scaling": count,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="+")
    parser.add_argument(
        "--cpus", type=int, default=10, help="logical CPUs on the measured Mac"
    )
    args = parser.parse_args()
    for directory in args.directory:
        print(directory.name, audit(directory, args.cpus))
