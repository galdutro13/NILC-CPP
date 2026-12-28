"""Reconcile stage events and final agreement in overlapping issue scopes.

Use only the public tables. Compare A, B and R in the same valid cells.
Never interpret a final difference from R as a causal effect of one stage.
"""

import argparse
import math
from pathlib import Path

from impact import write
from panel import FREQUENCY, FULL, MORPH, require
from tables import index, load
from trajectory import ALLOWED


def scopes():
    lookup = {int(k): v for k, v in ALLOWED.items() if k.isdigit()}
    for pair in ("5+6", "25+26", "27+28"):
        lookup.update(dict.fromkeys(map(int, pair.split("+")), ALLOWED[pair]))
    lookup[5] = {k for k in MORPH if k.startswith("content_word_")}
    # #14 preserved A by construction. Its two columns still need a
    # comparison with the alternative rule for ambiguous frequencies in R.
    lookup[14] = FREQUENCY
    require(set(lookup) == set(range(1, 32)), "issue inventory")
    require(
        all(cols and cols <= set(FULL) for cols in lookup.values()), "unknown column"
    )
    return lookup


def compare(root):
    agreement = load(root / "python", "agreement")
    metrics = index([r for r in agreement if r["level"] == "metric"], "name")
    require(set(metrics) == set(FULL), "metric inventory")
    stages = index(load(root / "issues", "issues"), "issue")
    events = load(root / "issues", "transitions")
    columns = scopes()
    require(set(map(int, stages)) == set(columns), "stages")
    for row in events:
        require(row["metric"] in columns[int(row["issue"])], "event outside scope")
    output = []
    for issue, names in sorted(columns.items()):
        stage = stages[str(issue)]
        selected = [r for r in events if r["issue"] == str(issue)]
        require(
            len(selected)
            == len({r["metric"] for r in selected})
            == int(stage["columns"]),
            "stage columns",
        )
        require(
            sum(int(r["events"]) for r in selected) == int(stage["events"]),
            "event total",
        )
        fields = (
            "cells",
            "all_valid",
            "all_valid_ar_equal",
            "all_valid_br_equal",
            "control_pair",
            "control_equal",
            "br_unexplained",
            "policy_14",
            "policy_15",
            "policy_19",
            "policy_15+19",
        )
        counts = {
            key: sum(int(metrics[name]["n_" + key]) for name in names) for key in fields
        }
        n = counts["all_valid"]
        require(
            n > 0 and counts["all_valid_ar_equal"] <= n,
            "empty or inconsistent common set",
        )
        require(
            n == counts["control_pair"] == counts["control_equal"],
            "alternative rule not reproduced",
        )
        require(
            counts["br_unexplained"] == 0
            and n - counts["all_valid_br_equal"]
            == sum(counts[k] for k in fields if k.startswith("policy_")),
            "unexpected reference difference",
        )
        result = {
            "issue": issue,
            "documents": stage["documents"],
            "p_mean": stage["p_mean"],
            "columns_changed": stage["columns"],
            "events": stage["events"],
            "n_columns": len(names),
            **counts,
            "not_triple": counts["cells"] - n,
        }
        masses = {
            field: math.fsum(float(metrics[name]["mass_" + field]) for name in names)
            for field in ("all_valid", "all_valid_ar_equal", "all_valid_br_equal")
        }
        for side in ("ar", "br"):
            result["weighted_" + side] = (
                masses["all_valid_" + side + "_equal"] / masses["all_valid"]
            )
        output.append({**result, "metrics": " ".join(sorted(names))})
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("carolina", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write(args.output, compare(args.carolina))
