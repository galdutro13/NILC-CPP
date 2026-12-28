"""Extract the CLI's worker timers from verified receipts of complete pairs."""

import argparse
import json
import math
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "perf"))
from impact import write
from report import log, read
from signature import check, sha

TIMERS = ("text", "kenlm", "nlpnet", "lx", "malt", "metrics")
COUNTERS = ("hits", "skipped", "trees")


def worker(raw):
    lines = [line for line in raw.splitlines() if line.startswith("worker_seconds ")]
    check(len(lines) == 1, "expected one worker summary")
    fields = [s.split("=", 1) for s in lines[0].split()[1:]]
    check(
        [s[0] for s in fields] == [*TIMERS, "run_check_wall", *COUNTERS],
        "unexpected worker counters",
    )
    row = {k: int(v) if k in COUNTERS else float(v) for k, v in fields}
    check(
        all(math.isfinite(x) and x >= 0 for x in row.values()), "invalid worker counter"
    )
    check(row["hits"] <= row["trees"], "more cached parses than trees")
    return row


def data(root, digests):
    raw = []
    estimates = []
    for name, digest in digests.items():
        check(Path(name).name == name and name not in (".", ".."), "bad run")
        path = root / name
        config, pairs, _ = read(path, digest)
        if config["options"]["kind"] != "cli":
            continue
        receipts = log(path / "complete.json", digest)["accepted"][1:]
        values = []
        for receipt, pair in zip(receipts, pairs, strict=True):
            sample = {}
            for side, t in pair.items():
                output = path / receipt["location"] / side / "stderr"
                check(t["stderr"] == sha(output), "changed timing report")
                r = worker(output.read_text())
                expected = (
                    config["artifacts"][side]
                    if config["options"]["profile"] == "full"
                    else {"trees": 0, "omitted": 0}
                )
                check(
                    r["skipped"] == expected["omitted"]
                    and r["trees"] == expected["trees"],
                    "inconsistent parser workload",
                )
                raw.append(
                    {
                        "run": name,
                        "rep": receipt["rep"],
                        "order": receipt["order"],
                        "side": side,
                        **r,
                    }
                )
                sample[side] = r
            values.append(sample)
        for k in (*TIMERS, *COUNTERS, "run_check_wall"):
            a, b = ([x[s][k] for x in values] for s in "AB")
            # Timers add wall-clock durations across workers. Never add these
            # medians to estimate end-to-end wall time or process CPU time.
            estimates.append(
                {
                    "run": name,
                    "field": k,
                    "pairs": len(values),
                    "median_A": statistics.median(a),
                    "median_B": statistics.median(b),
                    "median_difference": statistics.median(
                        y - x for x, y in zip(a, b, strict=True)
                    ),
                }
            )
    return raw, estimates


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for k in ("runs", "seals", "out"):
        cli.add_argument(k, type=Path)
    args = cli.parse_args()
    samples, medians = data(args.runs, json.loads(args.seals.read_text()))
    check(samples, "no CLI pairs")
    args.out.mkdir(exist_ok=False)
    write(args.out / "workers.csv", samples)
    write(args.out / "components.csv", medians)
