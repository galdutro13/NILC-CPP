"""Direct LX reference checks for documents excluded from census contrasts.

Only aggregate counts may leave the private study. Keep the affected contrast
unavailable even if a different engine could produce a score for that case.
"""

import argparse
import hashlib
import json
import os
from collections import Counter, defaultdict
from copy import copy
from pathlib import Path

import pyarrow.parquet as pq
from census_recovery import endpoint
from extend_census import batches, population
from lx_census import save
from lx_reference import classify, observe
from panel import LX, require, sha, syntax, table
from run_python import verify


def subset(a, report):
    require(sha(a.work / "inputs.json") == report["inputs"], "changed extra inputs")
    frame = population(a.frame)
    digest = hashlib.sha256()
    count = Counter()
    selection = []
    for label in ("third", "extra"):
        for src, ids in batches(a.work, frame, label):
            results = []
            profile = "full" if label == "extra" else "core"
            for side in "AB":
                receipt = endpoint(src.with_suffix(""), side, profile).with_suffix(
                    ".json"
                )
                digest.update(bytes.fromhex(sha(receipt)))
                if label != "extra":
                    continue
                record = json.loads(receipt.read_text())
                path = receipt.with_suffix(".parquet")
                require(
                    sha(path) == record["output"]
                    and sha(receipt.with_suffix(".log")) == record["log"]
                    and sha(src) == record["source"],
                    "unverified score",
                )
                results.append(table(path, ids, "full"))
            if label != "extra":
                continue
            before, after = results
            failures = syntax(after, src.with_suffix("") / "B-full.log")
            bodies = pq.read_table(src, columns=["text"])["text"]
            for j, (key, x, y) in enumerate(zip(ids, before, after, strict=True)):
                count["n"] += 1
                active = bool(x["lx_omitted"])
                aborted = x["lx_omitted"] is None
                missing = bool(key in failures)
                count["partial_a"] += int(active)
                count["failed_a"] += int(aborted)
                count["invalid_b"] += int(missing)
                if not (active or missing or aborted):
                    continue
                require(
                    all((x[m] is None) == aborted for m in LX | {"dep_distance"}),
                    "wrong replay status",
                )
                require(
                    not missing or set(failures[key]) == LX,
                    "additional dependency failure",
                )
                require(
                    all((y[m] is None) == missing for m in LX), "wrong output state"
                )
                group = (
                    "aborted"
                    if aborted
                    else "both"
                    if active and missing
                    else "old_only"
                    if active
                    else "new_only"
                )
                raw = bodies[j].as_py()
                selection.append(
                    (
                        group,
                        {
                            "uid": key,
                            "text": raw,
                            "text_sha": hashlib.sha256(raw.encode()).hexdigest(),
                        },
                        x,
                        y,
                    )
                )
    require(digest.hexdigest() == report["receipts"], "different census")
    require(
        all(report["extra"][m] == v for m, v in count.items()), "different coverage"
    )
    return sorted(selection, key=lambda item: item[0], reverse=True)


def reusable(folder, identity, network):
    seen = {}
    if folder:
        for f in sorted(folder.glob("doc-*.json")):
            cfg = json.loads(f.read_text())
            if (
                cfg["status"] == 0
                and not cfg["eager"]
                and set(cfg["names"]) == LX
                and cfg["network"] == network
            ):
                require(
                    all(cfg[k] == v for k, v in identity.items()), "different reference"
                )
                require(cfg["id"] not in seen, "repeated receipt")
                seen[cfg["id"]] = (int(f.stem[4:]), cfg)
    return seen


def check(a):
    report = json.loads(a.support.read_text())
    rows = subset(a, report)
    print("selection", Counter(k for k, *_ in rows), flush=True)
    if a.inspect:
        return
    a.lazy = True
    a.run.mkdir(exist_ok=True, mode=0o700)
    identity = verify(a.reference)
    existing = reusable(a.reuse, identity, a.network)
    receipts = []
    data = defaultdict(Counter)
    for i, (group, row, x, y) in enumerate(rows):
        choice = copy(a)
        if row["uid"] in existing:
            index, cfg = existing[row["uid"]]
            require(row["text_sha"] == cfg["sha"], "changed text")
            choice.run = a.reuse
            choice.memory = cfg["memory"]
            choice.timeout = cfg["timeout"]
            choice.check = True
            data[group]["reused"] += 1
        else:
            index = i
        status, result = observe(choice, identity, row, index, receipts)
        tally = classify(x, y, result)
        data[group].update(tally)
        data[group]["n"] += 1
        if status:
            data[group]["interrupted"] += 1
        print(group, status, dict(tally), flush=True)
    require(identity == verify(a.reference), "reference changed")
    result = {
        "support": sha(a.support),
        "reference": identity,
        "observations": len(rows),
        "metrics": sorted(LX),
        "receipts": hashlib.sha256("".join(receipts).encode()).hexdigest(),
        "counts": data,
    }
    if a.check:
        for group, tally in data.items():
            require(
                tally["n"] * len(LX)
                == tally["published"] + tally["unavailable"] + tally["reference_error"],
                group,
            )
        if a.summary.exists():
            require(json.loads(a.summary.read_text()) == result, "different summary")
        else:
            save(a.summary, result)


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("frame", "work", "support", "reference", "run", "summary"):
        p.add_argument(key, type=Path)
    p.add_argument("network")
    p.add_argument("--reuse", type=Path)
    p.add_argument("--timeout", type=int, default=300)
    p.add_argument("--memory", default="2200m")
    p.add_argument("--check", action="store_true")
    p.add_argument("--inspect", action="store_true")
    check(p.parse_args())
