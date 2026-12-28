"""Targeted direct Python comparison on rows unchanged in core between A and B.

Conditioning on unchanged outputs makes this unsuitable for estimation.
Read previously verified private batches. Never export document-level data.
"""

import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq
from lx_census import save
from panel import CORE, FULL, inventory, published, require, sha
from perf.signature import parquet
from reference import events
from run_python import verify
from short_texts import FINAL, REV, profiles, published_report, verified
from spacing_cases import reference


def unchanged(a):
    report = json.loads(a.report.read_text())
    published_report(report)
    require(sha(a.work / "inputs.json") == report["inputs"], "wrong input manifest")
    inputs = verified(a.work, a.population)
    digest = hashlib.sha256()
    found = Counter()
    selected = {}
    for k, src, ids in inputs:
        pair = []
        profile = "full" if a.syntax_only and k == 0 else "core"
        for side, rev in (("A", REV["A"]), ("B", FINAL)):
            for label in profiles(k):
                file = a.work / src.stem / f"{side}-{label}.parquet"
                receipt = file.with_suffix(".json")
                digest.update(bytes.fromhex(sha(receipt)))
                if label != profile:
                    continue
                meta = json.loads(receipt.read_text())
                require(
                    meta["revision"] == rev
                    and meta["binary"] == report["binaries"][rev]
                    and meta["models"] == inventory(side)
                    and meta["source"] == sha(src)
                    and meta["output"] == sha(file)
                    and meta["log"] == sha(file.with_suffix(".log")),
                    "unverified batch",
                )
                pair.append(parquet(file, profile, ids, profile == "full"))
        x, y = pair
        keep = ~x.subset(CORE).delta(y.subset(CORE)).any(1)
        found[k] += int(keep.sum())
        if a.syntax_only:
            if k != 0:
                continue
            keep &= x.delta(y).any(1)
        if not keep.any():
            continue
        texts = pq.read_table(src, columns=["text"])["text"]
        for i in keep.nonzero()[0]:
            scores = [
                {
                    name: None if out.missing[i, j] else float(out.values[i, j])
                    for j, name in enumerate(out.names)
                }
                for out in pair
            ]
            selected[ids[i]] = (texts[int(i)].as_py(), scores)
    for k, row in enumerate(report["bands"]):
        require(found[k] == row["n"] - row["core"]["n_changed"], "unstable selection")
    expected = sum(found.values())
    if a.syntax_only:
        band = report["bands"][0]
        require(band["invalid_b"] == band["partial_a"] == 0, "check syntax states")
        expected = band["full"]["n_changed"] - band["core"]["n_changed"]
    require(
        digest.hexdigest() == report["receipts"] and len(selected) == expected,
        "different census",
    )
    return selected


def compare(scores, actual):
    require(scores.keys() == actual.keys(), "missing or extra metric")
    result, diff = Counter(), Counter()
    for name, value in actual.items():
        old = scores[name]
        if not (published(old) and published(value)):
            result["unpaired"] += 1
        elif old == value:
            result["equal"] += 1
        else:
            result["different"] += 1
            diff[name] += 1
    return result, diff


def main(a):
    metrics = FULL if a.syntax_only else CORE
    reference_id = verify(a.reference)
    report = sha(a.report)
    selected = unchanged(a)
    docs = {uid: raw for uid, (raw, _) in selected.items()}
    require(docs, "no eligible row")
    print(len(docs), "control documents", flush=True)
    if not a.check:
        a.run.mkdir(mode=0o700)
    receipt = a.run / "receipt.json"
    log = a.run / "python.log"
    config = {
        "identity": reference_id,
        "report": report,
        "metrics": metrics,
        "n": len(docs),
        "memory": a.memory,
    }
    if not a.check:
        rows, identity = reference(a.reference, a.network, docs, log, metrics, a.memory)
        require(identity == reference_id, "different reference")
        save(receipt, {**config, "output": sha(log)})
    require(
        json.loads(receipt.read_text()) == {**config, "output": sha(log)}, "changed run"
    )
    rows = events(log, set(metrics), set(docs))
    require(list(rows) == list(docs), "reference order")
    summaries = {}
    for index, side in enumerate(("A", "B")):
        totals, diff = Counter(), Counter()
        for uid, row in rows.items():
            require(row["done"] and row["wait"] is None, "incomplete call")
            counts, errors = compare(selected[uid][1][index], row["values"])
            totals.update(counts)
            diff.update(errors)
        require(sum(totals.values()) == len(docs) * len(metrics), "wrong total")
        summaries[side] = {"counts": totals, "differences": diff}
        print(side, len(docs), totals, diff)
    if not a.syntax_only:
        require(summaries["A"] == summaries["B"], "different core results")
    require(
        verify(a.reference) == reference_id and sha(a.report) == report,
        "changed inputs",
    )
    summary = {
        "reference": reference_id,
        "report": report,
        "receipt": sha(receipt),
        "n": len(docs),
        "scope": "syntax_only" if a.syntax_only else "all_core_stable",
        "scores": summaries,
    }
    if a.output:
        require(a.check, "verify before saving")
        save(a.output, summary)


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("work", "population", "report", "reference", "run"):
        p.add_argument(name, type=Path)
    p.add_argument("network")
    p.add_argument("--memory", default="2300m")
    p.add_argument(
        "--syntax-only",
        action="store_true",
        help="among documents unchanged in core, compare full where it changed",
    )
    p.add_argument("--check", action="store_true")
    p.add_argument("--output", type=Path)
    main(p.parse_args())
