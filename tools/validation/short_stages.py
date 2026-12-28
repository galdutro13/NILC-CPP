"""Attribute changes in the shortest band along the same 29 historical steps.

The target is the final core profile. Reuse historical binaries by verifying
their identities against the independent long-panel control receipts.
"""

import argparse
import hashlib
import json
import os
from collections import Counter
from fractions import Fraction
from pathlib import Path

import numpy as np
from extend_census import SOURCE, population
from group_means import SCALE
from lx_census import save
from panel import CORE, REV, require, sha
from replay import materialize
from short_texts import FINAL, check_instances, evaluate, published_report, verified
from trajectory import ALLOWED, STAGES, expected_resources

REVIEW = "PRODUCT_REVIEW_COM_W"
OTHER = "kaggle.com/olistbr/brazilian-ecommerce"
SIZES = [106901, 33751]
COLUMNS = ("positive_words", "negative_words")
SEQUENCE = [s["issue"] for s in STAGES]


def artifacts(a):
    src = a.controls / "seal.json"
    require(sha(src) == a.seal, "unverified controls")
    seal = json.loads(src.read_text())
    require(
        seal["revs"] == REV and [r["issue"] for r in seal["stages"]] == SEQUENCE,
        "different stages",
    )
    result = {}
    for s in STAGES:
        tag = s["tag"]
        revision = s["revision"]
        profile = "full" if tag in {"27", "30", "31", "14"} else "core"
        receipt = a.controls / (tag + "-" + profile + ".json")
        require(sha(receipt) == seal["receipts"][receipt.name], "control receipt")
        recorded = json.loads(receipt.read_text())
        exe = a.bins / revision[:7]
        require(
            recorded["rev"] == revision
            and recorded["exe"] == sha(exe)
            and recorded["models"] == expected_resources(tag),
            "wrong binary or resources",
        )
        result[revision] = recorded["exe"]
    return result


def quantized(values):
    require(np.isfinite(values).all() and (np.abs(values) < 1e6).all(), "out of range")
    q = np.rint(values * SCALE).astype(np.int64)
    require(np.array_equal(q / SCALE, values), "off grid")
    return q


def source_diff(sums):
    return Fraction(int(sums[1]), SIZES[1] * SCALE) - Fraction(
        int(sums[0]), SIZES[0] * SCALE
    )


def stage_stats():
    return {
        "affected": 0,
        "changes": Counter(),
        "reached": Counter(),
        "left": Counter(),
    }


def add(step, old, new, final):
    changed = old.delta(new)
    step["affected"] += int(changed.any(1).sum())
    for field, mask in (
        ("changes", changed),
        ("reached", changed & ~new.delta(final)),
        ("left", changed & ~old.delta(final)),
    ):
        step[field].update(
            {name: int(n) for name, n in zip(old.names, mask.sum(0), strict=True) if n}
        )
    return changed


def accumulate(target, out, indices):
    columns = [out.names.index(name) for name in COLUMNS]
    require(not out.missing[:, columns].any(), "missing LIWC")
    data = quantized(out.values[:, columns])
    for i, idx in enumerate(indices):
        target[i] += data[idx].sum(0)


def verify_resources(resources):
    # materialize shares large files by symlink. Memoize within one pass only.
    seen = {}
    for tag, folder in resources.items():
        observed = {}
        for path in folder.iterdir():
            source = path.resolve(strict=True)
            if source not in seen:
                seen[source] = sha(source)
            observed[path.name] = seen[source]
        require(observed == expected_resources(tag), "changed resources")


