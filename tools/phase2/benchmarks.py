"""Rebuild the published speed table using aggregate records alone.

The default selection contains the 'final-' runs for the release binary
and the matching initial CPU measurements, including the initial 5k
context. The superseded final-core4 trials remain in experiments.csv.
Do not combine unlike
inputs, affinities, flags, binaries, reference controls or indices.
"""

import argparse
import csv
import json
import math
import pathlib
import statistics
from collections import defaultdict

ROOT = pathlib.Path("reports/phase2")
KEYS = (
    "tag",
    "fold",
    "threads",
    "cpus",
    "batch",
    "prefetch",
    "devices",
    "rows",
    "binary_sha256",
    "input_sha256",
    "extra",
    "reference",
    "index",
    "model_set",
)


def median(records, key, digits=3):
    values = [float(r[key]) for r in records if r.get(key)]
    if not values:
        return ""
    if len(values) != len(records) or not all(map(math.isfinite, values)):
        raise ValueError(f"missing or invalid {key}")
    return round(statistics.median(values), digits)


def aggregate(records, workloads):
    row = {key: records[0][key] for key in KEYS}
    count = int(row["rows"])
    checked = 0
    for r in records:
        if int(r["sampled"]) or int(r["different"]):
            raise ValueError(f"sampled or divergent trial {r['label']}")
        if int(r["compared"]) != (0 if r["reference"] == "freeze" else 145 * count):
            raise ValueError(f"incomplete comparison {r['label']}")
        checked += int(r["compared"])
        if count <= 0 or not math.isclose(
            float(r["rate"]), count / float(r["wall_s"]), rel_tol=1e-6, abs_tol=0.001
        ):
            raise ValueError(f"invalid rate {r['label']}")
        if r["devices"] and not int(r["gpu_samples"]):
            raise ValueError(f"GPU use not sampled {r['label']}")
    rates = [float(r["rate"]) for r in records]
    speed = median(records, "rate")
    row.update(
        runs=len(records),
        cells_checked=checked,
        wall_s=median(records, "wall_s", 6),
        docs_s=speed,
        min_docs_s=min(rates),
        max_docs_s=max(rates),
        loaded_docs_s=median(records, "loaded_rate"),
        cpu_s=median(records, "cpu_s"),
        cpu_ms_doc=round(median(records, "cpu_s") * 1000 / count, 5),
        peak_rss_GiB=round(max(float(r["rss_KiB"]) for r in records) / 2**20, 4),
        gpu_peak_MiB_per_card=max(
            (float(r["gpu_peak_mib"]) for r in records if r["gpu_peak_mib"]), default=""
        ),
        gpu_mean_util_pct=median(records, "gpu_util"),
        gpu_mean_total_W=median(records, "gpu_w"),
        gpu_peak_total_W=max(
            (float(r["gpu_peak_w"]) for r in records if r["gpu_peak_w"]), default=""
        ),
        words_s="",
        sentences_s="",
        utf8_MB_s="",
    )
    for field in (
        "startup",
        "batch_work",
        "run_check_wall",
        "other",
        "text",
        "kenlm",
        "nlpnet",
        "metrics",
    ):
        row[field] = median(records, field, 6)
    if w := workloads.get(row["fold"]):
        if int(w["documents"]) != count or w["input_sha256"] != row["input_sha256"]:
            raise ValueError(f"workload mismatch for {row['fold']}")
        row["words_s"] = round(speed * int(w["words_total"]) / count)
        row["sentences_s"] = round(speed * int(w["sentences_total"]) / count)
        row["utf8_MB_s"] = round(speed * int(w["utf8_bytes_total"]) / count / 1e6, 3)
    return row


def build(args):
    workload = {}
    if args.workloads.is_file():
        with args.workloads.open() as f:
            workload = {r["fold"]: r for r in csv.DictReader(f)}
    groups = defaultdict(list)
    seen = set()
    with args.experiments.open() as f:
        for r in csv.DictReader(f):
            r.setdefault("model_set", "unspecified")
            if args.prefix:
                if not r["tag"].startswith(args.prefix + "-"):
                    continue
            elif r["tag"] == "final-core4":
                # Before the U+001C..U+001F and NUL corrections. The same
                # workloads were run again as final-updated4 after signoff.
                continue
            elif not r["tag"].startswith("final-") and not (
                r["tag"] == "initial"
                and (r["fold"], r["threads"])
                in {("scaleCore", "28"), ("p2scale", "20"), ("p2million", "20")}
            ):
                continue
            if r["label"] in seen:
                raise ValueError("duplicate trial")
            seen.add(r["label"])
            flags = json.loads(r["extra"])
            if any(k.startswith("NILC_VERIFY") for k in flags):
                raise ValueError("diagnostic verification enabled")
            groups[tuple(r[k] for k in KEYS)].append(r)
    if not groups:
        raise ValueError("empty benchmark selection")
    table = [aggregate(rs, workload) for rs in groups.values()]
    table.sort(key=lambda r: (r["fold"], int(r["threads"]), r["devices"], r["tag"]))
    with args.output.open("w") as f:
        writer = csv.DictWriter(f, list(table[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)
    print(f"{len(seen)} trials, {len(table)} configurations, {args.output}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--experiments", type=pathlib.Path, default=ROOT / "experiments.csv")
    p.add_argument("--workloads", type=pathlib.Path, default=ROOT / "workloads.csv")
    p.add_argument("--output", type=pathlib.Path)
    p.add_argument("--prefix", help="select a new label instead of the release set")
    args = p.parse_args()
    if args.prefix and not args.output:
        p.error("set --output for a custom selection")
    args.output = args.output or ROOT / "benchmarks.csv"
    build(args)
