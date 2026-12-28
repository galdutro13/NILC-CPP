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
from copy import copy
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


def diagnostic(rows, values):
    """Targeted census follow-up based only on C++ outputs and metadata.

    First changes of state in short texts, then both numeric extremes of
    every changed metric, the rarer character and short changed and control texts.
    Long failures are last since each exception can force six JVM launches.
    """
    sequence = dict(order(rows, values))
    priority = set()

    def length(i):
        return (rows[i]["length"], rows[i]["text_sha"])

    statuses = {
        i
        for i, (a, b) in enumerate(values)
        if any((a[k] is None) != (b[k] is None) for k in LX)
    }
    priority.update(i for i in statuses if rows[i]["length"] <= 20000)
    yield from ((i, sequence[i]) for i in sorted(priority, key=length))
    focus = {i for i, r in enumerate(rows) if "\u2060" in r["text"]}
    for key in LX:
        diffs = {
            i: round(b[key] - a[key], 5)
            for i, (a, b) in enumerate(values)
            if published(a[key]) and published(b[key]) and a[key] != b[key]
        }
        for sign in (-1, 1):
            candidates = [i for i, v in diffs.items() if sign * v > 0]
            if candidates:
                focus.add(min(candidates, key=lambda i: (-sign * diffs[i], length(i))))
    for changed in (True, False):
        candidates = [
            i
            for i, flag in sequence.items()
            if flag == changed
            and i not in statuses
            and "\u200b" in rows[i]["text"]
            and all(published(values[i][1][k]) for k in LX)
        ]
        focus.update(sorted(candidates, key=length)[:3])
    yield from ((i, sequence[i]) for i in sorted(focus - statuses, key=length))
    yield from ((i, sequence[i]) for i in sorted(statuses - priority, key=length))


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


def observe(a, identity, row, i, receipts):
    file = a.run / f"doc-{i:04d}.json"
    require(file.is_file() or not a.check, "missing receipt")
    run(a, identity, row["uid"], row["text"], row["text_sha"], LX, i)
    receipts.append(sha(file))
    event = events(file.with_suffix(".log"), LX, {row["uid"]}).get(row["uid"])
    result = event["values"] if event else {}
    status = json.loads(file.read_text())
    require(len(result) == status["n"], "inconsistent record")
    require(
        status["status"] != 0 or (event and event["done"] and result.keys() == LX),
        "truncated",
    )
    return status["status"], result


def reconcile(first, second):
    for k in first.keys() & second.keys():
        require(same(first[k], second[k]), "unstable output on retry")
    return {**first, **second}


def complete(groups_seen, target):
    return (
        target > 0
        and sum(c["calls"] for c in groups_seen.values()) == target
        and all(
            c["complete"] == c["calls"] and c["unavailable"] == 0
            for c in groups_seen.values()
        )
    )


def main(a):
    rows, values = authenticated(a.work)
    identity = verify(a.reference)
    a.lazy = True
    a.run.mkdir(exist_ok=True, mode=0o700)
    start = time.monotonic()
    sequence = list((diagnostic if a.diagnostic else order)(rows, values))
    indices = {i for i, _ in sequence}
    require(
        len(indices) == len(sequence) and (a.diagnostic or len(indices) == len(rows)),
        "bad ordering",
    )
    expected = {f"doc-{i:04d}.json" for i in indices}
    require(
        all(p.name in expected for p in a.run.glob("doc-*.json")), "out-of-panel call"
    )
    groups_seen = {"changed": Counter(), "unchanged": Counter()}
    attempts = Counter()
    receipts = []
    retried = set()
    if a.retry_timeout is not None:
        require(a.retry_timeout > a.timeout, "retry must increase time limit")
        retry = copy(a)
        retry.timeout = a.retry_timeout
        retry.run = a.run / f"retry-{retry.timeout}"
        if not a.check:
            retry.run.mkdir(exist_ok=True, mode=0o700)
    for number, (i, changed) in enumerate(sequence):
        file = a.run / f"doc-{i:04d}.json"
        row = rows[i]
        if not file.exists() and (
            a.check or number >= a.stop or time.monotonic() - start >= a.budget
        ):
            continue
        status, result = observe(a, identity, row, i, receipts)
        attempts["initial"] += 1
        if status == 124:
            attempts["initial_timeout"] += 1
            attempts["values_before_timeout"] += len(result)
            if a.retry_timeout and (
                (retry.run / file.name).is_file()
                or (
                    not a.check
                    and number < a.stop
                    and time.monotonic() - start < a.budget
                )
            ):
                status, second = observe(retry, identity, row, i, receipts)
                retried.add(file.name)
                attempts["retry"] += 1
                attempts["retry_complete"] += int(status == 0)
                attempts["repeated"] += len(result.keys() & second.keys())
                attempts["added"] += len(second.keys() - result.keys())
                result = reconcile(result, second)
        c = groups_seen["changed" if changed else "unchanged"]
        c["calls"] += 1
        c["complete"] += int(status == 0)
        c.update(classify(*values[i], result))
    if a.retry_timeout:
        require(
            retried == {p.name for p in retry.run.glob("doc-*.json")},
            "unexpected retry receipt",
        )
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
    if a.require_complete:
        require(complete(groups_seen, len(sequence)), "incomplete reference panel")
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
                "calls": attempts["initial"],
                "attempts": attempts,
                "timeout": a.timeout,
                "retry_timeout": a.retry_timeout,
                "target": len(sequence),
                "diagnostic": a.diagnostic,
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
    cli.add_argument(
        "--require-complete",
        action="store_true",
        help="reject a missing or incomplete call, even if its partial output was usable",
    )
    cli.add_argument(
        "--retry-timeout",
        type=int,
        help="repeat only timed-out documents in a separate directory",
    )
    cli.add_argument("--memory", default="1450m")
    cli.add_argument("--budget", type=int, default=3600)
    cli.add_argument("--stop", type=int, default=10000)
    cli.add_argument("--check", action="store_true")
    cli.add_argument(
        "--diagnostic",
        action="store_true",
        help="target extreme changes, errors, U+2060 and short controls",
    )
    cli.add_argument("--output", type=Path)
    main(cli.parse_args())
