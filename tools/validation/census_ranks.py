"""Rank changes, strict cutoffs and tie-safe screening in paired census outputs.

Keep both tails. These probes are descriptive, not selection rules for a corpus.
No document-level output is published.
"""

import argparse
import math
import os
from pathlib import Path

import numpy as np
from census_incidence import render
from census_moments import (
    COLUMNS,
    DISTRIBUTIONS,
    GROUPS,
    LEVELS,
    SCALE,
    TOTAL,
    loads,
    matrix,
    publication_keys,
    read,
    sealed_data,
)
from lx_census import save
from panel import require

FILE = "census-ranks.json"
DOMAINS = "census-cutoffs.csv"
K = TOTAL // 20
CLASSES = ("adjectives", "adverbs", "nouns", "pronouns", "verbs")
GROUP = tuple(f"{c}_{s}" for c in CLASSES for s in ("max", "standard_deviation"))


def ranks(x):
    """Twice the midrank, centered at zero, including ties."""
    _, inv, count = np.unique(x, return_inverse=True, return_counts=True)
    return (2 * np.cumsum(count) - count - len(x))[inv]


def correlation(aa, ab, bb, n):
    require(
        all(type(i) is int for i in (aa, ab, bb))
        and 0 <= min(aa, bb) <= max(aa, bb) <= n * (n * n - 1) // 3
        and ab * ab <= aa * bb,
        "rank products",
    )
    return ab / math.sqrt(aa * bb) if aa and bb else None


def screening(a, b, qa, qb, sign):
    """Rows are old decisions, columns are new. 0 outside, 1 tied, 2 strictly in."""
    i = np.sign(a - qa) * sign + 1
    j = np.sign(b - qb) * sign + 1
    now = b > qa if sign == 1 else b < qa
    return {
        "table": np.bincount(3 * i + j, minlength=9).reshape(3, 3).tolist(),
        "same_cut": int(now.sum()),
        "same_cut_both": int(np.count_nonzero((i == 2) & now)),
    }


def bounds(t, n, k):
    """Sharp bounds allowing separate arbitrary tie-breaking in each engine."""
    require(
        len(t) == 3
        and all(len(row) == 3 for row in t)
        and all(type(v) is int and v >= 0 for row in t for v in row)
        and sum(map(sum, t)) == n,
        "screening counts",
    )
    a = sum(t[2])
    b = sum(row[2] for row in t)
    ra, rb = k - a, k - b
    require(
        0 <= ra <= sum(t[1]) and 0 <= rb <= sum(row[1] for row in t),
        "inconsistent cut",
    )
    # First fill ties in A with the strict choices of B, and conversely.
    # The remaining quota can overlap at most once per common tie.
    u, v = min(ra, t[1][2]), min(rb, t[2][1])
    largest = t[2][2] + u + v + min(ra - u, rb - v, t[1][1])
    # For minimum overlap, fill from outside the other set, then use
    # disjoint common ties until the intersection is forced.
    x, y = max(0, ra - t[1][0]), max(0, rb - t[0][1])
    smallest = t[2][2] + max(0, x + y - t[1][1])
    require(0 <= smallest <= largest <= k, "inconsistent extrema")
    return {"min_replaced": k - largest, "max_replaced": k - smallest}


def validate_cut(row, a, b):
    t = row["table"]
    require(
        set(row)
        == {"table", "same_cut", "same_cut_both", "min_replaced", "max_replaced"},
        "keys",
    )
    for key, val in bounds(t, TOTAL, K).items():
        require(row[key] == val, "wrong replacement bound")
    old, new = sum(t[2]), sum(v[2] for v in t)
    same, both = row["same_cut"], row["same_cut_both"]
    require(
        type(same) is int
        and type(both) is int
        and 0 <= both <= min(old, same)
        and same - both <= TOTAL - old,
        "same cutoff",
    )
    require(sum(t[1]) > K - old and sum(v[1] for v in t) > K - new, "empty ties")
    if a == b:
        require(same == new and both == t[2][2], "equal cutoffs")
    elif a < b:
        require(
            same >= new + sum(v[1] for v in t)
            and both >= t[2][1] + t[2][2]
            and same - both >= sum(sum(r[1:]) for r in t[:2]),
            "less restrictive cutoff",
        )
    else:
        require(
            same <= new and both <= t[2][2] and same - both <= new - t[2][2],
            "more restrictive cutoff",
        )


