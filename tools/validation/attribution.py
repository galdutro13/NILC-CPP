"""Attribute transitions in publication order, with reverse-order sensitivities.

Counts overlap. A step may change a cell that eventually returns to A. The
impact of a step in this sequence is not its stand-alone causal effect.
"""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from boundaries import sha
from impact import prefixed, write
from panel import CORE, FULL, LABELS, REV, draw, published, require, same
from strata import contrasts, domains
from survey import Design, effective_size
from trajectory import STAGES

ISSUES = [
    i
    for step in STAGES
    if step["issue"] != "17-default"
    for i in step["issue"].split("+")
]
FACTORS = {"25": "26", "27": "28", "5": "6"}


def key(row):
    return row["document_id"], row["metric"]


def paths(events, cells):
    order = {issue: i for i, issue in enumerate(ISSUES)}
    chain = defaultdict(list)
    for event in events:
        k = key(event)
        require(k in cells and event["issue"] in order, "unknown transition")
        prev = chain[k]
        if prev:
            require(
                order[prev[-1]["issue"]] < order[event["issue"]],
                "duplicate or reversed event",
            )
        x = prev[-1]["after"] if prev else cells[k]["a"]
        require(
            same(x, event["before"]) and not same(x, event["after"]),
            "bad starting value or non-event",
        )
        prev.append(event)
    for k, cell in cells.items():
        require(
            same(chain[k][-1]["after"] if k in chain else cell["a"], cell["b"]),
            "missing transition",
        )
        require(
            cell["changed"] == (not same(cell["a"], cell["b"])),
            "state-only effect requires investigation",
        )
    return dict(chain)


def marginal(factors, chain):
    """Check both paths of each 2x2 subexperiment, without adding their effects."""
    expected = {
        (key(v), v["issue"])
        for path in chain.values()
        for v in path
        if v["issue"] in {*FACTORS, *FACTORS.values()}
    }
    observed = set()
    result = defaultdict(list)
    seen = set()
    for r in factors:
        k = key(r)
        a, b = r["first"], r["second"]
        require(FACTORS.get(a) == b and (k, a) not in seen, "factor or repeated cell")
        seen.add((k, a))
        x, y, z, xy = (r[j] for j in ("initial", "only_first", "only_second", "both"))
        forward = {u["issue"]: u for u in chain.get(k, [])}
        for name, left, right, l2, r2 in [(a, x, y, z, xy), (b, y, xy, x, z)]:
            direct = not same(left, right)
            alternate = not same(l2, r2)
            if direct:
                observed.add((k, name))
                require(
                    name in forward
                    and same(left, forward[name]["before"])
                    and same(right, forward[name]["after"]),
                    "inconsistent forward path",
                )
            result[name].append((k, direct, alternate, not same(x, xy)))
    require(expected == observed, "missing factorial evidence")
    return result


def sensitivity(factors, weights):
    records = []
    for issue in [*FACTORS, *FACTORS.values()]:
        seen = factors[issue]
        for name, index in (("sequence", 1), ("reverse", 2), ("joint", 3)):
            changed = [v[0] for v in seen if v[index]]
            ids = {k[0] for k in changed}
            records.append(
                {
                    "issue": issue,
                    "order": name,
                    "events": len(changed),
                    "documents": len(ids),
                    "proportion": sum(w for uid, w in weights.items() if uid in ids)
                    / sum(weights.values()),
                }
            )
    return records


def aggregate(meta, cells, chain, factors):
    design = Design(meta)
    weights = {r["uid"]: r["weight"] for r in meta}
    issue_rows = []
    metrics = []
    events = defaultdict(list)
    for path in chain.values():
        for x in path:
            events[x["issue"]].append(x)
    docsets = {i: {x["document_id"] for x in events[i]} for i in ISSUES}
    incidence = design.intervals(
        np.asarray([[uid in docsets[i] for i in ISSUES] for uid in weights]),
        binary=True,
    )
    for i, issue in enumerate(ISSUES):
        rows = events[issue]
        by_metric = defaultdict(list)
        for e in rows:
            by_metric[e["metric"]].append(e)

        def counts(group):
            visible = [r for r in group if cells[key(r)]["changed"]]
            single = [r for r in visible if len(chain[key(r)]) == 1]
            return {
                "events": len(group),
                "exclusive_final": len(single),
                "shared_final": len(visible) - len(single),
                "cancelled": len(group) - len(visible),
                "numeric": sum(
                    published(v["before"]) and published(v["after"]) for v in group
                ),
            }

        issue_rows.append(
            dict(
                issue=issue,
                documents=len(docsets[issue]),
                **prefixed("p", incidence[i]),
                columns=len(by_metric),
                core_events=sum(x["metric"] in CORE for x in rows),
                **counts(rows),
            )
        )
        for name, group in sorted(by_metric.items()):
            valid = [
                x for x in group if published(x["before"]) and published(x["after"])
            ]
            delta = np.asarray([x["after"] - x["before"] for x in valid])
            w = np.asarray([weights[x["document_id"]] for x in valid])
            metrics.append(
                dict(
                    issue=issue,
                    metric=name,
                    **counts(group),
                    proportion=sum(weights[x["document_id"]] for x in group) / design.N,
                    up=int((delta > 0).sum()),
                    down=int((delta < 0).sum()),
                    conditional_delta=float(np.average(delta, weights=w))
                    if valid
                    else None,
                    conditional_absolute=float(np.average(np.abs(delta), weights=w))
                    if valid
                    else None,
                    max_absolute=float(np.max(np.abs(delta))) if valid else None,
                )
            )
    return issue_rows, metrics, sensitivity(factors, weights)


