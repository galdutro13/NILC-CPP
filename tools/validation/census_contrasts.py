"""Census of the original five contrasts, retaining their prespecified support.

Use all published core metrics in bands 0–2. Full is additional only where
both sides were observed. Never estimate a census mean from partial values.
"""

import argparse
import csv
import hashlib
import json
import os
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

import extend_census as extra
import numpy as np
import pyarrow.parquet as pq
import short_texts as short
from census_recovery import endpoint
from group_means import SCALE
from lx_census import save
from panel import CORE, FULL, REPORTS, REV, draw, native, require, sha, syntax

REPORT = REPORTS / "carolina"
KEYS = ("axis", "held", "a", "b", "support")
FULL_STRATA = extra.STRATA


def support(row):
    """Recover every paired stratum including any pooled pairs."""
    k, held, a, b, groups = (row[name] for name in KEYS)
    pairs = []
    for item in groups.split(";"):
        if k == "band":
            g, s = item.split("|")
            pairs.append(((g, s, int(a)), (g, s, int(b))))
        elif k == "source":
            pairs.append(((held, a, int(item)), (held, b, int(item))))
        elif k == "genre":
            pairs.append(((a, held, int(item)), (b, held, int(item))))
        else:
            raise ValueError("unknown contrast")
    return pairs


def fields(key):
    g, s, k = key
    require(k in {0, 1, 2}, "out of scope")
    return FULL if k == 0 or (k == 1 and (g, s) in FULL_STRATA) else CORE


def input_tables():
    with (REPORT / "group-means.csv").open() as f:
        sample = list(csv.DictReader(f))
    with (REPORT / "groups.csv").open() as f:
        sizes = {
            (r["genre"], r["source"], int(r["band"])): (int(r["N"]), int(r["n"]))
            for r in csv.DictReader(f)
            if r["level"] == "stratum" and r["profile"] == "core"
        }
    needed = {key for row in sample for pair in support(row) for key in pair}
    require(
        len({tuple(r[k] for k in (*KEYS, "metric")) for r in sample})
        == len(sample)
        == 760,
        "missing contrast",
    )
    return sample, {key: sizes[key] for key in needed}


