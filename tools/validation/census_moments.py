"""Distributions and domain totals in the common set of 135 measured columns."""

import argparse
import csv
import hashlib
import json
import math
import os
from collections import Counter
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from census_incidence import TOTAL, render
from census_recovery import endpoint
from extend_census import population
from group_means import SCALE
from lx_census import save
from panel import REPORTS, require, sha
from short_texts import profiles
from survey import QUANTILES
from tail_columns import COLUMNS, REVISIONS

LEVELS = ("band", "genre", "source")
CUTS = (213, 2888, 90896)
DISTRIBUTIONS = "census-distributions.csv"
GROUPS = "census-domain-counts.csv"
HISTOGRAMS = "census-documents.json"
MEASURES = ("changes", "increases", "decreases", "sum_a", "sum_b", "sum_absolute_delta")


def loads(p):
    return json.loads(p.read_text())


def read(p):
    with p.open() as stream:
        return list(csv.DictReader(stream))


def publication_keys():
    return {
        (r["level"], r[r["level"]]): int(r["N"])
        for r in read(REPORTS / "carolina/groups.csv")
        if r["profile"] == "core" and r["level"] in LEVELS and int(r["n"]) >= 5
    }


def sealed_data(a):
    """Bind the selected Parquets to the preceding studies' receipts."""
    first, third, last = map(loads, (a.short, a.support, a.tail))
    rows = population(a.frame)
    groups = [[] for _ in range(4)]
    for row in rows:
        k = sum(row["length"] > c for c in CUTS)
        groups[k].append(row)
    require([len(g) for g in groups] == [145690, 145677, 141255, 4370], "band sizes")
    for i, (data, base, parts) in enumerate(
        [
            (first, a.first, [("band-0-", 0), ("band-1-", 1)]),
            (third, a.extended, [("third-", 2), ("extra-", None)]),
            (last, a.long / "text", [("long-", 3)]),
        ]
    ):
        index = base / "inputs.json"
        require(sha(index) == data["inputs"], "input inventory changed")
        files = loads(index)["parts"]
        seen = set()
        receipts = hashlib.sha256()
        for prefix, k in parts:
            pos = 0
            for src in sorted(base.glob(prefix + "*.parquet")):
                require(src.name in files and src.name not in seen, "wrong file")
                seen.add(src.name)
                digest = files[src.name][0] if k == 3 else files[src.name]
                outputs = []
                for side in ("A", "B"):
                    for profile in profiles(k) if k is not None else ("full",):
                        output = (
                            a.long / "results" / (src.stem + "-" + side + ".parquet")
                            if k == 3
                            else endpoint(base / src.stem, side, profile)
                        )
                        entry = output.with_suffix(".json")
                        receipts.update(bytes.fromhex(sha(entry)))
                        if profile != "core":
                            continue
                        stamp = loads(entry)
                        require(
                            stamp["source"] == digest
                            and stamp["revision"] == REVISIONS[side]
                            and stamp["output"] == sha(output),
                            "wrong columns or inputs",
                        )
                        outputs.append(output)
                if k is None:
                    continue
                require(len(outputs) == 2, "unpaired")
                n = pq.read_metadata(outputs[0]).num_rows
                yield k, groups[k][pos : pos + n], outputs
                pos += n
            if k is not None:
                require(pos == len(groups[k]), "missing rows")
        require(
            set(files) == seen and receipts.hexdigest() == data["receipts"],
            "receipt sequence changed",
        )


def matrix(src, ids):
    t = pq.read_table(src, columns=["document_id", *COLUMNS])
    require(t[0].to_pylist() == ids, "different order")
    x = np.array([t[k].to_numpy() for k in COLUMNS])
    require(np.isfinite(x).all(), "missing value requires separate treatment")
    require(np.abs(x).max() < 1e9, "unexpected magnitude")
    q = np.rint(x * SCALE).astype(np.int64)
    require(np.array_equal(x, q / SCALE), "off grid")
    return q


