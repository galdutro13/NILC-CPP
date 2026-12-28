"""Direct, separate NILC-Metrix checks for the rows implicated in LSA span drift.

The two positions are zero-based rows of the private bench-long panel. Do
not insert them into the main sample or the main direct-call ledger.
"""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import bench
import pyarrow.parquet as pq
from signature import check, sha

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from reference import events
from run_python import SLOW, run, verify

POSITIONS = (9, 17)


def main(a):
    a.run.mkdir(mode=0o700, parents=True, exist_ok=True)
    a.lazy = True
    ids, info, base, _, _ = bench.controls(a.controls, a.seal, a.input)
    check(info["n"] == 40 and a.input.stem == "bench-long", "expected bench-long")
    text = pq.read_table(a.input, columns=["text"])["text"]
    identity = verify(a.reference)
    metrics = SLOW["span"]
    summary = {"reference": identity, "docs": [], "input": info["sha256"]}
    failures = 0
    for i in POSITIONS:
        uid = ids[i]
        t = text[i].as_py()
        digest = hashlib.sha256(t.encode()).hexdigest()
        run(a, identity, uid, t, digest, metrics, i)
        path = a.run / f"doc-{i:04d}"
        receipt = json.loads(path.with_suffix(".json").read_text())
        check(
            receipt["status"] == 0 and receipt["n"] == len(metrics),
            "incomplete reference run",
        )
        row = events(path.with_suffix(".log"), metrics, {uid})[uid]
        check(row["done"] and set(row["values"]) == metrics, "missing values")
        out = {}
        for metric in sorted(metrics):
            observed = row["values"][metric]
            check(
                type(observed) in (float, int) and observed == round(observed, 5),
                "invalid result",
            )
            result = {"R": observed}
            for side in ("A", "B"):
                data = base[side]["core"]
                j = data.names.index(metric)
                check(not data.missing[i, j], "missing C++ output")
                result[side] = float(data.values[i, j])
            failures += result["B"] != observed
            out[metric] = result
        summary["docs"].append({"row": i, "scores": out})
    check(
        verify(a.reference) == identity and sha(a.input) == info["sha256"],
        "input changed",
    )
    target = a.run / "span.json"
    if target.exists():
        check(json.loads(target.read_text()) == summary, "changed receipt")
    else:
        bench.write(target, summary)
    print("compared", len(metrics) * len(POSITIONS), "B differences", failures)
    check(not failures, "B differs from direct reference")


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("input", "controls", "reference", "run"):
        p.add_argument(k, type=Path)
    p.add_argument("seal")
    p.add_argument("network")
    p.add_argument("--timeout", type=int, default=1600)
    p.add_argument("--memory", default="1400m")
    main(p.parse_args())
