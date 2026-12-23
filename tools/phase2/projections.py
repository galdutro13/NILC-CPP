"""Translate measured throughput to scenario times. No DGX observation is used."""

import argparse
import csv
import pathlib

ROOT = pathlib.Path("reports/phase2")


def project(bench, workload, model_set="vacuum"):
    """Use the same input for every observation and fix the DGX source lexicon."""
    million = [
        r
        for r in bench
        if r["fold"] == "p2million" and r["model_set"] in ("historical", "vacuum")
    ]
    observations = [
        r
        for r in million
        if r["tag"] in ("initial", "final-vacbase")
        or (
            r["tag"].startswith("final-")
            and int(r["cells_checked"]) == 145_000_000 * int(r["runs"])
        )
    ]
    if not observations or any(
        int(r["rows"]) != 1_000_000 or r["input_sha256"] != workload["input_sha256"]
        for r in observations
    ):
        raise ValueError("not the same million-document workload")
    candidates = [
        r
        for r in observations
        if r["threads"] == "64"
        and int(r["runs"]) >= 3
        and r["cpus"] == "0-63"
        and r["model_set"] == model_set
        and int(r["cells_checked"]) == 145_000_000 * int(r["runs"])
    ]
    if not candidates:
        raise ValueError("need a repeated full-machine measurement")
    best = max(candidates, key=lambda r: float(r["docs_s"]))
    rows = []

    def add(scenario, kind, rate, tag="", factor="", lexicon=""):
        rows.append(
            {
                "scenario": scenario,
                "rate_kind": kind,
                "source_tag": tag,
                "model_set": lexicon,
                "relative_throughput_per_core": factor,
                "docs_s": round(rate, 3),
                "target_pct": round(100 * rate / 50_000, 3),
                "projected_hours_1B": round(1e9 / rate / 3600, 5),
                "input_parquet_MB_s": round(
                    int(workload["input_parquet_bytes"]) * rate / 1e12, 4
                ),
                "output_parquet_MB_s": round(
                    int(workload["output_parquet_bytes"]) * rate / 1e12, 4
                ),
                "text_MB_s": round(int(workload["utf8_bytes_total"]) * rate / 1e12, 4),
            }
        )

    add("nominal", "given", 500)
    for r in observations:
        add("local", "measured", float(r["docs_s"]), r["tag"], lexicon=r["model_set"])
    for factor in (0.5, 0.75, 1.0):
        add(
            "DGX_H100",
            "scenario",
            float(best["docs_s"]) * (112 / 32) * factor,
            best["tag"],
            factor,
            model_set,
        )
    add("target", "given", 50_000)
    return rows


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--benchmarks", type=pathlib.Path, default=ROOT / "benchmarks.csv")
    cli.add_argument("--workloads", type=pathlib.Path, default=ROOT / "workloads.csv")
    cli.add_argument("--output", type=pathlib.Path, default=ROOT / "projections.csv")
    cli.add_argument(
        "--model-set",
        choices=("historical", "vacuum"),
        default="vacuum",
        help="source lexicon for DGX scenarios",
    )
    args = cli.parse_args()
    with args.workloads.open() as f:
        (workload,) = [r for r in csv.DictReader(f) if r["fold"] == "p2million"]
    if int(workload["documents"]) != 1_000_000:
        raise ValueError("incorrect size")
    with args.benchmarks.open() as f:
        rows = project(list(csv.DictReader(f)), workload, args.model_set)
    with args.output.open("w") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