def integer_sum(q):
    if int(np.abs(q).max()) * len(q) > np.iinfo(np.int64).max:
        return sum(q.tolist())
    return int(q.sum())


def totals(x, y):
    delta = y - x
    more = int(np.count_nonzero(delta > 0))
    less = int(np.count_nonzero(delta < 0))
    return [
        more + less,
        more,
        less,
        integer_sum(x),
        integer_sum(y),
        integer_sum(abs(delta)),
    ]


def average(sums, n):
    change, _, _, left, right, absolute = sums
    return {
        "rate": change / n,
        "mean_a": left / (n * SCALE),
        "mean_b": right / (n * SCALE),
        "mean_delta": (right - left) / (n * SCALE),
        "mean_absolute_delta": absolute / (n * SCALE),
    }


def sd(n, total, squares):
    # Python integers, including the square of the sum.
    return math.sqrt(n * squares - total * total) / (n * SCALE)


def moments(x, label, total):
    n = len(x)
    squares = sum(z * z for z in x.tolist())
    indices = [(q * n - 1) // 100 for q in QUANTILES]
    values = np.partition(x, indices)
    return {
        "squares_" + label: squares,
        "sd_" + label: sd(n, total, squares),
        **{
            f"p{q}_{label}": int(values[i]) / SCALE
            for q, i in zip(QUANTILES, indices, strict=True)
        },
    }


def frequency(level, name, diffs):
    histogram = Counter(map(int, diffs))
    return {
        "level": level,
        "name": name,
        "n": len(diffs),
        "histogram": {str(k): v for k, v in sorted(histogram.items())},
    }


def recalculate(a):
    matrices = [np.empty((len(COLUMNS), TOTAL), np.int64) for _ in range(2)]
    expected = publication_keys()
    members = {k: [] for k in expected}
    pos = 0
    for k, rows, outputs in sealed_data(a):
        ids = [row["uid"] for row in rows]
        for dest, path in zip(matrices, outputs, strict=True):
            dest[:, pos : pos + len(rows)] = matrix(path, ids)
        for i, r in enumerate(rows, pos):
            for level in LEVELS:
                name = str(k) if level == "band" else r[level]
                if (level, name) in members:
                    members[level, name].append(i)
        pos += len(rows)
    require(
        pos == TOTAL and expected == {k: len(s) for k, s in members.items()},
        "wrong support",
    )
    print("verified", TOTAL, len(COLUMNS), flush=True)
    x, y = matrices
    diffs = (x != y).sum(0)
    hist = [frequency("all", "", diffs)]
    distributions = []
    domains = []
    for key, left, right in zip(COLUMNS, x, y, strict=True):
        sums = totals(left, right)
        distributions.append(
            {
                "metric": key,
                "n": TOTAL,
                **dict(zip(MEASURES, sums, strict=True)),
                **average(sums, TOTAL),
                **moments(left, "a", sums[3]),
                **moments(right, "b", sums[4]),
            }
        )
    for (level, name), indices in sorted(members.items()):
        ids = np.asarray(indices)
        hist.append(frequency(level, name, diffs[ids]))
        for key, left, right in zip(COLUMNS, x, y, strict=True):
            sums = totals(left[ids], right[ids])
            domains.append(
                {
                    "level": level,
                    "name": name,
                    "metric": key,
                    "n": len(ids),
                    **dict(zip(MEASURES, sums, strict=True)),
                    **average(sums, len(ids)),
                }
            )
    return hist, distributions, domains


def check_counts(row, n):
    require(int(row["n"]) == n, "size")
    x = [int(row[k]) for k in MEASURES]
    changes, up, down, left, right, total = x
    require(up + down == changes and min(up, down) >= 0 and changes <= n, "direction")
    require(
        total >= abs(left - right)
        and (total + right - left) % 2 == 0
        and (total + right - left) // 2 >= up
        and (total + left - right) // 2 >= down
        and bool(changes) == bool(total),
        "magnitudes",
    )
    for k, value in average(x, n).items():
        require(float(row[k]) == value, "different mean")
    return x


def check_histogram(row, n, counts):
    hist = row["histogram"]
    require(
        row["n"] == n
        and all(
            str(int(k)) == k
            and 0 <= int(k) <= len(COLUMNS)
            and type(v) is int
            and v > 0
            for k, v in hist.items()
        ),
        "histogram",
    )
    require(
        sum(hist.values()) == n
        and sum(int(k) * v for k, v in hist.items()) == sum(counts)
        and max(counts) <= n - hist.get("0", 0),
        "counts per document",
    )


def verify(hist, dist, groups, incidence):
    expected = publication_keys()
    require(
        len(expected) == 43
        and len(hist) == 44
        and len(dist) == len(COLUMNS)
        and len(groups) == len(COLUMNS) * len(expected),
        "coverage",
    )
    freq = {(x["level"], x["name"]): x for x in hist}
    require(set(freq) == set(expected) | {("all", "")}, "missing groups")
    by_group = {(x["level"], x["name"], x["metric"]): x for x in groups}
    require(
        set(by_group) == {(*g, m) for g in expected for m in COLUMNS}, "group metrics"
    )
    raw = {k: [] for k in expected}
    for row, summary, name in zip(dist, incidence, COLUMNS, strict=True):
        require(
            row["metric"] == summary["metric"] == name
            and int(summary["numeric"]) == TOTAL,
            "metrics",
        )
        z = check_counts(row, TOTAL)
        require(z[:3] == [int(summary[k]) for k in MEASURES[:3]], "different counts")
        for tag, total in zip("ab", z[3:5], strict=True):
            values = [float(row[f"p{q}_{tag}"]) for q in QUANTILES]
            square = int(row["squares_" + tag])
            require(
                math.isfinite(sum(values))
                and values == sorted(values)
                and TOTAL * square >= total**2
                and float(row["sd_" + tag]) == sd(TOTAL, total, square),
                "moments",
            )
        for key, n in expected.items():
            x = check_counts(by_group[(*key, name)], n)
            raw[key].append(x[0])
            if key[0] == "band":
                require(x[0] == int(summary["band_" + key[1]]), "wrong band")
        for axis in ("band", "source", "genre"):
            keys = [k for k in expected if k[0] == axis]
            size = sum(expected[k] for k in keys)
            margins = [
                sum(int(by_group[(*k, name)][field]) for k in keys)
                for field in MEASURES
            ]
            if axis != "genre":
                require(size == TOTAL and margins == z, "inconsistent marginal totals")
            else:
                require(
                    size == 436578
                    and all(0 <= z[i] - margins[i] <= TOTAL - size for i in range(3))
                    and z[5] >= margins[5],
                    "inconsistent genre subset",
                )
    for key, n in expected.items():
        check_histogram(freq[key], n, raw[key])
    all_docs = freq["all", ""]
    check_histogram(all_docs, TOTAL, [int(row["changes"]) for row in dist])
    for axis in ("band", "source"):
        overall = Counter()
        for key in expected:
            if key[0] == axis:
                overall.update(freq[key]["histogram"])
        require(overall == all_docs["histogram"], "different totals by domain")
    print(
        "common columns",
        len(dist),
        "domains",
        len(expected),
        "unchanged",
        all_docs["histogram"].get("0", 0),
    )


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    for action in ("calculate", "published"):
        cmd = sub.add_parser(action)
        if action == "calculate":
            for k in ("frame", "first", "extended", "long", "short", "support", "tail"):
                cmd.add_argument(k, type=Path)
        cmd.add_argument("folder", type=Path)
    args = cli.parse_args()
    out = args.folder
    rows = read(out / "census-incidence.csv")
    if args.action == "calculate":
        h, ds, gs = recalculate(args)
        verify(h, ds, gs, rows)
        save(out / HISTOGRAMS, h)
        for path, items in [(out / DISTRIBUTIONS, ds), (out / GROUPS, gs)]:
            with path.open("x", newline="") as f:
                f.write(render(items))
    verify(loads(out / HISTOGRAMS), read(out / DISTRIBUTIONS), read(out / GROUPS), rows)
