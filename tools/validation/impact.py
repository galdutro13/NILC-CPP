"""Publishable aggregates of the paired study. Only the private matrix has IDs."""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from boundaries import sha
from panel import CORE, FAMILIES, FULL, REV, draw, require
from survey import (
    Design,
    distribution,
    effective_size,
    group,
    pair_stats,
    paired_spread,
)


def write(path, records):
    if not records:
        raise ValueError(f"empty aggregate {path}")
    cols = list(dict.fromkeys(k for r in records for k in r))
    with path.open("x", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=cols, lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def prefixed(label, data):
    return {f"{label}_{k}": v for k, v in data.items()}


def weighted(w, values):
    return float(np.average(values, weights=w))


def as_count(p):
    return int(np.count_nonzero(p))


class Study:
    def __init__(self, data, matrix):
        self.meta = draw(data)
        self.design = Design(self.meta)
        self.w = self.design.w
        self.equitable = self.design.genre_weights()
        self.ids = [s["uid"] for s in self.meta]
        self.N = self.design.N
        self.manifest = json.loads((matrix / "manifest.json").read_text())
        require(
            self.manifest["output"] == sha(matrix / "cells.parquet")
            and self.manifest["rev"] == REV
            and self.manifest["input"] == sha(data / "main.parquet"),
            "matrix provenance",
        )
        table = pq.read_table(matrix / "cells.parquet")
        n = len(self.meta)
        require(
            table["document_id"].to_pylist() == [uid for uid in self.ids for _ in FULL]
            and table["metric"].to_pylist() == FULL * n,
            "unpaired matrix",
        )

        def col(k):
            return table[k].to_numpy().reshape(n, len(FULL))

        self.v = {k: col(k) for k in ("a", "b", "r", "control")}
        self.states = {k: col(k + "_state") for k in "abr"}
        self.ok = {k: np.isin(v, ["finite", "zero"]) for k, v in self.states.items()}
        self.valid = self.ok["a"] & self.ok["b"]
        self.changed = col("changed")
        self.ab = np.where(self.valid, self.v["b"] - self.v["a"], np.nan)
        self.classification = col("br_class")
        self.policy_path = col("policy_path")
        self.policies = {
            k for k in np.unique(self.classification) if k.startswith("policy_")
        }
        self.families = {v: k for k, values in FAMILIES.items() for v in values}
        self.profiles = {"core": CORE, "full": FULL}
        self.ids_by_profile = {
            key: [FULL.index(name) for name in keys]
            for key, keys in self.profiles.items()
        }
        self.covered = self.ok["r"] & self.ok["b"]
        # Only a differing cell reproduced with the approved alternative
        # may be separated from the comparison under the same definition.
        self.alternative = np.isin(self.classification, list(self.policies))
        self.matches = self.covered & (self.v["b"] == self.v["r"])
        require(
            not (self.alternative & self.matches).any(), "policy counted as agreement"
        )
        require(
            np.array_equal(self.matches, self.classification == "agreement"),
            "agreement classification",
        )

    def incidences(self):
        values = []
        labels = []
        for profile, keys in self.profiles.items():
            names = {
                "ALL": keys,
                **{k: [x for x in v if x in keys] for k, v in FAMILIES.items()},
            }
            for family, members in names.items():
                if members:
                    cells = self.changed[:, [FULL.index(k) for k in members]]
                    values.append(cells.sum(axis=1))
                    labels.append(
                        {"profile": profile, "family": family, "columns": len(members)}
                    )
        counts = np.column_stack(values)
        indicators = counts > 0
        inc = self.design.intervals(indicators, binary=True)
        means = self.design.intervals(counts)
        inc_eq = self.design.intervals(indicators, binary=True, weights=self.equitable)
        means_eq = self.design.intervals(counts, weights=self.equitable)
        return [
            {
                **row,
                "n": len(self.meta),
                "n_affected": as_count(indicators[:, j]),
                "n_cell_changes": int(counts[:, j].sum()),
                **prefixed("affected", inc[j]),
                **prefixed("changed_per_doc", means[j]),
                **prefixed("equigenre_affected", inc_eq[j]),
                **prefixed("equigenre_per_doc", means_eq[j]),
                **prefixed("count", distribution(counts[:, j], self.w)),
            }
            for j, row in enumerate(labels)
        ]

    def metrics(self):
        inc = self.design.intervals(self.changed, binary=True)
        eq = self.design.intervals(self.changed, binary=True, weights=self.equitable)
        complete = self.valid.all(0)
        mean = self.design.intervals(self.ab[:, complete])
        avgabs = self.design.intervals(abs(self.ab[:, complete]))
        i = 0
        rows = []
        for j, name in enumerate(FULL):
            y = self.ab[:, j]
            ok = self.valid[:, j]
            w = self.w[ok]
            rows.append(
                {
                    "family": self.families[name],
                    "metric": name,
                    "in_core": int(name in CORE),
                    "n": len(self.meta),
                    "n_changed": as_count(self.changed[:, j]),
                    "n_numeric_changed": as_count(self.changed[:, j] & ok),
                    "n_pair": as_count(ok),
                    "n_invalidated": as_count(self.ok["a"][:, j] & ~self.ok["b"][:, j]),
                    "n_newly_valid": as_count(self.ok["b"][:, j] & ~self.ok["a"][:, j]),
                    "n_state_change_without_pair": as_count(~ok & self.changed[:, j]),
                    "n_partial_a": sum(
                        str(x).startswith("partial_") for x in self.states["a"][:, j]
                    ),
                    "n_syntax_error_b": sum(
                        str(x).startswith(("lx_", "dep_"))
                        for x in self.states["b"][:, j]
                    ),
                    **prefixed("changed", inc[j]),
                    **prefixed("equigenre", eq[j]),
                    **prefixed(
                        "delta",
                        mean[i]
                        if complete[j]
                        else {"mean": weighted(w, y[ok])}
                        if len(w)
                        else {},
                    ),
                    **prefixed(
                        "abs_delta",
                        avgabs[i]
                        if complete[j]
                        else {"mean": weighted(w, abs(y[ok]))}
                        if len(w)
                        else {},
                    ),
                }
            )
            i += int(complete[j])
        return rows

    def distributions(self, reps):
        rows = []
        for a, b in ("ab", "ar", "br"):
            for j, name in enumerate(FULL):
                ok = self.ok[a][:, j] & self.ok[b][:, j]
                x, y = self.v[a][ok, j], self.v[b][ok, j]
                rec = {
                    "metric": name,
                    "pair": a.upper() + b.upper(),
                    "coverage": float(self.w[ok].sum() / self.N),
                    **pair_stats(x, y, self.w[ok]),
                }
                if reps is not None and a + b == "ab" and ok.all() and np.any(x != y):
                    rec.update(prefixed("change", paired_spread(x, y, reps)))
                rows.append(rec)
        return rows

    def coverage(self):
        rows = []
        ref = self.v["r"]
        aok = self.ok["a"] & self.ok["r"]
        both = self.covered & aok
        masks = {
            "a_valid": self.ok["a"],
            "b_valid": self.ok["b"],
            "r_valid": self.ok["r"],
            "ar_pair": aok,
            "ar_equal": aok & (self.v["a"] == ref),
            "br_pair": self.covered,
            "br_equal": self.matches,
            "br_common": self.covered & ~self.alternative,
            "br_common_equal": self.matches & ~self.alternative,
            "all_valid": both,
            "all_valid_ar_equal": both & (self.v["a"] == ref),
            "all_valid_br_equal": both & self.matches,
            "control_pair": np.isfinite(self.v["control"]) & self.ok["r"],
            "control_equal": self.ok["r"] & (self.v["control"] == ref),
            "br_unexplained": np.isin(
                self.classification, ["unexplained", "unexplained_control"]
            ),
            **{k: self.classification == k for k in sorted(self.policies)},
        }
        levels = [
            ("profile", profile, ids) for profile, ids in self.ids_by_profile.items()
        ]
        levels.extend(("metric", name, [j]) for j, name in enumerate(FULL))
        for level, name, idx in levels:
            row = {
                "level": level,
                "name": name,
                "n_cells": len(idx) * len(self.ids),
                "population_cells": self.N * len(idx),
            }
            for k, flag in masks.items():
                counts = flag[:, idx].sum(1)
                row["n_" + k] = int(counts.sum())
                row["mass_" + k] = float(self.w @ counts)
            for key, pair in (
                ("ar", "ar_pair"),
                ("br", "br_pair"),
                ("br_common", "br_common"),
                ("control", "control_pair"),
            ):
                for unit in ("n", "mass"):
                    den = row[unit + "_" + pair]
                    row[unit + "_rate_" + key] = (
                        row[unit + "_" + key + "_equal"] / den if den else None
                    )
            for k in ("a", "b", "r"):
                valid = self.ok[k][:, idx].all(1)
                row[f"{k}_complete"] = as_count(valid)
                row[f"{k}_complete_fraction"] = weighted(self.w, valid)
            rows.append(row)
        return rows

    def sensitivity(self, data, overlap):
        seen = json.loads(overlap.read_text())["rows"]
        titles = Counter(seen[key]["title"] for key in self.ids if seen[key]["title"])
        p = Counter(group(r) for r in json.loads((data / "pilot.json").read_text()))
        pooled = {
            "proportional": self.w,
            "sample": np.ones(len(self.ids)),
            "known_genres": self.w * np.array([v["genre"] != "?" for v in self.meta]),
            "equal_genres": self.equitable,
            "excluding_pilot_population": np.array(
                [(v["N"] - p[group(v)]) / v["n"] for v in self.meta]
            ),
            "divide_by_title_multiplicity": self.w
            / np.array([titles[seen[k]["title"]] or 1 for k in self.ids]),
            "exclude_top_1pct": self.w * np.array([v["band"] != 3 for v in self.meta]),
        }
        measures = {k: self.changed[:, j] for j, k in enumerate(FULL)}
        for profile, indices in self.ids_by_profile.items():
            measures[profile + "_per_document"] = self.changed[:, indices].sum(1)
            measures[profile + "_any"] = self.changed[:, indices].any(1)
        return [
            {"outcome": k, **{label: weighted(w, y) for label, w in pooled.items()}}
            for k, y in measures.items()
        ]


def run(args):
    d = Study(args.root / "data", args.matrix)
    out = args.output
    out.mkdir(mode=0o700, exist_ok=False)
    write(out / "families.csv", d.incidences())
    write(out / "metrics.csv", d.metrics())
    write(out / "agreement.csv", d.coverage())
    write(
        out / "sensitivity.csv",
        d.sensitivity(args.root / "data", args.root / "analysis/overlap.json"),
    )
    reps = d.design.replicates() if not args.quick else None
    write(out / "distributions.csv", d.distributions(reps))
    paths = {f.name: sha(f) for f in sorted(out.glob("*.csv"))}
    (out / "impact.json").write_text(
        json.dumps(
            {
                "matrix": d.manifest["output"],
                "n": len(d.meta),
                "N": d.N,
                "effective": effective_size(d.w),
                "replicates": len(reps) if reps is not None else 0,
                "files": paths,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("root", "matrix", "output"):
        parser.add_argument(arg, type=Path)
    parser.add_argument(
        "--quick", action="store_true", help="skip bootstrap only for diagnostics"
    )
    run(parser.parse_args())