def compute(x, y, dist):
    u, v = ranks(x), ranks(y)
    aa, ab, bb = int(u @ u), int(u @ v), int(v @ v)
    result = {"aa": aa, "ab": ab, "bb": bb, "spearman": correlation(aa, ab, bb, TOTAL)}
    for cut, sign in (("p5", -1), ("p95", 1)):
        a, b = (round(float(dist[f"{cut}_{s}"]) * SCALE) for s in "ab")
        out = screening(x, y, a, b, sign)
        out.update(bounds(out["table"], TOTAL, K))
        result[cut] = out
    return result


def together(diffs):
    return {
        "columns": list(GROUP),
        "histogram": np.bincount(diffs.sum(axis=1), minlength=len(GROUP) + 1).tolist(),
        "joint": (diffs.T @ diffs).tolist(),
    }


def check_joint(g, totals):
    m = len(GROUP)
    h, z = g["histogram"], g["joint"]
    require(
        g["columns"] == list(GROUP)
        and len(h) == m + 1
        and len(z) == m
        and all(len(row) == m for row in z)
        and all(type(x) is int and x >= 0 for x in h)
        and sum(h) == TOTAL,
        "shape",
    )
    for i, key in enumerate(GROUP):
        require(z[i][i] == int(totals[key]["changes"]), "marginal")
        for j in range(m):
            require(
                type(z[i][j]) is int
                and z[i][j] == z[j][i]
                and h[-1] <= z[i][j] <= min(z[i][i], z[j][j])
                and z[i][i] + z[j][j] - z[i][j] <= TOTAL - h[0],
                "intersection",
            )
    require(
        sum(map(sum, z)) == sum(i * i * c for i, c in enumerate(h))
        and sum(row[i] for i, row in enumerate(z))
        == sum(i * c for i, c in enumerate(h)),
        "moments of count",
    )


def verify(data, dist):
    require(data["n"] == TOTAL and data["k"] == K, "size")
    rows = data["metrics"]
    require(set(rows) == set(dist) == set(COLUMNS), "columns")
    check_joint(data["morphology"], dist)
    for field, row in rows.items():
        d = dist[field]
        aa, ab, bb = (row[k] for k in ("aa", "ab", "bb"))
        require(row["spearman"] == correlation(aa, ab, bb, TOTAL), "correlation")
        require(
            (aa == 0) == (float(d["sd_a"]) == 0)
            and (bb == 0) == (float(d["sd_b"]) == 0),
            "constant",
        )
        for cut, sign in (("p5", -1), ("p95", 1)):
            validate_cut(row[cut], *(sign * float(d[f"{cut}_{s}"]) for s in "ab"))
            t = row[cut]["table"]
            n = int(d["changes"])
            require(
                row[cut]["min_replaced"] <= n
                and sum(t[2]) - row[cut]["same_cut_both"]
                <= int(d["decreases" if sign > 0 else "increases"])
                and row[cut]["same_cut"] - row[cut]["same_cut_both"]
                <= int(d["increases" if sign > 0 else "decreases"]),
                "turnover vs changes",
            )
            if n == 0:
                require(
                    aa == ab == bb and sum(t[i][i] for i in range(3)) == TOTAL,
                    "unchanged",
                )
    print("verified", TOTAL, len(rows), "metrics,", 2 * len(rows), "tails, quota", K)


def by_domain(field, x, y, d, members):
    for cut, sign in (("p5", -1), ("p95", 1)):
        a, b = (sign * round(float(d[f"{cut}_{s}"]) * SCALE) for s in "ab")
        u, v = sign * x, sign * y
        old, same, new = u > a, v > a, v > b
        masks = [old, same, old & same, new, old & new, u == a, v == b]
        for (level, name), ids in sorted(members.items()):
            yield {
                "level": level,
                "name": name,
                "n": len(ids),
                "metric": field,
                "tail": cut,
                **dict(
                    zip(
                        OUTCOMES,
                        (int(np.count_nonzero(mask[ids])) for mask in masks),
                        strict=True,
                    )
                ),
            }


OUTCOMES = (
    "old",
    "same_cut",
    "same_cut_both",
    "recalibrated",
    "recalibrated_both",
    "ties_old",
    "ties_recalibrated",
)


