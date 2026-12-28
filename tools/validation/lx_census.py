"""Recheck all pt-BR bodies containing a potential extra LX word boundary.

All row-level files are private. "extract" reproduces the frame before
retaining these bodies. "run" contrasts two native builds with equal models.
"""

import argparse
import hashlib
import json
import os
import statistics
from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from boundaries import sha
from collect import model_hashes
from lx_spacing import EXTRA
from panel import (
    AUX,
    CORE,
    FULL,
    LX,
    REPORTS,
    check_inputs,
    inventory,
    published,
    require,
    same,
    syntax,
    table,
)
from replay import run
from spacing import scan


def save(dest, data):
    with dest.open("x") as f:
        json.dump(
            data, f, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False
        )
        f.write("\n")


def select(args):
    selected = []
    counts = Counter()

    def visit(meta, text):
        if any(c in text for c in EXTRA):
            selected.append({**meta, "text": text})
            for c in EXTRA:
                counts[f"U+{ord(c):04X}"] += int(c in text)

    current = scan(args.corpus, visit)
    require(current == json.loads((REPORTS / "spacing.json").read_text()), "frame")
    require(counts == {k: current["documents"][k] for k in counts}, "census")
    require(len({r["uid"] for r in selected}) == len(selected), "duplicate")
    selected.sort(key=lambda r: (r["length"], r["uid"]))
    src = args.work / "selected.parquet"
    require(not src.exists(), "output already exists")
    pq.write_table(pa.Table.from_pylist(selected), src)
    result = {
        "frame": current["frame"],
        "size": current["eligible"],
        "n": len(selected),
        "marks": dict(counts),
        "characters": sum(r["length"] for r in selected),
        "longest": selected[-1]["length"],
        "selected": sha(src),
    }
    save(args.work / "selection.json", result)
    print(result, flush=True)


def selected(work):
    src = work / "selected.parquet"
    record = json.loads((work / "selection.json").read_text())
    require(record["selected"] == sha(src), "private input changed")
    rows = pq.read_table(src).to_pylist()
    require(record["n"] == len(rows), "missing records")
    for row in rows:
        text = row["text"]
        require(
            len(text) == row["length"]
            and hashlib.sha256(text.encode()).hexdigest() == row["text_sha"]
            and any(c in text for c in EXTRA),
            "content or selection",
        )
    return rows, record


def groups(rows):
    # Bound the cost of resuming even on long documents.
    low = 0
    while low < len(rows):
        hi = low
        size = 0
        while hi < len(rows) and size + rows[hi]["length"] <= 1500000:
            size += rows[hi]["length"]
            hi += 1
        hi = max(hi, low + 1)
        yield f"part-{low:04}-{hi:04}", rows[low:hi]
        low = hi


def compare(args):
    rows, record = selected(args.work)
    models = inventory("B")
    bins = {"before": args.prior, "after": args.current}
    binaries = {k: sha(v) for k, v in bins.items()}
    require(model_hashes(args.models) == models, "wrong models")
    states = {k: {} for k in bins}
    all_cells = []
    receipts = []
    for label, batch in groups(rows):
        p = args.work / label
        p.mkdir(exist_ok=True)
        src = p / "text.parquet"
        if not src.exists():
            pq.write_table(
                pa.table(
                    {
                        "document_id": [r["uid"] for r in batch],
                        "text": [r["text"] for r in batch],
                    }
                ),
                src,
            )
        ids = check_inputs(src, batch)
        digest = sha(src)
        results = {}
        for k, exe in bins.items():
            for profile in ("core", "full"):
                dst = p / f"{k}-{profile}.parquet"
                require(sha(exe) == binaries[k], "build changed")
                config = {"src": digest, "models": models, "frame": record["frame"]}
                run(src, dst, ids, exe, args.models, profile, config)
                receipts.append(sha(dst.with_suffix(".json")))
                results[k, profile] = table(dst, ids, profile)
                if profile == "full":
                    states[k].update(
                        syntax(results[k, profile], dst.with_suffix(".log"))
                    )
        for pair in zip(
            results["before", "core"],
            results["after", "core"],
            results["before", "full"],
            results["after", "full"],
            strict=True,
        ):
            a, b, old, new = pair
            require(
                all(
                    same(a[k], b[k]) and same(a[k], old[k]) and same(a[k], new[k])
                    for k in CORE
                ),
                "core changed or mismatched profiles",
            )
            require(same(old["dep_distance"], new["dep_distance"]), "Malt changed")
            all_cells.append((old, new))
        require(digest == sha(src), "input changed")
    require(
        model_hashes(args.models) == models and len(all_cells) == record["n"],
        "inventory",
    )
    summary = summarize(rows, all_cells, states)
    result = {
        "frame": record,
        "binaries": binaries,
        "receipts_digest": hashlib.sha256("".join(receipts).encode()).hexdigest(),
        "metric_positions": len(rows) * (len(FULL) + len(CORE)),
        "diagnostic_positions": len(rows) * len(AUX),
        "syntax_failures": {k: len(v) for k, v in states.items()},
        **summary,
    }
    target = args.work / "comparison.json"
    if not target.exists():
        save(target, result)
    require(json.loads(target.read_text()) == result, "comparison changed")
    print(json.dumps(summary, sort_keys=True))


def summarize(rows, values, states):
    marks = Counter()
    by_group = Counter()
    total = Counter()
    deltas = {k: [] for k in sorted(LX)}
    counts = Counter()
    diagnostics = Counter()
    for meta, (old, new) in zip(rows, values, strict=True):
        uid = meta["uid"]
        require(old["document_id"] == uid == new["document_id"], "order")
        group = "+".join(f"U+{ord(c):04X}" for c in EXTRA if c in meta["text"])
        marks[group] += 1
        changed = {k for k in LX if not same(old[k], new[k])}
        audit = {k for k in AUX if old[k] != new[k]}
        if changed:
            by_group[group] += 1
        diagnostics.update(audit)
        if audit:
            total["diagnostic_changes"] += 1
        if states["before"].get(uid) != states["after"].get(uid):
            total["status_changes"] += 1
        for k in changed:
            counts[k] += 1
            if published(old[k]) and published(new[k]):
                deltas[k].append(round(new[k] - old[k], 5))
    result = {}
    for k, delta in deltas.items():
        result[k] = {
            "changes": counts[k],
            "numeric": len(delta),
            "increases": sum(x > 0 for x in delta),
            "decreases": sum(x < 0 for x in delta),
            "mean_delta_changed": statistics.mean(delta) if delta else None,
            "median_absolute_changed": statistics.median(map(abs, delta))
            if delta
            else None,
            "max_absolute": max(map(abs, delta), default=None),
        }
    return {
        "documents_by_character": dict(marks),
        "changed_by_character": dict(by_group),
        "changed_documents": sum(by_group.values()),
        "changed_cells": sum(counts.values()),
        "lx": result,
        "changed_diagnostics": dict(diagnostics),
        "changed_audit_documents": total["diagnostic_changes"],
        "changed_status_documents": total["status_changes"],
    }


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    p = sub.add_parser("extract")
    p.add_argument("corpus", type=Path)
    p.add_argument("work", type=Path)
    run_parser = sub.add_parser("run")
    for field in ("work", "prior", "current", "models"):
        run_parser.add_argument(field, type=Path)
    args = cli.parse_args()
    if args.command == "extract":
        args.work.mkdir(mode=0o700)
        select(args)
    else:
        compare(args)
