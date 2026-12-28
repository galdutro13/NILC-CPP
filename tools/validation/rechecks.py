"""Describe numerical rechecks in one-thread, one-document batches.

Counts come from temporary probes. CPU durations are nested diagnostic
measurements; do not sum them or feed them into the paired throughput trials.
"""

import argparse
import json
import os
import subprocess
from pathlib import Path

import recheck_build as builder
from impact import write
from panel import CORE, REV, draw, inventory, parts, require, same, sha, table

KINDS = [
    "pairs",
    "mean_replay",
    "std_replay",
    "span",
    "quick",
    "stable",
    "single",
    "replay",
    "rebuild",
    "solve",
    "deferred",
]


def decode(line):
    tag, *nums = line.split()
    require(tag == "counts" and len(nums) == 3 + 2 * len(KINDS), "unexpected probe row")
    n, attempted, accepted, *vals = map(int, nums)
    require(
        n >= 0 and 0 <= accepted <= attempted <= int(n >= 24) and min(vals) >= 0,
        "bad counts",
    )
    result = {"sentences": n, "attempted": attempted, "accepted": accepted}
    for j, k in enumerate(KINDS):
        count, ns = vals[2 * j : 2 * j + 2]
        require(count > 0 or not ns, "time without a call")
        result[k] = count
        result[k + "_ns"] = ns
    require(
        result["pairs"] == 1 and result["span"] == 1 and result["replay"] <= accepted,
        "wrong call count",
    )
    return result


def collect(w, bin_dir, directory, side, models, label, meta):
    exe = bin_dir / side
    build = json.loads((bin_dir / (side + ".json")).read_text())
    require(
        build
        == {
            "revision": REV[side],
            "header": sha(builder.HEADER),
            "script": sha(Path(builder.__file__)),
            "sha": sha(exe),
        },
        "probe binary",
    )
    raw = w / "data" / (label + ".parquet")
    normal = w / "results" / (label + "-" + side + "-core.parquet")
    cfg = json.loads((w / "state" / (normal.name + ".json")).read_text())
    require(
        cfg["rev"] == REV[side]
        and cfg["models"] == inventory(side)
        and cfg["output"] == sha(normal)
        and cfg["input_sha256"] == sha(raw),
        "normal output",
    )
    name = label + "-" + side
    out = directory / (name + ".parquet")
    log = directory / (name + ".log")
    receipt = directory / (name + ".json")
    command = [
        str(exe),
        "extract",
        "--models",
        str(models),
        "--input",
        str(raw),
        "--output",
        str(out),
        "--profile",
        "core",
        "--threads",
        "1",
        "--batch-size",
        "1",
        "--prefetch",
        "0",
    ]
    inputs = {
        "build": build,
        "source": cfg["input_sha256"],
        "models": cfg["models"],
        "normal": cfg["output"],
        "command": command,
    }
    resume = receipt.is_file()
    if not resume:
        require(
            not out.exists() and not log.exists(),
            "use a fresh directory for interrupted attempts",
        )
        env = {
            k: v
            for k, v in os.environ.items()
            if not k.startswith(("NILC_", "OMP_", "KMP_", "GOMP_"))
        }
        env.update(
            OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1"
        )
        with log.open("xb") as stream:
            subprocess.run(
                command, stdout=stream, stderr=subprocess.STDOUT, env=env, check=True
            )
    require(
        sha(exe) == build["sha"]
        and sha(raw) == inputs["source"]
        and sha(normal) == inputs["normal"],
        "input changed",
    )
    rows = [
        decode(line)
        for line in log.read_text().splitlines()
        if line.startswith("counts ")
    ]
    ids = [x["uid"] for x in meta]
    require(len(ids) == len(rows) == cfg["n"], "data count")
    for a, b, row, m in zip(
        table(normal, ids, "core"), table(out, ids, "core"), rows, meta, strict=True
    ):
        require(all(same(a[k], b[k]) for k in CORE), "instrumented results differ")
        require(b["sentences"] == row["sentences"], "wrong probe order")
        row["band"] = m["band"]
    record = {"input": inputs, "output": sha(out), "log": sha(log), "n": len(ids)}
    if resume:
        require(json.loads(receipt.read_text()) == record, "recheck data changed")
    else:
        with receipt.open("x") as f:
            json.dump(record, f, indent=2)
    print(name, len(rows), len(rows) * len(CORE), "identical", flush=True)
    return rows


def aggregate(side, rows):
    for band in [0, 1, 2, 3, "all"]:
        subset = [r for r in rows if band == "all" or r["band"] == band]
        require(subset, "empty band")
        for kind in KINDS:
            kept = [r for r in subset if kind != "quick" or r["attempted"]]
            selected = [r for r in kept if r[kind]]
            count = sum(r[kind] for r in selected)
            total = sum(r[kind + "_ns"] for r in selected)
            yield {
                "side": side,
                "band": band,
                "n": len(subset),
                "sentences": sum(r["sentences"] for r in subset),
                "attempted": sum(r["attempted"] for r in subset),
                "accepted": sum(r["accepted"] for r in subset),
                "kind": kind,
                "documents": len(selected),
                "calls": count,
                "thread_cpu_ms": total / 1.0e6,
                "ms_per_call": total / 1.0e6 / count if count else None,
            }


def run(root, bin_dir, output, side, models):
    def hashes():
        return {k: sha(models / k) for k in inventory(side)}

    meta = draw(root / "data")
    output.mkdir(mode=0o700, exist_ok=True, parents=True)
    results = []
    require(hashes() == inventory(side), "model provenance")
    for label, group in parts(meta):
        results += collect(root, bin_dir, output, side, models, label, group)
    require(hashes() == inventory(side), "model changed")
    write(output / (side + ".csv"), list(aggregate(side, results)))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("root", "bin_dir", "output"):
        p.add_argument(k, type=Path)
    p.add_argument("side", choices=list("AB"))
    p.add_argument("models", type=Path)
    run(**vars(p.parse_args()))