def check_domains(records, data, domains, dist):
    lookup = {(r["level"], r["name"], r["metric"]): r for r in domains}
    needed = {(*key, tail) for key in lookup for tail in ("p5", "p95")}
    totals = {}
    for r in records:
        key = r["level"], r["name"], r["metric"]
        cut = r["tail"]
        needed.remove((*key, cut))
        parent = lookup[key]
        n = int(r["n"])
        require(n == int(parent["n"]), "group size")
        old, same, both, new, overlap, ta, tb = counts = [
            int(r[name]) for name in OUTCOMES
        ]
        require(0 <= ta <= n - old and 0 <= tb <= n - new, "group ties")
        for x, y in [(same, both), (new, overlap)]:
            require(0 <= y <= min(old, x) and old + x - y <= n, "overlap")
        sign = 1 if cut == "p95" else -1
        require(
            old - both <= int(parent["decreases" if sign > 0 else "increases"])
            and same - both <= int(parent["increases" if sign > 0 else "decreases"]),
            "direction",
        )
        a, b = (sign * float(dist[key[2]][f"{cut}_{side}"]) for side in "ab")
        require(
            (a != b or (new, overlap) == (same, both))
            and (
                (a <= b and both >= overlap and same - both >= new - overlap)
                or (a >= b and both <= overlap and same - both <= new - overlap)
            ),
            "nested cutoffs",
        )
        require(a >= b or new + tb <= same, "ties outside old cutoff")
        sums = totals.setdefault((key[0], key[2], cut), [0] * (len(OUTCOMES) + 1))
        for i, val in enumerate([n, *counts]):
            sums[i] += val
    require(not needed, "incomplete domain table")
    for (level, field, cut), sums in totals.items():
        out = data["metrics"][field][cut]
        t = out["table"]
        whole = [
            TOTAL,
            sum(t[2]),
            out["same_cut"],
            out["same_cut_both"],
            sum(v[2] for v in t),
            t[2][2],
            sum(t[1]),
            sum(v[1] for v in t),
        ]
        residual = 414 if level == "genre" else 0
        require(
            whole[0] - sums[0] == residual
            and all(0 <= x - y <= residual for x, y in zip(whole, sums, strict=True)),
            "group totals",
        )
    print("verified", len(records), "domain rows")


def calculate(args, dist):
    q = [np.empty((len(COLUMNS), TOTAL), np.int64) for _ in range(2)]
    expected = publication_keys()
    groups = {k: [] for k in expected}
    pos = 0
    for k, rows, paths in sealed_data(args):
        ids = [row["uid"] for row in rows]
        for buf, path in zip(q, paths, strict=True):
            buf[:, pos : pos + len(rows)] = matrix(path, ids)
        for i, r in enumerate(rows, pos):
            for level in LEVELS:
                name = str(k) if level == "band" else r[level]
                if (level, name) in groups:
                    groups[level, name].append(i)
        pos += len(rows)
    require(pos == TOTAL, "missing data")
    require({k: len(ids) for k, ids in groups.items()} == expected, "domain membership")
    members = {k: np.asarray(ids) for k, ids in groups.items()}
    records = []
    m = np.empty((TOTAL, len(GROUP)), np.int64)
    results = {}
    for field, x, y in zip(COLUMNS, *q, strict=True):
        d = dist[field]
        require(
            int((x != y).sum()) == int(d["changes"])
            and int(x.sum()) == int(d["sum_a"])
            and int(y.sum()) == int(d["sum_b"]),
            "wrong outputs",
        )
        results[field] = compute(x, y, d)
        records.extend(by_domain(field, x, y, d, members))
        if field in GROUP:
            m[:, GROUP.index(field)] = x != y
    return {"n": TOTAL, "k": K, "metrics": results, "morphology": together(m)}, records


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    for action in ("published", "calculate"):
        cmd = sub.add_parser(action)
        if action == "calculate":
            for arg in (
                "frame",
                "first",
                "extended",
                "long",
                "short",
                "support",
                "tail",
            ):
                cmd.add_argument(arg, type=Path)
        cmd.add_argument("folder", type=Path)
    args = p.parse_args()
    distributions = {r["metric"]: r for r in read(args.folder / DISTRIBUTIONS)}
    target = args.folder / FILE
    domains = read(args.folder / GROUPS)
    table = args.folder / DOMAINS
    if args.action == "calculate":
        screen, records = calculate(args, distributions)
        verify(screen, distributions)
        check_domains(records, screen, domains, distributions)
        save(target, screen)
        with table.open("x", newline="") as f:
            f.write(render(records))
    data = loads(target)
    verify(data, distributions)
    check_domains(read(table), data, domains, distributions)