def by_domain(meta, cells, chain):
    """Estimate exposure to each step, keeping the document as sampling unit."""
    design = Design(meta)
    uids = {r["uid"]: i for i, r in enumerate(meta)}
    steps = {issue: i for i, issue in enumerate(ISSUES)}
    totals = np.zeros((len(meta), len(ISSUES)), dtype=int)
    visible = np.zeros_like(totals)
    exclusive = np.zeros_like(totals)
    for k, path in chain.items():
        for event in path:
            idx = uids[k[0]], steps[event["issue"]]
            totals[idx] += 1
            if cells[k]["changed"]:
                visible[idx] += 1
                exclusive[idx] += len(path) == 1

    groups, differences = [], []
    for header, idx in domains(meta):
        w = np.zeros_like(design.w)
        w[idx] = design.w[idx]
        incidence = design.intervals(totals > 0, binary=True, weights=w)
        for j, issue in enumerate(ISSUES):
            groups.append(
                dict(
                    **header,
                    issue=issue,
                    n=len(idx),
                    N=round(w.sum()),
                    effective=effective_size(w),
                    documents=int(np.count_nonzero(totals[idx, j])),
                    **prefixed("p", incidence[j]),
                    events=int(totals[idx, j].sum()),
                    mean_events=float(np.average(totals[:, j], weights=w)),
                    exclusive_final=int(exclusive[idx, j].sum()),
                    shared_final=int((visible[idx, j] - exclusive[idx, j]).sum()),
                    cancelled=int((totals[idx, j] - visible[idx, j]).sum()),
                )
            )
    for header, wa, wb in contrasts(meta):
        # Within either side, reweight to the pooled mass of common strata.
        # Across sides the sampled strata are disjoint.
        estimates = [
            design.intervals(totals > 0, binary=True, weights=w) for w in (wa, wb)
        ]
        for issue, left, right in zip(ISSUES, *estimates, strict=True):
            d = right["mean"] - left["mean"]
            margin = None
            if left["se"] is not None and right["se"] is not None:
                margin = 1.95996398454 * np.hypot(left["se"], right["se"])
            differences.append(
                dict(
                    **header,
                    issue=issue,
                    p_a=left["mean"],
                    p_b=right["mean"],
                    difference=d,
                    lo=max(-1, d - margin) if margin is not None else None,
                    hi=min(1, d + margin) if margin is not None else None,
                )
            )
    return groups, differences


def read(data, matrix, trajectory):
    meta = draw(data)
    receipt = json.loads((trajectory / "manifest.json").read_text())
    source = json.loads((matrix / "manifest.json").read_text())
    require(
        receipt["stages"] == STAGES
        and not receipt["screen"]
        and receipt["verified"] == len(FULL) * len(meta)
        and receipt["inputs"] == {k: sha(data / (k + ".parquet")) for k in LABELS}
        and all(
            receipt["executables"][k] == v for k, v in source["executables"].items()
        )
        and source["input"] == sha(data / "main.parquet")
        and source["rev"] == REV,
        "incompatible campaigns",
    )

    def load(d, k, h):
        f = d / (k + ".parquet")
        require(sha(f) == h, "changed artifact")
        return pq.read_table(f).to_pylist()

    rows = load(matrix, "cells", source["output"])
    require(
        [key(r) for r in rows] == [(r["uid"], m) for r in meta for m in FULL],
        "incomplete matrix",
    )
    cells = {key(r): r for r in rows}
    events = load(trajectory, "history", receipt["history"])
    chain = paths(events, cells)
    controls = load(trajectory, "interaction", receipt["interaction"])
    ids = {r["uid"] for r in meta}
    require(
        all(key(r) in cells and r["document_id"] in ids for r in controls),
        "unknown experiment ID",
    )
    factors = marginal(controls, chain)
    return meta, cells, chain, factors


def sequences(meta, cells, chain):
    """Partition touched cells by metric and the entire ordered list of steps."""
    weights = {row["uid"]: row["weight"] for row in meta}
    population = sum(weights.values())
    counts = Counter()
    mass = Counter()
    for key, path in chain.items():
        uid, name = key
        order = ">".join(e["issue"] for e in path)
        group = name, order, cells[key]["changed"]
        counts[group] += 1
        mass[group] += weights[uid]
    return [
        {
            "metric": name,
            "sequence": order,
            "changed": changed,
            "cells": counts[name, order, changed],
            "proportion": mass[name, order, changed] / population,
        }
        for name, order, changed in sorted(counts)
    ]


def main(args):
    meta, cells, chain, factors = read(args.data, args.matrix, args.trajectory)
    issues, metrics, order = aggregate(meta, cells, chain, factors)
    groups, differences = by_domain(meta, cells, chain)
    totals = Counter((len(path), cells[k]["changed"]) for k, path in chain.items())
    records = [
        {"steps": steps, "changed": changed, "cells": count}
        for (steps, changed), count in sorted(totals.items())
    ]
    require(
        sum(x["events"] for x in issues) == sum(k[0] * v for k, v in totals.items()),
        "lost event",
    )
    args.output.mkdir(exist_ok=False)
    for name, rows in [
        ("issues", issues),
        ("transitions", metrics),
        ("order", order),
        ("paths", records),
        ("sequences", sequences(meta, cells, chain)),
        ("issue-domains", groups),
        ("issue-contrasts", differences),
    ]:
        write(args.output / (name + ".csv"), rows)
    print(
        "classified",
        len(cells),
        "paths",
        len(chain),
        "events",
        sum(map(len, chain.values())),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for field in ["data", "matrix", "trajectory", "output"]:
        cli.add_argument(field, type=Path)
    main(cli.parse_args())
