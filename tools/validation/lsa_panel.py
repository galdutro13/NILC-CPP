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
from collections import Counter
from itertools import pairwise
from pathlib import Path

import pyarrow.parquet as pq
from collect import model_hashes
from control_drift import steps
from panel import CORE, REV, inventory, require, sha, table
from reference import events
from replay import run as replay
from run_python import run, verify
from snapshots import COMBINED, ISOLATE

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
        "changed": sum(x != y for x, y, _ in triples),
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


def columns(arr):
    result = {}
    for k in METRICS:
        col = arr.names.index(k)
        require(not arr.missing[:, col].any(), "missing score in C++")
        result[k] = arr.values[:, col].tolist()
    return result


def progression(series, reference):
    """Count transitions, including a changed value still different from R."""
    previous = None
    changes = {}
    seen = set()
    for step, current in series:
        require(
            current.keys() == reference.keys() and step not in seen,
            "inconsistent steps",
        )
        seen.add(step)
        if previous is not None:
            diff = [counts(previous[k], current[k], reference[k]) for k in reference]
            changes[step] = {
                field: sum(r[field] for r in diff)
                for field in ("changed", "equal_a", "equal_b", "gain", "loss")
            }
        previous = current
    require(changes, "at least two revisions required")
    return changes


def paths(series):
    """Group positions by their entire sequence of changes, including returns."""
    result = {}
    for k in series[0][1]:
        names = [step for step, _ in series[1:]]
        transitions = Counter(
            tuple(
                step
                for step, (x, y) in zip(names, pairwise(row), strict=True)
                if x != y
            )
            for row in zip(*(scores[k] for _, scores in series), strict=True)
        )
        result[k] = [
            {"steps": list(seq), "count": n} for seq, n in sorted(transitions.items())
        ]
    return result


def isolate(a, ids, reference, series):
    """Run each half of the initial patch against A's resources in both orders."""
    bins, models, dest = a.isolate
    expected = inventory("A")
    require(model_hashes(models) == expected, "wrong resources for A")
    start, combined = series[:2]
    require((start[0], combined[0]) == ("A", "25+26"), "wrong initial steps")
    digest = sha(a.input)
    result = {}
    for first, second in (("25", "26"), ("26", "25")):
        name = "only" + first
        exe = bins / name
        build = json.loads(exe.with_suffix(".json").read_text())
        source = {"rev": REV["A"], "override": ISOLATE[name], "combined": COMBINED}
        require(
            build["source"] == source and build["artifacts"] == {name: sha(exe)},
            "wrong single-change build",
        )
        path = dest / (name + ".parquet")
        receipt = path.with_suffix(".json")
        require(not a.check or receipt.is_file(), "missing single-change run")
        config = {"src": digest, "build": build, "models": expected, "seal": a.seal}
        replay(a.input, path, ids, exe, models, "core", config)
        rows = table(path, ids, "core")
        scores = {k: [row[k] for row in rows] for k in METRICS}
        result[first] = {
            "build": build,
            "receipt": sha(receipt),
            "ordered": [first, second],
            "steps": progression(
                [start, (first, scores), (second, combined[1])], reference
            ),
        }
    require(
        sha(a.input) == digest and model_hashes(models) == expected, "changed inputs"
    )
    return result


def main(a):
    require(0 <= a.first < a.stop <= 40, "invalid range")
    require(a.output is None or a.check, "publish only after checking")
    if a.check or a.isolate:
        require((a.first, a.stop) == (0, 40), "partial verification")
    if not a.check:
        a.run.mkdir(parents=True, exist_ok=True)
    initial = verify(a.reference)
    main_sha = sha(a.main)
    ids, texts, data, info = panel(a)
    values, receipts = observed(a, ids, texts, initial)
    series = []
    if a.check or a.isolate:
        series = [
            (issue, columns(arr)) for issue, arr in steps(a.controls, a.seal, a.input)
        ]
    if a.isolate:
        factors = isolate(a, ids, values, series)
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
    old, new = (columns(data[k]["core"]) for k in ("A", "B"))
    results = {k: counts(old[k], new[k], values[k]) for k in METRICS}
    stages = progression(series, values)
    trace = list(stages.values())
    require(
        trace[0]["equal_a"] == sum(r["equal_a"] for r in results.values())
        and trace[-1]["equal_b"] == sum(r["equal_b"] for r in results.values()),
        "wrong trajectory",
    )
    summary = {
        "panel": info["sha256"],
        "main": main_sha,
        "controls": a.seal,
        "revisions": REV,
        "reference": initial,
        "receipts": receipts,
        "metrics": results,
        "steps": stages,
        "paths": paths(series),
    }
    if a.isolate:
        summary["factors"] = factors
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
    cli.add_argument(
        "--isolate",
        type=Path,
        nargs=3,
        metavar=("SNAPSHOTS", "MODELS_A", "DEST"),
        help="split #25 and #26 on the same panel using the two builds from snapshots.py",
    )
    cli.add_argument("--output", type=Path)
    main(cli.parse_args())
