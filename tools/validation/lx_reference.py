"""Query the six LX metrics directly on natural examples in the private census.

These are supplemental, targeted calls. They never enter the main estimator.
The input and all per-document results remain local.
"""

import argparse
import hashlib
import json
import os
import time
from collections import Counter
from pathlib import Path

from lx_census import groups, save, selected, summarize
from panel import (
    LX,
    check_inputs,
    inventory,
    published,
    require,
    same,
    sha,
    syntax,
    table,
)
from reference import events
from run_python import run, verify


def authenticated(work):
    rows, record = selected(work)
    report = json.loads((work / "comparison.json").read_text())
    require(record == report["frame"], "wrong frame")
    states = {"before": {}, "after": {}}
    values = []
    hashes = []
    for label, batch in groups(rows):
        folder = work / label
        src = folder / "text.parquet"
        ids = check_inputs(src, batch)
        parts = []
        for side, diagnostics in states.items():
            for profile in ("core", "full"):
                dest = folder / f"{side}-{profile}.parquet"
                proof = dest.with_suffix(".json")
                log = dest.with_suffix(".log")
                receipt = json.loads(proof.read_text())
                hashes.append(sha(proof))
                require(
                    receipt["output"] == sha(dest)
                    and receipt["log"] == sha(log)
                    and receipt["src"] == sha(src)
                    and receipt["exe"] == report["binaries"][side]
                    and receipt["models"] == inventory("B")
                    and receipt["profile"] == profile
                    and receipt["n"] == len(ids),
                    "inputs or native outputs changed",
                )
                if profile == "full":
                    part = table(dest, ids, profile)
                    diagnostics.update(syntax(part, log))
                    parts.append(part)
        values.extend(zip(*parts, strict=True))
    require(
        hashlib.sha256("".join(hashes).encode()).hexdigest()
        == report["receipts_digest"],
        "native receipts",
    )
    repeated = summarize(rows, values, states)
    require(all(report[k] == v for k, v in repeated.items()), "different comparison")
    return rows, values


def order(rows, values):
    # Prioritize changed rows. Within each group alternate between short and long
    # texts so that interrupted validation can expose distinct mechanisms.
    batches = {True: [], False: []}
    for i, (a, b) in enumerate(values):
        batches[any(not same(a[k], b[k]) for k in LX)].append(i)
    for changed, group in batches.items():
        ids = sorted(group, key=lambda i: (rows[i]["length"], rows[i]["text_sha"]))
        for j in range(len(ids)):
            yield ids[(-1 - j // 2) if j % 2 else j // 2], changed


def classify(old, new, result):
    counts = Counter()
    for k in LX:
        value = result.get(k)
        if k not in result:
            counts["unavailable"] += 1
            continue
        if not published(value):
            require(value == "RuntimeError", "unknown failure")
            counts["reference_error"] += 1
            counts["both_failed"] += int(new[k] is None)
            continue
        counts["published"] += 1
        a, b = same(old[k], value), same(new[k], value)
        counts["equal_before"] += int(a)
        counts["equal_after"] += int(b)
        counts["gained"] += int(b and not a)
        counts["lost"] += int(a and not b)
        counts["neither"] += int(not a and not b)
    return counts


def main(a):
    rows, values = authenticated(a.work)
    identity = verify(a.reference)
    a.lazy = True
    a.run.mkdir(exist_ok=True, mode=0o700)
    start = time.monotonic()
    sequence = list(order(rows, values))
    require(sorted(i for i, _ in sequence) == list(range(len(rows))), "bad ordering")
    groups_seen = {"changed": Counter(), "unchanged": Counter()}
    receipts = []
    for number, (i, changed) in enumerate(sequence):
        file = a.run / f"doc-{i:04d}.json"
        row = rows[i]
        if not file.exists() and (
            a.check or number >= a.stop or time.monotonic() - start >= a.budget
        ):
            continue
        run(a, identity, row["uid"], row["text"], row["text_sha"], LX, i)
        receipts.append(sha(file))
        log = file.with_suffix(".log")
        event = events(log, LX, {row["uid"]}).get(row["uid"])
        result = event["values"] if event else {}
        status = json.loads(file.read_text())
        require(len(result) == status["n"], "inconsistent record")
        require(
            status["status"] != 0 or (event["done"] and result.keys() == LX),
            "truncated",
        )
        c = groups_seen["changed" if changed else "unchanged"]
        c["calls"] += 1
        c["complete"] += int(status["status"] == 0)
        c.update(classify(*values[i], result))
    require(identity == verify(a.reference), "reference changed")
    for c in groups_seen.values():
        require(
            c["calls"] * len(LX)
            == c["published"] + c["reference_error"] + c["unavailable"]
            and c["equal_after"] - c["equal_before"] == c["gained"] - c["lost"]
            and c["equal_after"] + c["lost"] + c["neither"] == c["published"],
            "counts do not add up",
        )
    print(groups_seen)
    if a.output:
        require(a.check and len(receipts) > 0, "check prior calls before saving")
        save(
            a.output,
            {
                "identity": identity,
                "population": len(rows),
                "comparison": sha(a.work / "comparison.json"),
                "receipts_digest": hashlib.sha256(
                    "".join(receipts).encode()
                ).hexdigest(),
                "calls": len(receipts),
                "groups": groups_seen,
            },
        )


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    cli.add_argument("reference", type=Path)
    cli.add_argument("network")
    cli.add_argument("run", type=Path)
    cli.add_argument("--timeout", type=int, default=600)
    cli.add_argument("--memory", default="1450m")
    cli.add_argument("--budget", type=int, default=3600)
    cli.add_argument("--stop", type=int, default=10000)
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--output", type=Path)
    main(cli.parse_args())
