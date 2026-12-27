"""Describe unadjusted domains and comparisons within overlapping, observed strata."""

import argparse
from collections import defaultdict
from pathlib import Path

import numpy as np
from impact import Study, prefixed, weighted, write
from panel import FULL, require
from survey import effective_size, group

MINIMUM = 5


def domains(meta):
    """Each domain is a union of complete design strata."""
    rows = defaultdict(list)
    for i, r in enumerate(meta):
        g, s, b = group(r)
        for key in (
            ("band", "", "", b),
            ("source", "", s, ""),
            ("genre", g, "", ""),
            ("genre_source", g, s, ""),
            ("stratum", g, s, b),
        ):
            rows[key].append(i)
    for (level, g, s, b), idx in sorted(rows.items()):
        if len(idx) >= MINIMUM:
            yield {"level": level, "genre": g, "source": s, "band": b}, np.asarray(idx)


def summaries(study):
    profiles = []
    metrics = []
    counts = np.column_stack(
        [study.changed[:, idx].sum(1) for idx in study.ids_by_profile.values()]
    )
    for row, idx in domains(study.meta):
        weights = study.w[idx]
        all_w = np.zeros_like(study.w)
        all_w[idx] = weights
        n = len(idx)
        header = {
            **row,
            "n": n,
            "N": round(weights.sum()),
            "effective": effective_size(weights),
        }
        summary = study.design.intervals(counts, weights=all_w)
        for j, key in enumerate(study.profiles):
            columns = study.ids_by_profile[key]
            affected = counts[idx, j] > 0
            covered = study.covered[idx][:, columns]
            matches = study.matches[idx][:, columns]
            profiles.append(
                {
                    **header,
                    "profile": key,
                    "n_changed": int(affected.sum()),
                    "proportion": weighted(weights, affected),
                    **prefixed("count", summary[j]),
                    "br_pairs": int(covered.sum()),
                    "br_equal": int(matches.sum()),
                    "br_coverage": weighted(weights, covered.mean(1)),
                    "br_agreement": float(
                        (weights @ matches.sum(1)) / (weights @ covered.sum(1))
                    )
                    if covered.any()
                    else None,
                }
            )
        cells = study.changed[idx]
        changed = weights @ cells
        valid = study.valid[idx]
        diff = study.ab[idx]
        numerical = np.where(valid, diff, 0.0)
        good = valid.sum(0)
        mass = weights @ valid
        total = weights @ numerical
        absolute = weights @ np.abs(numerical)
        up = weights @ (numerical > 0)
        down = weights @ (numerical < 0)
        for j, k in enumerate(FULL):
            metrics.append(
                {
                    **header,
                    "metric": k,
                    "n_changed": int(cells[:, j].sum()),
                    "proportion": float(changed[j] / weights.sum()),
                    "numeric_pairs": int(good[j]),
                    "numeric_mass": float(mass[j]),
                    **{
                        name: float(values[j] / mass[j]) if good[j] >= MINIMUM else None
                        for name, values in (
                            ("increase", up),
                            ("decrease", down),
                            ("delta", total),
                            ("abs_delta", absolute),
                        )
                    },
                }
            )
    return profiles, metrics


def contrasts(rows):
    """Pairwise standardization to the pooled population in shared cells only.

    Hold genre and length band fixed for a source contrast, source and
    length band for a genre contrast. Adjacent bands are compared on the
    same combinations of genre and source. Do not impute missing cells.
    """
    cells = defaultdict(list)
    for i, item in enumerate(rows):
        cells[group(item)].append(i)
    cells = {k: v for k, v in cells.items() if len(v) >= MINIMUM and k[0] != "?"}
    choices = defaultdict(list)
    for (g, s, b), idx in cells.items():
        for target in ((g, t, b) for t in {x[1] for x in cells if x[1] > s}):
            if target in cells:
                choices[("source", g, s, target[1])].append((b, idx, cells[target]))
        for target in ((t, s, b) for t in {x[0] for x in cells if x[0] > g}):
            if target in cells:
                choices[("genre", s, g, target[0])].append((b, idx, cells[target]))
        if (g, s, b + 1) in cells:
            choices[("band", "joint", str(b), str(b + 1))].append(
                (g + "|" + s, idx, cells[g, s, b + 1])
            )
    for (key, fixed, low, high), pairs in sorted(choices.items()):
        wa = np.zeros(len(rows))
        wb = np.zeros(len(rows))
        for _, ix, iy in pairs:
            x = rows[ix[0]]["N"]
            y = rows[iy[0]]["N"]
            wa[ix] = (x + y) / len(ix)
            wb[iy] = (x + y) / len(iy)
        wa /= wa.sum()
        wb /= wb.sum()
        require(
            np.isclose(wa.sum(), 1)
            and np.isclose(wb.sum(), 1)
            and not np.any((wa > 0) & (wb > 0)),
            "bad common support",
        )
        yield (
            {
                "axis": key,
                "held": fixed,
                "a": low,
                "b": high,
                "support": ";".join(str(x[0]) for x in sorted(pairs)),
                "n_a": int((wa > 0).sum()),
                "n_b": int((wb > 0).sum()),
                "effective_a": effective_size(wa),
                "effective_b": effective_size(wb),
            },
            wa,
            wb,
        )


def standardized(study):
    results = []
    for header, x, y in contrasts(study.meta):
        for profile, idx in study.ids_by_profile.items():
            counts = study.changed[:, idx].sum(1)
            values = study.design.intervals(counts[:, None], weights=x)[0]
            other = study.design.intervals(counts[:, None], weights=y)[0]
            delta = other["mean"] - values["mean"]
            # The two means are based on disjoint sets of strata.
            if values["se"] is not None and other["se"] is not None:
                margin = 1.95996398454 * np.hypot(values["se"], other["se"])
            else:
                margin = None
            results.append(
                {
                    **header,
                    "outcome": profile + "_count",
                    "a_value": values["mean"],
                    "b_value": other["mean"],
                    "difference": delta,
                    "lo": delta - margin if margin is not None else None,
                    "hi": delta + margin if margin is not None else None,
                }
            )
        for j, k in enumerate(FULL):
            change = study.changed[:, j]
            delta = study.ab[:, j]
            rec = {
                **header,
                "outcome": k,
                "a_value": float(x @ change),
                "b_value": float(y @ change),
                "difference": float((y - x) @ change),
            }
            if study.valid[(x + y) > 0, j].all():
                for label, v in (("delta", delta), ("absolute", abs(delta))):
                    rec["a_" + label] = float(x @ np.nan_to_num(v))
                    rec["b_" + label] = float(y @ np.nan_to_num(v))
            results.append(rec)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("data", "matrix", "output"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    study = Study(args.data, args.matrix)
    args.output.mkdir(mode=0o700, exist_ok=False)
    profiles, metrics = summaries(study)
    write(args.output / "groups.csv", profiles)
    write(args.output / "group-metrics.csv", metrics)
    write(args.output / "contrasts.csv", standardized(study))
