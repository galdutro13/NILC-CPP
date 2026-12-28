"""Split the cost panel at the population's predeclared p99, preserving order.

Only derive controls for complete documents from an already sealed full panel.
The first untimed run per side must reproduce this independent subset exactly.
"""

import argparse
import json
import os
from pathlib import Path

import pyarrow.parquet as pq
from bench import SIDES, controls, write
from signature import PROFILES, check, parquet, sha, source


def extract(src, rows, parent, seal, data, output):
    _, _, _, status, prior = controls(parent, seal, src)
    check(
        not any(r["failed_rows"] for r in status.values()),
        "cannot project syntax failure logs",
    )
    check(len(rows) > 0 and rows[0] >= 0 and sorted(set(rows)) == rows, "bad selection")
    check(not data.exists() and not data.is_symlink(), "output exists")
    output.mkdir(parents=True, exist_ok=False)
    pq.write_table(pq.read_table(src).take(rows), data)
    ids, info = source(data, output / "input.bin")
    reports = {
        "input": info,
        "revs": prior["revs"],
        "artifacts": {},
        "receipts": {},
        "cross": {},
        "projection": {
            "from": seal,
            "source": prior["input"]["sha256"],
            "threshold": 90896,
        },
    }
    # Parent stages apply to the full panel. Keep their identifiers and
    # digests explicit, separate from the AB mask projected onto the slice.
    reports["stages"] = prior["stages"]
    subset = {}
    for s in SIDES:
        for profile in PROFILES:
            old = parent / f"{s}-{profile}.parquet"
            path = output / old.name
            record = json.loads(old.with_suffix(".json").read_text())
            t = pq.read_table(old).take(rows)
            pq.write_table(t, path)
            subset[s, profile] = parquet(path, profile, ids, profile == "full")
            log = path.with_suffix(".log")
            log.write_text("Projected complete controls from " + seal + "\n")
            dst = path.with_suffix(".json")
            write(
                dst,
                {
                    "parent": sha(old.with_suffix(".json")),
                    "projection": True,
                    "n": len(rows),
                    "src": info["sha256"],
                    "profile": profile,
                    "models": record["models"],
                    "rev": record["rev"],
                    "output": sha(path),
                    "log": sha(log),
                },
            )
            reports["receipts"][dst.name] = sha(dst)
            if profile == "full":
                reports["artifacts"][s] = {
                    "omitted": 0,
                    "failed": 0,
                    "missing": int(subset[s, profile].missing.sum()),
                    "trees": sum(t["lx_trees"].to_pylist()),
                    "max_tokens": max(t["lx_max_tokens"].to_pylist()),
                    "work": {
                        k: sum(t[k].to_pylist())
                        for k in ("words", "sentences", "paragraphs")
                    },
                }
    for profile in PROFILES:
        reports["cross"][profile] = subset["A", profile].cross(subset["B", profile])
    save = output / "seal.json"
    write(save, reports)
    digest = sha(save)
    controls(output, digest, data)
    print(
        data.stem, digest, info["n"], reports["cross"]["full"]["n_changed"], flush=True
    )


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    for k in ("data", "root"):
        cli.add_argument(k, type=Path)
    cli.add_argument("--seal", required=True)
    args = cli.parse_args()
    src = args.data / "bench.parquet"
    raw = pq.read_table(src)["text"].to_pylist()
    check(len(raw) == 320, "wrong panel")
    for tag, large in (("bench-ordinary", False), ("bench-tail", True)):
        rows = [i for i, x in enumerate(raw) if (len(x) > 90896) == large]
        check(len(rows) == (4 if large else 316), "unexpected length split")
        data = args.data / (tag + ".parquet")
        check(not data.exists(), "output exists")
        extract(src, rows, args.root / "bench", args.seal, data, args.root / tag)