def issue_analysis(a):
    before = json.loads(a.report.read_text())
    published_report(before)
    binaries = artifacts(a)
    resources = materialize(a.run / "snapshots", a.models_a, a.models_b)
    require(sha(a.short / "inputs.json") == before["inputs"], "wrong inputs")
    groups = {
        r["uid"]: r["source"]
        for r in population(a.population)
        if r["length"] <= 213 and r["genre"] == REVIEW
    }
    require(
        Counter(groups.values())
        == Counter(dict(zip((SOURCE, OTHER), SIZES, strict=True))),
        "source strata",
    )
    gtotals = np.zeros(2, np.int64)
    totals = {name: np.zeros((2, 2), np.int64) for name in ["A", *SEQUENCE, "final"]}
    steps = {name: stage_stats() for name in SEQUENCE}
    frequencies = Counter()
    final_changes = Counter()
    cancelled = Counter()
    digests = [hashlib.sha256() for _ in range(2)]
    verify_resources(resources)
    builds = {
        "A": (a.exe_a, a.models_a, before["binaries"][REV["A"]]),
        "B": (a.exe_b, a.models_b, before["binaries"][FINAL]),
    }
    inputs = verified(a.short, a.population)
    for k, src, pair, receipts in check_instances(a.short, inputs, builds, True, 1):
        for digest in receipts:
            digests[0].update(bytes.fromhex(digest))
        if k:
            continue
        folder = a.run / src.stem
        if not a.check:
            folder.mkdir(exist_ok=True)
        current = pair["A"].subset(sorted(CORE))
        final = pair["B"].subset(sorted(CORE))
        ids = current.ids
        delta = current.delta(final)
        path = np.zeros(delta.shape, np.uint8)
        indices = [
            np.array(
                [i for i, uid in enumerate(ids) if groups.get(uid) == g], dtype=int
            )
            for g in (SOURCE, OTHER)
        ]
        gtotals += list(map(len, indices))
        accumulate(totals["A"], current, indices)
        accumulate(totals["final"], final, indices)
        for s in STAGES:
            tag = s["tag"]
            label = s["issue"]
            rev = s["revision"]
            row, receipt = evaluate(
                src,
                ids,
                folder,
                label,
                a.bins / rev[:7],
                "core",
                resources[tag],
                binaries[rev],
                bool(a.check),
                snapshot=(rev, expected_resources(tag)),
            )
            digests[1].update(bytes.fromhex(receipt))
            accumulate(totals[label], row, indices)
            path += add(steps[label], current, row, final)
            require(
                set(steps[label]["changes"]) <= ALLOWED[label],
                f"unexpected change in {label}",
            )
            current = row
        require(not current.delta(final).any(), "post-integration change in core")
        frequencies.update(dict(enumerate(map(int, np.bincount(path.ravel())))))
        for target, mask in ((final_changes, delta), (cancelled, (path > 0) & ~delta)):
            target.update(
                {
                    name: int(n)
                    for name, n in zip(current.names, mask.sum(0), strict=True)
                    if n
                }
            )
        print(src.stem, "verified", int(gtotals.sum()), flush=True)
    require(
        digests[0].hexdigest() == before["receipts"] and gtotals.tolist() == SIZES,
        "coverage mismatch",
    )
    require(binaries == artifacts(a), "binaries changed")
    verify_resources(resources)
    return {
        "report": sha(a.report),
        "controls": a.seal,
        "revisions": binaries,
        "receipts": digests[1].hexdigest(),
        "sequence": SEQUENCE,
        "steps": steps,
        "histogram": {str(k): int(v) for k, v in frequencies.items() if v},
        "changes": final_changes,
        "cancelled": cancelled,
        "sources": [SOURCE, OTHER],
        "N": SIZES,
        "metrics": list(COLUMNS),
        "sums": {k: v.tolist() for k, v in totals.items()},
    }


