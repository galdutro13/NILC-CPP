"""Audit raw agreement changes on the same cells, without using R to define groups."""

import argparse
from pathlib import Path

import numpy as np
from impact import Study, write
from panel import DEMO, FREQUENCY, FULL, LEMMAS, require


def transitions(eligible, a_equal, b_equal, same_native):
    """Partition eligible pairs by matches with R and equality of A and B."""
    for data in (eligible, a_equal, b_equal, same_native):
        require(
            data.shape == eligible.shape and data.dtype == np.bool_ and data.ndim == 2,
            "shape or comparison type",
        )
    require(
        not np.any(eligible & same_native & (a_equal ^ b_equal))
        and not np.any(eligible & ~same_native & a_equal & b_equal),
        "inconsistent scalar equality",
    )
    result = {
        "both": eligible & a_equal & b_equal,
        "gain": eligible & ~a_equal & b_equal,
        "loss": eligible & a_equal & ~b_equal,
        "neither_same": eligible & ~a_equal & ~b_equal & same_native,
        "neither_changed": eligible & ~a_equal & ~b_equal & ~same_native,
    }
    require(np.array_equal(sum(result.values()), eligible), "not a partition")
    return result


def groups(study, idx):
    """Static dependency sets and realized paths are determined before R."""
    scope = FREQUENCY | LEMMAS | {DEMO}
    path = study.policy_path[:, idx]
    inside = np.broadcast_to([FULL[j] in scope for j in idx], path.shape)
    require(not ((path != "") & ~inside).any(), "effect outside declared scope")
    yield "all", np.ones_like(inside)
    yield "outside", ~inside
    yield "inside", inside
    yield "no_step", path == ""
    yield "any_step", path != ""
    for key in sorted(set(np.unique(path)) - {""}):
        yield "step_" + key, path == key


def measures(counts, weights):
    """Rates conditional on a valid number on all three sides."""
    require(
        set(counts) >= {"paired", "both", "gain", "loss"},
        "missing transition counts",
    )
    denom = weights @ counts["paired"]
    if np.any(denom <= 0):
        return None
    both = weights @ counts["both"]
    gain = weights @ counts["gain"]
    loss = weights @ counts["loss"]
    return {
        "ar": (both + loss) / denom,
        "br": (both + gain) / denom,
        "net": (gain - loss) / denom,
    }


def summarize(study, reps):
    v = study.v
    # Do not infer missing R values, even if the two native sides agree.
    valid = study.ok["a"] & study.ok["b"] & study.ok["r"]
    masks = transitions(valid, v["a"] == v["r"], v["b"] == v["r"], v["a"] == v["b"])
    paired_control = np.isfinite(v["control"]) & study.ok["r"]
    control_equal = paired_control & (v["control"] == v["r"])
    control_effect = (
        np.isfinite(v["control"]) & study.ok["b"] & (v["control"] != v["b"])
    )
    require(not np.any(control_effect & (study.policy_path == "")), "untracked change")
    flags = {
        "paired": valid,
        **masks,
        "control_effect": control_effect,
        "control_paired": paired_control,
        "control_equal": control_equal,
    }
    for profile, idx in study.ids_by_profile.items():
        for name, sel in groups(study, idx):
            counts = {"cells": sel.sum(1)}
            counts.update({k: (sel & m[:, idx]).sum(1) for k, m in flags.items()})
            item = {
                "profile": profile,
                "group": name,
                "n_columns": int(sel.any(0).sum()),
                "n_documents": int(sel.any(1).sum()),
            }
            for key, col in counts.items():
                item["n_" + key] = int(col.sum())
                item["mass_" + key] = float(study.w @ col)
            for label, w in (("raw", np.ones_like(study.w)), ("weighted", study.w)):
                estimates = measures(counts, w)
                if estimates is not None:
                    item.update(
                        {label + "_" + k: float(x) for k, x in estimates.items()}
                    )
            # Restrict intervals to predeclared groups of columns, never rare paths.
            if name in ("all", "inside", "outside"):
                samples = measures(counts, reps)
                if samples is not None:
                    for key, series in samples.items():
                        if np.ptp(series) <= 1e-14:
                            continue
                        lo, hi = np.quantile(series, [0.025, 0.975])
                        item[key + "_lo"] = float(lo)
                        item[key + "_hi"] = float(hi)
            yield item


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("data", "matrix", "output"):
        p.add_argument(key, type=Path)
    args = p.parse_args()
    study = Study(args.data, args.matrix)
    write(args.output, list(summarize(study, study.design.replicates())))