def sum_scores(values, missing, mask):
    """Return integer sums on the five-place grid plus explicit invalid counts."""
    valid = ~missing & np.isfinite(values)
    data = np.where(valid, values, 0.0)
    scaled = np.rint(data * SCALE)
    require(
        (abs(scaled) <= np.iinfo(np.int64).max // max(len(data), 1)).all(),
        "overflow risk",
    )
    q = scaled.astype(np.int64)
    require(np.array_equal(q / SCALE, data), "not on publication grid")
    require(valid[mask].all(), "invalid sample value")
    return np.stack([q.sum(0), q[mask].sum(0), (~valid).sum(0)], axis=1)


def collect(a):
    first = json.loads(a.short_report.read_text())
    short.published_report(first)
    require(
        first["binaries"] == {REV["A"]: a.digest_a, short.FINAL: a.digest_b}
        and first["inputs"] == sha(a.short / "inputs.json"),
        "first two bands",
    )
    meta = extra.population(a.population)
    panel = draw(a.study / "data")
    sample, _, executables = native(a.study, panel)
    require(executables["A"] == a.digest_a, "wrong baseline")
    main = {r["uid"]: r for r in panel}
    _, sizes = input_tables()
    domains = {
        r["uid"]: (
            r["genre"],
            r["source"],
            int(r["length"] > 213) + int(r["length"] > 2888),
        )
        for r in meta
        if r["length"] <= 90896
    }
    require(len(domains) == 432622, "wrong eligible frame")
    third = short.counts(2)
    agg = {}
    extra_totals = Counter()
    seals = [hashlib.sha256() for _ in range(2)]
    # The two files use the same frame order, independently of batch boundaries.
    common = {
        (src, side, item): hashlib.sha256()
        for src in ("short", "extra")
        for side in "AB"
        for item in ("values", "missing")
    }

    def observe(k, data, receipts, folder):
        x, y = data["A"], data["B"]
        require(x.ids == y.ids and x.names == y.names, "unpaired")
        for d in receipts:
            seals[int(k not in (0, 1))].update(bytes.fromhex(d))
        if k in (1, "extra"):
            common_idx = [
                i for i, uid in enumerate(x.ids) if fields(domains[uid]) == FULL
            ]
            if k == "extra":
                require(len(common_idx) == len(x.ids), "unexpected extra case")
            for side, out in data.items():
                orig = out.subset(CORE)
                for attr in ("values", "missing"):
                    common["short" if k == 1 else "extra", side, attr].update(
                        getattr(orig, attr)[common_idx].tobytes()
                    )
        if k in (2, "extra"):
            indices = short.compare_sample(x, y, main, sample, 1 if k == "extra" else 2)
            if k == 2:
                third["empty_b"] += short.no_words(y)
                empty = np.zeros(len(x.ids), bool)
                short.accumulate(
                    third,
                    x,
                    y,
                    empty,
                    [{}] * len(x.ids),
                    indices,
                    [main[x.ids[i]]["weight"] for i in indices],
                )
            else:
                rows = pq.read_table(
                    folder / "B-full.parquet",
                    columns=[
                        "document_id",
                        "lx_omitted",
                        *sorted(short.LX),
                        "dep_distance",
                    ],
                ).to_pylist()
                invalid = syntax(rows, folder / "B-full.log")
                audit = pq.read_table(
                    endpoint(folder, "A", "full"), columns=["lx_omitted"]
                )[0]
                failed = audit.is_null().to_numpy()
                partial = audit.fill_null(0).to_numpy()
                for name in short.LX | {"dep_distance"}:
                    require(
                        np.array_equal(x.missing[:, x.names.index(name)], failed),
                        "wrong full status after replay",
                    )
                # Partial trees may have a finite value in A. They still
                # invalidate the affected means, not the entire document.
                if np.any(partial):
                    x.missing = x.missing.copy()
                    for name in short.LX:
                        x.missing[:, x.names.index(name)] |= partial > 0
                extra_totals.update(
                    n=len(x.ids),
                    sample=len(indices),
                    partial_a=int(np.count_nonzero(partial)),
                    failed_a=int(failed.sum()),
                    invalid_b=len(invalid),
                )
        look = defaultdict(list)
        for i, uid in enumerate(x.ids):
            key = domains[uid]
            if key in sizes and not (k == 1 and fields(key) == FULL):
                look[key].append(i)
        for key, idx in look.items():
            keys = fields(key)
            require(set(x.names) == set(keys), "unavailable columns")
            record = agg.setdefault(
                key,
                {
                    "key": list(key),
                    "N": 0,
                    "n": 0,
                    "totals": np.zeros((len(keys), 6), dtype=np.int64),
                },
            )
            mask = np.array([x.ids[i] in main for i in idx])
            record["N"] += len(idx)
            record["n"] += int(mask.sum())
            pos = np.ix_(idx, [x.names.index(m) for m in keys])
            counts = np.column_stack(
                [sum_scores(t.values[pos], t.missing[pos], mask) for t in (x, y)]
            )
            require((np.abs(counts) < 10**16).all(), "large sum")
            record["totals"] += counts

    batches = short.verified(a.short, a.population)
    builds = {
        "A": (a.exe_a, a.models_a, a.digest_a),
        "B": (a.exe_b, a.models_b, a.digest_b),
    }
    for k, src, data, receipts in short.check_instances(
        a.short, batches, builds, True, 1
    ):
        observe(k, data, receipts, a.short / src.stem)
    require(seals[0].hexdigest() == first["receipts"], "changed earlier census")
    for k, target in ((2, "third"), ("extra", "extra")):
        for src, data, receipts in extra.instances(a, meta, target):
            observe(k, data, receipts, a.work / src.stem)
    for side in "AB":
        for attr in ("values", "missing"):
            require(
                common["short", side, attr].digest()
                == common["extra", side, attr].digest(),
                "common metrics disagree",
            )
    require(set(sizes) == set(agg), "stratum missing")
    for key, record in agg.items():
        require((record["N"], record["n"]) == sizes[key], "wrong stratum sizes")
        record["totals"] = dict(
            zip(fields(key), record["totals"].tolist(), strict=True)
        )
    return {
        "binaries": first["binaries"],
        "earlier": sha(a.short_report),
        "inputs": sha(a.work / "inputs.json"),
        "receipts": seals[1].hexdigest(),
        "extra": dict(extra_totals),
        "third": short.checked_band(2, third, size=141255, upper=90896),
        "columns": ["A_sum", "A_sample", "A_invalid", "B_sum", "B_sample", "B_invalid"],
        "strata": [agg[k] for k in sorted(agg)],
    }


def order(left, right):
    if not left:
        return "split" if right else "tie"
    if not right:
        return "joined"
    return "reversed" if left * right < 0 else "preserved"


def weighted(records, pairs, metric, sample):
    """Use the same combined population on both sides even in the sample."""
    means = [[Fraction(), Fraction()], [Fraction(), Fraction()]]
    mass = 0
    for pair in pairs:
        w = sum(records[key]["N"] for key in pair)
        mass += w
        for side, key in enumerate(pair):
            row = records[key]
            totals = row["totals"][metric]
            if not sample and (totals[2] or totals[5]):
                return None
            n = row["n" if sample else "N"]
            for version in (0, 1):
                means[version][side] += Fraction(
                    w * totals[3 * version + int(sample)], SCALE * n
                )
    values = {}
    diffs = {}
    for v, (left, right) in zip("ab", means, strict=True):
        values[v + "_left"] = float(left / mass)
        values[v + "_right"] = float(right / mass)
        diffs[v] = (right - left) / mass
    diffs["ba"] = diffs["b"] - diffs["a"]
    values.update({k + "_diff": float(v) for k, v in diffs.items()})
    values["order"] = order(diffs["a"], diffs["b"])
    return values


def verify(data, earlier):
    sample, sizes = input_tables()
    first = json.loads(earlier.read_text())
    short.published_report(first)
    require(
        sha(earlier) == data["earlier"] and data["binaries"] == first["binaries"],
        "earlier study changed",
    )
    for k in ("inputs", "receipts"):
        require(len(data[k]) == 64 and len(bytes.fromhex(data[k])) == 32, "digest")
    band = data["third"]
    totals = {k: v for k, v in band.items() if k not in ("upper", "n")}
    totals["core"] = Counter({int(i): n for i, n in band["core"]["histogram"].items()})
    require(
        short.checked_band(2, totals, size=141255, upper=90896) == band, "third band"
    )
    require(
        data["columns"]
        == ["A_sum", "A_sample", "A_invalid", "B_sum", "B_sample", "B_invalid"],
        "wrong order",
    )
    records = {tuple(r["key"]): r for r in data["strata"]}
    require(
        len(data["strata"]) == len(records) and set(records) == set(sizes),
        "wrong strata",
    )
    for key, (N, n) in sizes.items():
        row = records[key]
        require(
            (row["N"], row["n"]) == (N, n) and set(row["totals"]) == set(fields(key)),
            "wrong stratum dimensions",
        )
        for values in row["totals"].values():
            require(
                len(values) == 6
                and all(type(x) is int for x in values)
                and all(0 <= values[i] <= N - n for i in (2, 5)),
                "invalid counts",
            )
    added = [r for key, r in records.items() if key[2] == 1 and fields(key) == FULL]
    require(
        sum(r["N"] for r in added) == data["extra"]["n"] == extra.COUNTS["extra"]
        and sum(r["n"] for r in added) == data["extra"]["sample"],
        "extra support",
    )
    # The pre-fix empty-tree exception voided all seven full-only results,
    # whereas partial LX analyses void six. Neither voids core.
    coverage = data["extra"]
    require(
        all(type(t) is int and 0 <= t <= coverage["n"] for t in coverage.values()),
        "invalid event counts",
    )
    for m in FULL:
        old = sum(r["totals"][m][2] for r in added)
        new = sum(r["totals"][m][5] for r in added)
        require(
            old
            == (coverage["failed_a"] if m not in CORE else 0)
            + (coverage["partial_a"] if m in short.LX else 0)
            and new == (coverage["invalid_b"] if m in short.LX else 0),
            "unexplained invalid score",
        )
    result = []
    for row in sample:
        pairs = support(row)
        entry = {k: row[k] for k in KEYS}
        entry.update(metric=row["metric"], sample_order=row["ab_order"])
        for j, k in enumerate(("a", "b")):
            entry["N_" + k] = sum(records[p[j]]["N"] for p in pairs)
            require(
                sum(records[p[j]]["n"] for p in pairs) == int(row["n_" + k]),
                "wrong side size",
            )
        m = row["metric"]
        if any(m not in fields(key) for pair in pairs for key in pair):
            entry["status"] = "not_covered"
        else:
            values = weighted(records, pairs, m, True)
            for k, v in values.items():
                require(
                    (v == row["ab_order"] if k == "order" else v == float(row[k])),
                    "sample contrast changed",
                )
            actual = weighted(records, pairs, m, False)
            if actual is None:
                entry["status"] = "incomplete"
            else:
                entry.update(status="complete", **actual)
        result.append(entry)
    require(len(result) == 760, "wrong number of rows")
    print(Counter(r["status"] for r in result))
    print(Counter((r["sample_order"], r.get("order", "missing")) for r in result))
    return result


def table(rows):
    import io

    stream = io.StringIO()
    keys = list(KEYS) + [
        "metric",
        "N_a",
        "N_b",
        "status",
        "sample_order",
        "order",
        "a_left",
        "a_right",
        "a_diff",
        "b_left",
        "b_right",
        "b_diff",
        "ba_diff",
    ]
    w = csv.DictWriter(stream, keys, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return stream.getvalue()


def cross_steps(records, steps):
    """Independently collected, unweighted LIWC totals must agree exactly."""
    by_source = {
        r["key"][1]: r
        for r in records
        if r["key"][0] == "PRODUCT_REVIEW_COM_W" and r["key"][2] == 0
    }
    require(set(by_source) == set(steps["sources"]), "source coverage")
    for i, source in enumerate(steps["sources"]):
        row = by_source[source]
        require(row["N"] == steps["N"][i], "different review populations")
        for j, metric in enumerate(steps["metrics"]):
            a, _, missing_a, b, _, missing_b = row["totals"][metric]
            require(
                not (missing_a or missing_b)
                and a == steps["sums"]["A"][i][j]
                and b == steps["sums"]["final"][i][j],
                "different LIWC totals in historical builds",
            )


def direct(folder, src):
    """Reconcile the public counts with the groups used to form the means."""
    from census_usp import FIELDS, GROUPS

    report = json.loads(src.read_text())
    original = {
        "ref": REV["R"],
        "db": short.DATABASE,
        "image": short.IMAGE,
        "oracle": sha(short.ORACLE),
    }

    def checked(stem):
        t = json.loads((folder / (stem + ".json")).read_text())
        require(
            t["reference"] == original and len(bytes.fromhex(t["receipts"])) == 32,
            "reference or receipts changed",
        )
        if stem != "soft-hyphen":
            require(t["support"] == sha(src), "support changed")
        return t

    lex = checked("census-usp")
    require(
        lex["sizes"] == GROUPS and set(lex["metrics"]) == set(GROUPS), "genre sizes"
    )
    before = after = 0
    for row in report["strata"]:
        if row["key"][1:] != [extra.USP, 1]:
            continue
        scores = lex["metrics"][row["key"][0]]
        require(set(scores) == set(FIELDS), "USP coverage")
        for name, counts in scores.items():
            a, _, invalid_a, b, _, invalid_b = row["totals"][name]
            c = Counter(counts)
            states = (
                "unchanged_equal",
                "gain",
                "loss",
                "neither",
                "unchanged_different",
            )
            require(
                not invalid_a
                and not invalid_b
                and {"sum_A", "sum_B", "sum_R"} <= set(c)
                and set(c) <= set(states) | {"sum_A", "sum_B", "sum_R"}
                and all(type(v) is int for v in c.values())
                and c["sum_A"] == a
                and c["sum_B"] == b
                and all(0 <= c[k] <= row["N"] for k in states)
                and sum(c[k] for k in states) == row["N"],
                "inconsistent USP counts",
            )
            if c["unchanged_equal"] + c["gain"] == row["N"]:
                require(c["sum_R"] == b, "different sums despite equality")
            if c["unchanged_equal"] + c["loss"] == row["N"]:
                require(c["sum_R"] == a, "different sums despite equality")
            before += c["unchanged_equal"] + c["loss"]
            after += c["unchanged_equal"] + c["gain"]

    lx = checked("census-lx")
    tally = lx["counts"]
    require(
        sorted(lx["metrics"]) == sorted(short.LX)
        and set(tally) == {"old_only", "new_only", "both", "aborted"},
        "wrong LX categories",
    )
    both = tally["both"]["n"]
    x = report["extra"]
    require(
        tally["old_only"]["n"] + both == x["partial_a"]
        and tally["new_only"]["n"] + both == x["invalid_b"]
        and tally["aborted"]["n"] == x["failed_a"]
        and lx["observations"] == sum(v["n"] for v in tally.values()),
        "LX coverage",
    )
    numeric = errors = 0
    for label, entry in tally.items():
        c = Counter(entry)
        require(
            all(type(v) is int and v >= 0 for v in c.values())
            and c["published"] + c["reference_error"] + c["unavailable"]
            == len(short.LX) * c["n"]
            and c["equal_after"] == c["equal_before"] + c["gained"] - c["lost"]
            and c["lost"] <= c["equal_before"]
            and c["reused"] <= c["n"]
            and c["equal_before"] + c["gained"] + c["neither"] == c["published"]
            and c["both_failed"]
            == (c["reference_error"] if label in ("both", "new_only") else 0),
            "wrong LX tally",
        )
        numeric += c["published"]
        errors += c["reference_error"]
    soft = checked("soft-hyphen")
    require(
        soft["binaries"] == report["binaries"]
        and soft["cases"] == 5
        and soft["equal"]
        == dict.fromkeys(short.LX | {"words", "sentences", "dep_distance"}, 5)
        and soft["historical"] == "LX tree has no leaves",
        "wrong soft hyphen control",
    )
    print(
        "USP", before, after, len(FIELDS) * sum(GROUPS.values()), "LX", numeric, errors
    )


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    collect_cli = sub.add_parser("check")
    extra.options(collect_cli)
    collect_cli.add_argument("short", type=Path)
    collect_cli.add_argument("study", type=Path)
    for parser in (collect_cli, sub.add_parser("published")):
        parser.add_argument("short_report", type=Path)
        parser.add_argument("report", type=Path)
        parser.add_argument("table", type=Path)
        parser.add_argument("--steps", type=Path)
        parser.add_argument("--direct", type=Path)
    a = cli.parse_args()
    data = collect(a) if a.action == "check" else json.loads(a.report.read_text())
    rows = verify(data, a.short_report)
    if a.steps:
        import short_stages

        steps = json.loads(a.steps.read_text())
        short_stages.verify(steps, a.short_report)
        cross_steps(data["strata"], steps)
    if a.action == "check":
        save(a.report, data)
        with a.table.open("x", newline="") as out:
            out.write(table(rows))
    else:
        require(table(rows) == a.table.read_text(), "different contrasts")
    if a.direct:
        direct(a.direct, a.report)


if __name__ == "__main__":
    main()
