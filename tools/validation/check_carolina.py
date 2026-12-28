"""Reconcile public Carolina tables without corpus files or an engine build."""

import argparse
import csv
import math
from collections import Counter, defaultdict
from pathlib import Path


def read(path, name):
    with (path / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or any(None in r or None in r.values() for r in rows):
        raise ValueError(f"missing data or ragged rows in {name}")
    return rows


def equal(where, actual, expected):
    # Only for sums and ratios recomputed from rounded CSV aggregates.
    # The underlying publication comparisons use exact five-place values.
    if isinstance(expected, float) and math.isclose(
        actual, expected, rel_tol=1e-11, abs_tol=1e-11
    ):
        return
    if actual != expected:
        raise ValueError(f"{where}: {actual!r} != {expected!r}")


def index(rows, *keys):
    data = {}
    for r in rows:
        key = tuple(r[k] for k in keys) if len(keys) > 1 else r[keys[0]]
        if key in data:
            raise ValueError(f"duplicate {key}")
        data[key] = r
    return data


def total(rows, key):
    return sum(int(r[key]) for r in rows)


def ranks(path, file, denominators):
    rows = index(read(path, file), "metric", "pair")
    equal(file, rows.keys(), denominators.keys())
    labels = ("steady", "reversed", "split", "joined", "tied")
    for key, r in rows.items():
        n = denominators[key]
        equal(key, int(r["n_documents"]), n)
        equal(key, int(r["n_pairs"]), math.comb(n, 2))
        equal(key, sum(int(r["n_" + k]) for k in labels), math.comb(n, 2))
        equal(key, sum(float(r[k]) for k in labels), 1.0)
        strict = float(r["steady"]) + float(r["reversed"])
        if strict:
            equal(key, float(r["reversed_if_strict"]), float(r["reversed"]) / strict)


def native(path):
    metrics = index(read(path, "metrics"), "metric")
    ab = index(read(path, "ab"), "metric")
    equal("metrics", len(metrics), 152)
    equal("AB", ab.keys(), metrics.keys())
    equal("core", total(metrics.values(), "in_core"), 145)
    for key, r in metrics.items():
        equal(key, int(r["n"]), 1200)
        equal(
            key,
            int(r["n_changed"]),
            int(r["n_numeric_changed"]) + int(r["n_state_change_without_pair"]),
        )
        d = ab[key]
        equal(key, int(r["n_pair"]), int(d["n"]))
        equal(key, int(r["n_numeric_changed"]), int(d["n_up"]) + int(d["n_down"]))
        equal(
            key,
            float(d["after_mean"]) - float(d["before_mean"]),
            float(d["delta_mean"]),
        )
        equal(key, 1.0 - float(d["delta_zero"]), float(d["up"]) + float(d["down"]))
    ranks(
        path, "ordering-ab", {(k, "AB"): int(r["n_pair"]) for k, r in metrics.items()}
    )
    families = index(read(path, "families"), "profile", "family")
    for profile in ("core", "full"):
        selected = [
            r for r in metrics.values() if profile == "full" or int(r["in_core"])
        ]
        for family in {"ALL"} | {r["family"] for r in selected}:
            members = [r for r in selected if family == "ALL" or r["family"] == family]
            key = profile, family
            row = families[key]
            equal(key, int(row["columns"]), len(members))
            equal(key, int(row["n_cell_changes"]), total(members, "n_changed"))
            equal(
                key,
                float(row["changed_per_doc_mean"]),
                sum(float(r["changed_mean"]) for r in members),
            )
    return metrics


def domains(path, metrics):
    # Corpus estimates must be recoverable from each exhaustive partition.
    data = defaultdict(list)
    keys = ("level", "genre", "source", "band")
    groups = index(read(path, "groups"), *keys, "profile")
    rows = index(read(path, "group-metrics"), *keys, "metric")
    equal("domain count", len(groups), 170)
    equal("domain metrics", len(rows), 85 * len(metrics))
    for key, group in groups.items():
        profile = key[-1]
        weighted = 0.0
        for name, r in metrics.items():
            row = rows[(*key[:-1], name)]
            equal(key, (row["n"], row["N"]), (group["n"], group["N"]))
            if profile == "full":
                data[key[0], name].append(row)
            if profile == "full" or int(r["in_core"]):
                weighted += float(row["proportion"])
        equal(key, weighted, float(group["count_mean"]))
    for level, n, mass in (
        ("band", 1200, 436992),
        ("source", 1200, 436992),
        ("genre", 1122, 436578),
        ("genre_source", 1113, 436354),
        ("stratum", 986, 424536),
    ):
        for name, r in metrics.items():
            group = data[level, name]
            equal((level, name), total(group, "n"), n)
            equal((level, name), total(group, "N"), mass)
            if n < 1200:
                continue
            equal((level, name), total(group, "n_changed"), int(r["n_changed"]))
            expanded = sum(int(g["N"]) * float(g["proportion"]) for g in group)
            equal((level, name), expanded / 436992, float(r["changed_mean"]))


def attribution(path, metrics):
    folder = path / "issues"
    issues = index(read(folder, "issues"), "issue")
    equal("computational issues", set(issues), set(map(str, range(1, 32))))
    cells, paths, events = Counter(), Counter(), defaultdict(Counter)
    for r in read(folder, "sequences"):
        steps = r["sequence"].split(">")
        equal(steps, len(set(steps)), len(steps))
        n = int(r["cells"])
        changed = r["changed"] == "True"
        paths[len(steps), r["changed"]] += n
        if changed:
            cells[r["metric"]] += n
        label = (
            "cancelled"
            if not changed
            else "exclusive_final"
            if len(steps) == 1
            else "shared_final"
        )
        for issue in steps:
            events[issue, r["metric"]][label] += n
    equal(
        "cell counts",
        cells,
        Counter({k: int(r["n_changed"]) for k, r in metrics.items()}),
    )
    equal(
        "paths",
        dict(paths),
        {
            (int(r["steps"]), r["changed"]): int(r["cells"])
            for r in read(folder, "paths")
        },
    )
    transitions = index(read(folder, "transitions"), "issue", "metric")
    equal("transitions", transitions.keys(), events.keys())
    for key, r in transitions.items():
        equal(key, int(r["events"]), sum(events[key].values()))
        for col in ("exclusive_final", "shared_final", "cancelled"):
            equal(key, int(r[col]), events[key][col])
    for name, r in issues.items():
        group = [t for (i, k), t in transitions.items() if i == name]
        equal(name, int(r["columns"]), len(group))
        for col in (
            "events",
            "exclusive_final",
            "shared_final",
            "cancelled",
            "numeric",
        ):
            equal(name, int(r[col]), total(group, col))
    return issues


def difference(key, x, y, delta):
    # Each number was independently rounded once from an exact fraction.
    # Subtracting two large means may lose digits in a small difference.
    residual = abs(math.fsum((x, -y, -delta)))
    if 2 * residual > math.fsum(map(math.ulp, (x, y, delta))):
        raise ValueError(f"{key}: inconsistent difference {x} - {y} vs {delta}")


def contrasts(path, metrics):
    keys = ("axis", "held", "a", "b", "support")
    comparisons = index(read(path, "group-means"), *keys, "metric")
    previous = index(read(path, "contrasts"), *keys, "outcome")
    effects = defaultdict(list)
    for row in read(path, "group-contributions"):
        k = tuple(row[field] for field in (*keys, "metric"))
        if k not in comparisons:
            raise ValueError(f"orphan contribution {k}")
        effects[k].append(float(row["contribution"]))
    equal(
        "matched contrasts",
        comparisons.keys(),
        {k for k in previous if k[-1] in metrics},
    )
    for key, row in comparisons.items():
        for version in "abr":
            difference(
                key,
                float(row[version + "_right"]),
                float(row[version + "_left"]),
                float(row[version + "_diff"]),
            )
        for pair in ("ba", "br", "ar"):
            x, y = (float(row[c + "_diff"]) for c in pair)
            difference(key, x, y, float(row[pair + "_diff"]))
        for pair in ("ab", "br", "ar"):
            x, y = (float(row[c + "_diff"]) for c in pair)
            if x and y:
                status = "reversed" if x * y < 0 else "preserved"
            else:
                status = "joined" if x else "split" if y else "tie"
            equal(key, row[pair + "_order"], status)
        prior = previous[key]
        equal(key, math.fsum(effects[key]), float(row["ba_diff"]))
        equal(
            key,
            float(prior["b_delta"]) - float(prior["a_delta"]),
            float(row["ba_diff"]),
        )


def reference(folder, scopes, metrics, issues):
    rows = index(read(folder, "agreement"), "level", "name")
    equal("agreement", len(rows), len(metrics) + 2)
    equal("issue scopes", scopes.keys(), issues.keys())
    steps = ("14", "15", "19", "15+19")
    policy = ["policy_" + s for s in steps]
    for name, scope in scopes.items():
        for col in ("documents", "events", "p_mean"):
            equal(name, scope[col], issues[name][col])
        group = [rows["metric", k] for k in scope["metrics"].split()]
        equal(name, len(group), int(scope["n_columns"]))
        for col in (
            "cells",
            "all_valid",
            "all_valid_ar_equal",
            "all_valid_br_equal",
            "control_pair",
            "control_equal",
            "br_unexplained",
            *policy,
        ):
            equal((name, col), total(group, "n_" + col), int(scope[col]))
    denominators = {}
    distributions = index(read(folder, "distributions"), "metric", "pair")
    equal("distributions", len(distributions), 2 * len(metrics))
    for key in metrics:
        r = rows["metric", key]
        n = int(r["n_all_valid"])
        denominators[key, "AB"] = n
        for k in ("AR", "BR"):
            d = distributions[key, k]
            equal(key, int(d["n"]), n)
            equal(
                key,
                int(d["n_up"]) + int(d["n_down"]),
                n - int(r["n_all_valid_" + k.lower() + "_equal"]),
            )
            denominators[key, k] = n
        equal(key, int(r["n_control_equal"]), n)
        equal(key, int(r["n_br_unexplained"]), 0)
        equal(
            key,
            sum(int(r["n_" + p]) for p in policy),
            n - int(r["n_all_valid_br_equal"]),
        )
    ranks(folder, "ordering", denominators)
    gaps = read(folder, "reference-gaps")
    movement = index(read(folder, "transitions"), "profile", "group")
    for profile in ("core", "full"):
        records = [
            rows["metric", k]
            for k, r in metrics.items()
            if profile == "full" or int(r["in_core"])
        ]
        r = rows["profile", profile]
        for col in r:
            if col.startswith("n_") and not col.startswith("n_rate_"):
                equal((profile, col), total(records, col), int(r[col]))
        equal(
            profile,
            total((g for g in gaps if g["profile"] == profile), "cells"),
            int(r["n_cells"]) - int(r["n_r_valid"]),
        )
        m = movement[profile, "all"]
        for prefix in ("n_", "mass_"):
            both = float(m[prefix + "both"])
            for native, event in (("ar", "loss"), ("br", "gain")):
                equal(
                    profile,
                    both + float(m[prefix + event]),
                    float(r[prefix + "all_valid_" + native + "_equal"]),
                )
            for label in ("paired", "control_equal"):
                equal(profile, float(m[prefix + label]), float(r[prefix + "all_valid"]))
            for groups in [("inside", "outside"), ("no_step", "any_step")]:
                for col in (
                    "cells",
                    "paired",
                    "gain",
                    "loss",
                    "both",
                    "neither_same",
                    "neither_changed",
                ):
                    equal(
                        profile,
                        sum(float(movement[profile, k][prefix + col]) for k in groups),
                        float(m[prefix + col]),
                    )
            for step in steps:
                t = movement[profile, "step_" + step]
                equal(
                    profile,
                    float(t[prefix + "paired"])
                    - float(t[prefix + "both"])
                    - float(t[prefix + "gain"]),
                    float(r[prefix + "policy_" + step]),
                )
    for r in read(folder, "document-agreement"):
        equal(
            r["profile"],
            sum(int(r[k]) for k in ("complete_match", "known_difference", "undecided")),
            1200,
        )
    for r in read(folder, "limits"):
        a, b, c = (float(r[k]) for k in ("eligible", "paired", "equal"))
        for k, x in [("fraction", c / b), ("lower", c / a), ("upper", (a - b + c) / a)]:
            equal(k, float(r[k]), x)
    return rows["profile", "full"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "root",
        type=Path,
        nargs="?",
        default=Path(__file__).resolve().parents[2] / "reports/validation/carolina",
    )
    p.add_argument(
        "--with-reference",
        action="store_true",
        help="also check Python, control and issue scope tables",
    )
    args = p.parse_args()
    path = args.root
    metrics = native(path)
    domains(path, metrics)
    contrasts(path, metrics)
    issues = attribution(path, metrics)
    print(
        f"full: {total(metrics.values(), 'n_changed')} changes, "
        f"{total(issues.values(), 'events')} events"
    )
    if not args.with_reference:
        return
    r = reference(
        path / "python", index(read(path, "issue-scopes"), "issue"), metrics, issues
    )
    print(
        f"{r['n_all_valid']} triples, {r['n_all_valid_br_equal']} B=R, "
        f"{r['n_control_equal']} control=R"
    )


if __name__ == "__main__":
    main()
