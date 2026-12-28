"""Pair the published values by verified document and metric, with their states."""

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from boundaries import sha
from panel import (
    CORE,
    FULL,
    LX,
    MORPH,
    REV,
    diagnostic_controls,
    draw,
    native,
    published,
    require,
    same,
)
from reference import lines


def state(x, reason=None):
    if reason:
        return reason
    if isinstance(x, str):
        return "error_" + x
    if x is None:
        return "missing"
    if not math.isfinite(x):
        return (
            "nan"
            if math.isnan(x)
            else "positive_infinity"
            if x > 0
            else "negative_infinity"
        )
    return "zero" if x == 0 else "finite"


def contrast(a, b):
    if published(a) and published(b):
        return b - a
    return None


def classify(b, c, r, why, metric, words):
    """No column-wide exemptions. C uses only switches from the recorded policies."""
    if not published(r):
        return "unavailable_reference"
    if not published(b):
        if b is None and not words and metric in MORPH and r == 0:
            return "policy_5+6"
        return "unavailable_candidate"
    if not same(c, r):
        return "unexplained_control" if same(b, r) else "unexplained"
    if b == r:
        return "agreement"
    require(bool(why), "unattributed policy difference")
    return "policy_" + why


def row(uid, k, a, b, alternative, r, pending, diag, why, words, old_lx):
    sa = state(a)
    if old_lx and k in LX:
        sa = "partial_" + sa
    sb = state(b, diag)
    sr = state(r, pending)
    diff = not same(a, b) or sa != sb
    ref = classify(b, alternative, r, why, k, words)
    return {
        "document_id": uid,
        "metric": k,
        "a": a,
        "b": b,
        "r": None if isinstance(r, str) else r,
        "control": alternative,
        "a_state": sa,
        "b_state": sb,
        "r_state": sr,
        "changed": diff,
        "delta_ab": contrast(a, b),
        "delta_ar": contrast(a, r),
        "delta_br": contrast(b, r),
        "policy_path": why or "",
        "br_class": ref,
    }


def read_reference(root, meta):
    path = root / "analysis/reference.jsonl"
    manifest = json.loads(path.with_suffix(".json").read_text())
    require(
        manifest["ref"] == REV["R"] and sha(path) == manifest["output"],
        "reference receipts",
    )
    rows = {}
    for source, ref in zip(meta, lines(path), strict=True):
        uid = source["uid"]
        require(
            uid == ref["id"] and source["text_sha"] == ref["text_sha"],
            "different reference source text",
        )
        require(
            set(ref["values"]).isdisjoint(ref["pending"])
            and set(ref["values"]) | set(ref["pending"]) == set(FULL),
            "incomplete reference states",
        )
        rows[uid] = ref
    return rows, manifest


def generate(root, output):
    meta = draw(root / "data")
    native_results, diag, executables = native(root, meta)
    b = native_results["B"]
    controls, paths = diagnostic_controls(root, meta, executables["B"], b)
    refs, manifest = read_reference(root, meta)
    output.mkdir(mode=0o700, exist_ok=False)
    rows = []
    problems = []
    for m in meta:
        uid = m["uid"]
        a, candidate = native_results["A"][uid], b[uid]
        r = refs[uid]
        for k in FULL:
            result = row(
                uid,
                k,
                a[k],
                candidate[k],
                controls[uid][k],
                r["values"].get(k),
                r["pending"].get(k),
                diag.get(uid, {}).get(k),
                paths[uid].get(k),
                candidate["words"],
                a["lx_omitted"],
            )
            if result["br_class"].startswith("unexplained"):
                problems.append(result)
            rows.append(result)
    fields = {
        k: pa.float64()
        for k in ("a", "b", "control", "r", "delta_ab", "delta_ar", "delta_br")
    }
    schema = pa.schema(
        [
            (k, fields.get(k, pa.bool_() if k == "changed" else pa.string()))
            for k in rows[0]
        ]
    )
    dst = output / "cells.parquet"
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), dst, compression="zstd")
    (output / "exceptions.json").write_text(json.dumps(problems, indent=1))
    counts = defaultdict(dict)
    for profile, keys in (("core", set(CORE)), ("full", set(FULL))):
        subset = [v for v in rows if v["metric"] in keys]
        stats = counts[profile]
        stats["n"] = len(subset)
        stats["affected"] = len({v["document_id"] for v in subset if v["changed"]})
        stats["non_numeric_changed"] = sum(
            v["changed"] and v["delta_ab"] is None for v in subset
        )
        stats["numeric_changed"] = sum(v["delta_ab"] not in (None, 0) for v in subset)
        stats["br"] = Counter(v["br_class"] for v in subset)
        for side in "abr":
            stats[side] = Counter(v[side + "_state"] for v in subset)
        print(profile, stats, flush=True)
    (output / "manifest.json").write_text(
        json.dumps(
            {
                "output": sha(dst),
                "ref": manifest["output"],
                "rev": REV,
                "input": sha(root / "data/main.parquet"),
                "executables": executables,
                "stats": counts,
            },
            indent=2,
        )
    )
    return len(problems)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if generate(args.root, args.output):
        raise SystemExit("investigate unmatched reference cells")
