"""Direct check of all ten LSA metrics on the entire 40-text timing panel.

Keep the original targeted test separate. Reuse the same direct-call
protocol, but never merge these rows with the main sample. No timings
are taken here. The two native control trees are authenticated by digest.
"""

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import pyarrow.parquet as pq
from panel import CORE, REV, require, sha
from reference import events
from run_python import run, verify

sys.path.insert(0, str(Path(__file__).resolve().parent / "perf"))
from bench import controls

METRICS = sorted(k for k in CORE if k.startswith("lsa_"))


def counts(a, b, r):
    require(len(r) == len(a) == len(b) > 0, "unequal lengths")
    for scores in (a, b, r):
        require(
            all(
                type(x) in (int, float) and math.isfinite(x) and x == round(x, 5)
                for x in scores
            ),
            "non-numeric or unrounded score",
        )
    triples = list(zip(a, b, r, strict=True))
    return {
        "n": len(r),
        "equal_a": sum(x == z for x, _, z in triples),
        "equal_b": sum(y == z for _, y, z in triples),
        "gain": sum(x != z == y for x, y, z in triples),
        "loss": sum(x == z != y for x, y, z in triples),
        "both_different": sum(x != z != y for x, y, z in triples),
        "max_abs_a": round(max(abs(x - z) for x, _, z in triples), 5),
        "max_abs_b": round(max(abs(y - z) for _, y, z in triples), 5),
    }


def panel(a):
    ids, info, data, _, _ = controls(a.controls, a.seal, a.input)
    require(
        a.input.stem == "bench-long" and info["n"] == 40 and len(METRICS) == 10,
        "unexpected panel",
    )
    main = pq.read_table(a.main, columns=["document_id", "text"]).to_pydict()
    texts = pq.read_table(a.input, columns=["text"])["text"].to_pylist()
    require(
        len(main["document_id"]) == 1200
        and len(set(texts)) == 40
        and set(ids).isdisjoint(main["document_id"])
        and set(texts).isdisjoint(main["text"]),
        "overlap with main panel or repeated text",
    )
    return ids, texts, data, info


def observed(a, ids, texts, identity):
    values = {name: [] for name in METRICS}
    receipts = []
    a.lazy = True
    for i in range(a.first, a.stop):
        uid, raw = ids[i], texts[i]
        file = a.run / f"doc-{i:04d}.json"
        if a.check:
            require(file.exists(), "missing reference record")
        run(a, identity, uid, raw, hashlib.sha256(raw.encode()).hexdigest(), METRICS, i)
        receipt = json.loads(file.read_text())
        require(receipt["status"] == 0 and receipt["n"] == 10, "incomplete call")
        receipts.append(sha(file))
        row = events(file.with_suffix(".log"), set(METRICS), {uid})[uid]
        require(row["done"] and set(row["values"]) == set(METRICS), "missing scores")
        for k in METRICS:
            values[k].append(row["values"][k])
    return values, receipts


def compare(data, values):
    stats = {}
    for k in METRICS:
        sides = []
        for side in ("A", "B"):
            arr = data[side]["core"]
            col = arr.names.index(k)
            require(not arr.missing[:, col].any(), "missing score in C++")
            sides.append(arr.values[:, col].tolist())
        stats[k] = counts(*sides, values[k])
    return stats


def main(a):
    require(0 <= a.first < a.stop <= 40, "invalid range")
    require(a.output is None or a.check, "publish only after checking")
    if a.check:
        require((a.first, a.stop) == (0, 40), "partial verification")
    else:
        a.run.mkdir(parents=True, exist_ok=True)
    initial = verify(a.reference)
    main_sha = sha(a.main)
    ids, texts, data, info = panel(a)
    values, receipts = observed(a, ids, texts, initial)
    require(
        verify(a.reference) == initial
        and sha(a.input) == info["sha256"]
        and sha(a.main) == main_sha
        and sha(a.controls / "seal.json") == a.seal,
        "inputs changed",
    )
    if not a.check:
        print("collected", len(receipts), "rows")
        return
    results = compare(data, values)
    summary = {
        "panel": info["sha256"],
        "main": main_sha,
        "controls": a.seal,
        "revisions": REV,
        "reference": initial,
        "receipts": receipts,
        "metrics": results,
    }
    if a.output:
        with a.output.open("x") as out:
            json.dump(summary, out, sort_keys=True, indent=2, allow_nan=False)
            out.write("\n")
    for field in ("n", "equal_a", "equal_b", "gain", "loss", "both_different"):
        print(field, sum(s[field] for s in results.values()))
    require(all(s["equal_b"] == 40 for s in results.values()), "B differs from R")


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("input", "main", "controls", "reference", "run"):
        cli.add_argument(key, type=Path)
    cli.add_argument("seal")
    cli.add_argument("network")
    cli.add_argument("--timeout", type=int, default=1800)
    cli.add_argument("--memory", default="1620m")
    cli.add_argument("--first", type=int, default=0)
    cli.add_argument("--stop", type=int, default=40)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--output", type=Path)
    main(cli.parse_args())
