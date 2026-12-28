"""Assemble and cross-check the aggregate tables for a Carolina comparison.

Accepts result directories produced by the tools in docs/CAROLINA.md.
Writes to a fresh directory. Never copies a manifest or a document row.
"""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from boundaries import sha
from impact import write
from panel import CORE, FULL, require

PRIVATE = {"id", "uid", "document_id", "text", "text_sha", "title", "author", "sha256"}


def load(folder, name):
    with (folder / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        table = csv.DictReader(f)
        require(not PRIVATE.intersection(table.fieldnames), "document column")
        rows = list(table)
    require(rows and all(None not in r and None not in r.values() for r in rows), name)
    return rows


def groups(rows):
    for r in rows:
        for k in ("n", "n_a", "n_b"):
            if k in r:
                require(int(r[k]) >= 5, "domain below minimum size")


def index(rows, field):
    by = {row[field]: row for row in rows}
    require(len(by) == len(rows), f"duplicate {field}")
    return by


def native(impact, strata, metrics):
    for name in ("families", "sensitivity"):
        yield name, load(impact, name)
    yield "metrics", list(metrics.values())
    for name in ("groups", "group-metrics", "contrasts"):
        subset = load(strata, name)
        groups(subset)
        yield (
            name,
            [{k: v for k, v in r.items() if not k.startswith("br_")} for r in subset],
        )


def check_r(availability, agreement, metrics):
    by = index([r for r in agreement if r["level"] == "profile"], "name")
    totals = load(availability, "transitions")
    for profile, keys in [("core", CORE), ("full", FULL)]:
        overall = by[profile]
        comparison = index([r for r in totals if r["profile"] == profile], "group")[
            "all"
        ]
        for k in [
            "n_cells",
            "n_all_valid",
            "n_all_valid_br_equal",
            "n_all_valid_ar_equal",
            "n_control_pair",
            "n_control_equal",
            "n_br_unexplained",
        ]:
            require(
                int(overall[k]) == sum(int(metrics[m][k]) for m in keys),
                f"{profile}: {k}",
            )
        for field, parts in (
            ("n_cells", ["n_cells"]),
            ("n_all_valid", ["n_paired"]),
            ("n_all_valid_ar_equal", ["n_both", "n_loss"]),
            ("n_all_valid_br_equal", ["n_both", "n_gain"]),
        ):
            require(
                int(overall[field]) == sum(int(comparison[k]) for k in parts), field
            )
        require(
            int(comparison["n_paired"])
            == sum(
                int(comparison[k])
                for k in (
                    "n_gain",
                    "n_loss",
                    "n_both",
                    "n_neither_changed",
                    "n_neither_same",
                )
            ),
            "reference partition",
        )
    return totals


def paired(impact, availability, metrics):
    agreement = load(impact, "agreement")
    cells = index([r for r in agreement if r["level"] == "metric"], "name")
    require(set(metrics) == set(cells) == set(FULL), "incomplete coverage table")
    yield "python/agreement", agreement
    yield "python/transitions", check_r(availability, agreement, cells)
    for name in ("document-agreement", "limits", "reference-groups", "reference-gaps"):
        if name == "reference-gaps" and all(
            r["n_cells"] == r["n_r_valid"] for r in cells.values()
        ):
            continue
        records = load(availability, name)
        if name == "reference-groups":
            groups(records)
        yield "python/" + name, records
    distributions = load(impact, "distributions")
    orders = load(availability, "ordering")
    require(
        len(distributions) == 3 * len(FULL) and len(orders) == 4 * len(FULL),
        "pair rows",
    )
    for rec in distributions:
        m, k = rec["metric"], rec["pair"].lower()
        target = metrics[m]["n_pair"] if k == "ab" else cells[m][f"n_{k}_pair"]
        require(
            int(rec.get("n") or 0) == int(target), "different numerical denominators"
        )
    for rec in orders:
        m = rec["metric"]
        n = int(
            metrics[m]["n_pair"] if rec["universe"] == "AB" else cells[m]["n_all_valid"]
        )
        require(
            n == int(rec["n_documents"]) and int(rec["n_pairs"]) == n * (n - 1) // 2,
            "order coverage",
        )
        require(
            sum(
                int(rec["n_" + key])
                for key in ("steady", "reversed", "split", "joined", "tied")
            )
            == int(rec["n_pairs"]),
            "order partition",
        )
    for key in ("AB", "AR", "BR"):
        require(
            set(index([r for r in distributions if r["pair"] == key], "metric"))
            == set(FULL),
            "distribution rows",
        )
        require(
            set(
                index(
                    [r for r in orders if r["pair"] == key and r["universe"] == "ABR"],
                    "metric",
                )
            )
            == set(FULL),
            "paired ranks",
        )
    yield "ab", [r for r in distributions if r["pair"] == "AB"]
    native_order = [r for r in orders if r["universe"] == "AB"]
    require(
        set(index(native_order, "metric")) == set(FULL)
        and all(r["pair"] == "AB" for r in native_order),
        "native ranks",
    )
    yield "ordering-ab", native_order
    yield "python/distributions", [r for r in distributions if r["pair"] != "AB"]
    yield "python/ordering", [r for r in orders if r["universe"] == "ABR"]


def attributed(folder, metrics):
    steps = index(load(folder, "issues"), "issue")
    paths = load(folder, "paths")
    effects = load(folder, "transitions")
    sequences = load(folder, "sequences")
    all_steps = Counter()
    final = Counter()
    lengths = Counter()
    for r in sequences:
        order = r["sequence"].split(">")
        name = r["metric"]
        n = int(r["cells"])
        require(
            name in metrics and n > 0 and 0 < float(r["proportion"]) <= 1 + 1e-12,
            "sequence",
        )
        require(len(set(order)) == len(order) and set(order) <= steps.keys(), "steps")
        require(r["changed"] in {"True", "False"}, "outcome")
        lengths[len(order), r["changed"]] += n
        if r["changed"] == "True":
            final[name] += n
        for issue in order:
            all_steps[issue, name] += n
    require(
        lengths == {(int(r["steps"]), r["changed"]): int(r["cells"]) for r in paths},
        "step counts",
    )
    require(
        all_steps == {(r["issue"], r["metric"]): int(r["events"]) for r in effects},
        "path events",
    )
    require(
        all(final[k] == int(r["n_changed"]) for k, r in metrics.items()), "path totals"
    )
    require(set(steps) == {str(i) for i in range(1, 32)}, "uncovered issue")
    require(
        sum(int(r["cells"]) for r in paths if r["changed"] == "True")
        == sum(int(v["n_changed"]) for v in metrics.values()),
        "unexplained final results",
    )
    require(
        sum(int(r["cells"]) * int(r["steps"]) for r in paths)
        == sum(int(v["events"]) for v in steps.values()),
        "unexplained steps",
    )
    for k, v in steps.items():
        subset = [r for r in effects if r["issue"] == k]
        require(len(index(subset, "metric")) == int(v["columns"]), "column coverage")
        for field in (
            "events",
            "exclusive_final",
            "shared_final",
            "cancelled",
            "numeric",
        ):
            require(int(v[field]) == sum(int(r[field]) for r in subset), field)
    yield "issues/issues", list(steps.values())
    yield "issues/transitions", effects
    yield "issues/paths", paths
    yield "issues/sequences", sequences
    yield "issues/order", load(folder, "order")
    for name in ("issue-domains", "issue-contrasts"):
        rows = load(folder, name)
        groups(rows)
        yield "issues/" + name, rows


def assemble(args):
    manifest = json.loads((args.impact / "impact.json").read_text())
    raw = json.loads((args.matrix / "manifest.json").read_text())
    require(
        manifest["matrix"] == raw["output"] == sha(args.matrix / "cells.parquet"),
        "matrix",
    )
    require(manifest["replicates"] == 2000, "quick comparison")
    for name in ("metrics", "families", "sensitivity", "distributions", "agreement"):
        file = name + ".csv"
        require(
            sha(args.impact / file) == manifest["files"][file], "changed impact file"
        )
    metrics = index(load(args.impact, "metrics"), "metric")
    out = dict(native(args.impact, args.strata, metrics))
    out.update(paired(args.impact, args.availability, metrics))
    if args.attribution:
        out.update(attributed(args.attribution, metrics))
    args.output.mkdir(mode=0o700, exist_ok=False)
    for name, rows in out.items():
        p = args.output / (name + ".csv")
        p.parent.mkdir(mode=0o700, exist_ok=True)
        write(p, rows)
        print(name, len(rows), sha(p))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ["matrix", "impact", "strata", "availability", "output"]:
        p.add_argument(arg, type=Path)
    p.add_argument("--attribution", type=Path)
    assemble(p.parse_args())