def verify(data, report):
    counts = json.loads(report.read_text())
    published_report(counts)
    require(
        data["report"] == sha(report)
        and data["sources"] == [SOURCE, OTHER]
        and data["N"] == SIZES
        and data["metrics"] == list(COLUMNS),
        "wrong inputs",
    )
    require(
        data["sequence"] == SEQUENCE
        and set(data["steps"]) == set(SEQUENCE)
        and set(data["revisions"]) == {r["revision"] for r in STAGES},
        "stage coverage",
    )
    require(
        all(
            len(value) == 64 and len(bytes.fromhex(value)) == 32
            for value in [
                data["controls"],
                data["receipts"],
                *data["revisions"].values(),
            ]
        ),
        "digest",
    )
    b = counts["bands"][0]
    expected = {
        k: b["columns"][k]["changes"] for k in CORE if b["columns"][k]["changes"]
    }
    require(expected == data["changes"], "different endpoints")
    hist = {int(i): v for i, v in data["histogram"].items()}
    require(
        len(hist) == len(data["histogram"])
        and all(
            0 <= i <= len(SEQUENCE) and type(v) is int and v > 0
            for i, v in hist.items()
        )
        and sum(hist.values()) == len(CORE) * b["n"],
        "wrong multiplicities",
    )
    require(
        set(data["cancelled"]) <= set(CORE)
        and all(type(n) is int and n > 0 for n in data["cancelled"].values()),
        "invalid cancellations",
    )
    require(
        sum(hist.values()) - hist.get(0, 0)
        == sum(expected.values()) + sum(data["cancelled"].values())
        and hist.get(1, 0) <= sum(expected.values()),
        "wrong cancellations",
    )
    changes = Counter()
    departures = Counter()
    distance = Counter(expected)
    require(set(data["sums"]) == {"A", "final", *SEQUENCE}, "missing sums")
    bounded = False
    for name in ("A", *SEQUENCE, "final"):
        bounded |= name == "1"
        rows = data["sums"][name]
        require(
            len(rows) == len(SIZES)
            and all(
                len(row) == len(COLUMNS)
                and all(
                    type(v) is int and v >= 0 and (not bounded or v <= n * SCALE)
                    for v in row
                )
                for row, n in zip(rows, SIZES, strict=True)
            ),
            "invalid LIWC sums",
        )
    prev = data["sums"]["A"]
    for name in SEQUENCE:
        r = data["steps"][name]
        c = r["changes"]
        require(set(c) <= ALLOWED[name] & set(CORE), "unexplained column")
        require(
            type(r["affected"]) is int
            and all(type(v) is int and v > 0 for v in c.values())
            and max(c.values(), default=0)
            <= r["affected"]
            <= min(sum(c.values()), b["n"]),
            "invalid affected count",
        )
        for k in ("left", "reached"):
            require(
                set(r[k]) <= set(c)
                and all(type(v) is int and 0 < v <= c[m] for m, v in r[k].items()),
                "wrong movement",
            )
        for col, n in c.items():
            left = r["left"].get(col, 0)
            reached = r["reached"].get(col, 0)
            require(
                left + reached <= n
                and left <= b["n"] - distance[col]
                and n - left <= distance[col],
                "excess transitions",
            )
        departures.update(r["left"])
        distance.update(r["left"])
        distance.subtract(r["reached"])
        require(all(0 <= n <= b["n"] for n in distance.values()), "invalid distance")
        changes.update(c)
        current = data["sums"][name]
        for j, key in enumerate(COLUMNS):
            old = [row[j] for row in prev]
            new = [row[j] for row in current]
            require(
                sum(x != y for x, y in zip(old, new, strict=True)) <= c.get(key, 0),
                "changed sum",
            )
            if old != new:
                print(name, key, float(source_diff(new) - source_diff(old)))
        prev = current
    require(
        not any(distance.values()) and prev == data["sums"]["final"],
        "unreconciled final scores",
    )
    require(
        sum(changes.values()) == sum(k * v for k, v in hist.items()),
        "wrong event count",
    )
    for col, n in data["cancelled"].items():
        require(
            n <= departures[col]
            and expected.get(col, 0) + n <= b["n"]
            and expected.get(col, 0) + 2 * n <= changes[col],
            "unreachable cancellation count",
        )
    print(
        "changes",
        sum(changes.values()),
        "final",
        sum(expected.values()),
        "cancelled",
        sum(data["cancelled"].values()),
    )


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    run = sub.add_parser("run")
    for name in (
        "short",
        "population",
        "exe_a",
        "models_a",
        "exe_b",
        "models_b",
        "report",
        "bins",
        "controls",
    ):
        run.add_argument(name, type=Path)
    run.add_argument("seal")
    run.add_argument("run", type=Path)
    run.add_argument("--check", type=Path, metavar="OUTPUT")
    check = sub.add_parser("published")
    check.add_argument("report", type=Path)
    check.add_argument("summary", type=Path)
    args = parser.parse_args()
    if args.action == "run":
        data = issue_analysis(args)
        verify(data, args.report)
        if args.check:
            save(args.check, data)
    else:
        verify(json.loads(args.summary.read_text()), args.report)
