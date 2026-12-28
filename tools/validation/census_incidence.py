"""Join census counts for the same 135 columns in all four length bands."""

import argparse
import csv
import io
import json
from pathlib import Path

from census_contrasts import verify as contrasts
from panel import REPORTS, require
from tail_columns import COLUMNS
from tail_columns import verify as tail

TOTAL = 436992
MEASURES = ("changes", "numeric", "increases", "decreases")


def counts(bands, field, baseline):
    values = [row["columns"][field] for row in bands]
    summary = {key: sum(v[key] for v in values) for key in MEASURES}
    require(
        sum(row["n"] for row in bands) == TOTAL
        and sum(v["sample"] for v in values) == int(baseline["n_changed"]),
        "inconsistent sample",
    )
    n = summary["changes"]
    exact = n / TOTAL
    estimate = float(baseline["changed_mean"])
    lo = baseline["changed_lo"]
    hi = baseline["changed_hi"]
    require(bool(lo) == bool(hi), "incomplete interval")
    status = "unavailable"
    if lo:
        status = "within" if float(lo) <= exact <= float(hi) else "outside"
    residual = n - summary["increases"] - summary["decreases"]
    require(0 <= residual <= TOTAL - summary["numeric"], "invalid transitions")
    return {
        "metric": field,
        "N": TOTAL,
        **{"band_" + str(i): row["changes"] for i, row in enumerate(values)},
        **summary,
        "changes_without_numeric_pair": residual,
        "exact_rate": exact,
        "sample_changes": int(baseline["n_changed"]),
        "sample_weighted_rate": estimate,
        "sample_lo": lo,
        "sample_hi": hi,
        "sample_minus_exact_pp": 100 * (estimate - exact),
        "interval": status,
    }


def assemble(first, support, last):
    original = json.loads(first.read_text())
    extension = json.loads(support.read_text())
    contrasts(extension, first)
    reduced = json.loads(last.read_text())
    tail(reduced)
    bands = [*original["bands"], extension["third"], reduced]
    require([r["n"] for r in bands] == [145690, 145677, 141255, 4370], "wrong bands")
    with (REPORTS / "carolina/metrics.csv").open() as stream:
        table = {
            row["metric"]: row
            for row in csv.DictReader(stream)
            if row["in_core"] == "1" and not row["metric"].startswith("lsa_")
        }
    require(set(COLUMNS) == set(table), "different metric sets")
    rows = [counts(bands, key, table[key]) for key in COLUMNS]
    total = sum(r["changes"] for r in rows)
    zeros = sum(group["core"]["histogram"].get("0", 0) for group in bands[:3])
    unobserved = reduced["histogram"].get("0", 0)
    print("measured", TOTAL * len(COLUMNS), "changes", total, "mean", total / TOTAL)
    print("known unchanged in core", zeros)
    print("changed in core, bounds", TOTAL - zeros - unobserved, TOTAL - zeros)
    return rows


def render(rows):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("short", "support", "long", "output"):
        p.add_argument(arg, type=Path)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    summary = render(assemble(a.short, a.support, a.long))
    if a.check:
        require(a.output.read_text() == summary, "different incidence table")
    else:
        with a.output.open("x", newline="") as dest:
            dest.write(summary)
