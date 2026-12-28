"""Bound the agreement and exposure to reference gaps without imputing scores."""

import argparse
from collections import Counter
from pathlib import Path

import numpy as np
from impact import Study, write
from panel import FULL, require
from survey import proportion


def limits(eligible, observed, equal, weights):
    """Potential match fraction if missing numeric pairs all differed or all matched.

    Eligible means a usable number from the native side. A failure does not
    count as a successful comparison, even when both programs report an error.
    """
    require(
        eligible.shape == observed.shape == equal.shape
        and len(weights) == len(equal)
        and not (observed & ~eligible).any()
        and not (equal & ~observed).any(),
        "inconsistent comparisons",
    )
    mass = weights @ eligible.sum(1)
    matched = weights @ equal.sum(1)
    paired = weights @ observed.sum(1)
    return {
        "eligible": float(mass),
        "paired": float(paired),
        "equal": float(matched),
        "fraction": float(matched / paired) if paired else None,
        "lower": float(matched / mass) if mass else None,
        "upper": float(1 - (paired - matched) / mass) if mass else None,
    }


def documents(native, obs, same, w):
    """Classify a document with any observed mismatch even when other cells are missing."""
    known = (obs & ~same).any(1)
    complete = obs.all(1)
    concordant = ~known & complete
    unknown = ~known & ~complete
    return {
        "all_native": int(native.all(1).sum()),
        "all_paired": int(complete.sum()),
        "known_difference": int(known.sum()),
        "complete_match": int(concordant.sum()),
        "undecided": int(unknown.sum()),
        "difference_lower": proportion(known, w),
        "difference_upper": proportion(known | unknown, w),
    }


def aggregate(study):
    comparisons = []
    bounds = []
    masks = study.ok
    for side in ("a", "b", "control"):
        ok = (
            masks[side]
            if side != "control"
            else masks["b"] & np.isfinite(study.v[side])
        )
        compared = ok & masks["r"]
        same = compared & (study.v[side] == study.v["r"])
        for group, indices in study.ids_by_profile.items():
            stats = [t[:, indices] for t in (ok, compared, same)]
            header = {"native": side.upper(), "profile": group}
            comparisons.append({**header, **documents(*stats, study.w)})
            for name, w in [
                ("sample", np.ones_like(study.w)),
                ("proportional", study.w),
                ("equal_genre", study.equitable),
            ]:
                bounds.append({**header, "weights": name, **limits(*stats, w)})
    return comparisons, bounds


def missing(study):
    events = []
    for label, indices in study.ids_by_profile.items():
        all_states = study.states["r"][:, indices]
        invalid = ~study.ok["r"][:, indices]
        for state, n in sorted(Counter(all_states[invalid]).items()):
            marked = all_states == state
            where = marked.any(1)
            events.append(
                {
                    "profile": label,
                    "status": state,
                    "cells": n,
                    "documents": int(where.sum()),
                    "p_documents": proportion(where, study.w),
                    "p_cells": float(
                        (study.w @ marked.sum(1)) / (len(indices) * study.N)
                    ),
                    "columns": " ".join(
                        FULL[indices[j]] for j in np.flatnonzero(marked.any(0))
                    ),
                }
            )
    return events


def main(data, matrix, out):
    study = Study(data, matrix)
    out.mkdir(mode=0o700, exist_ok=False)
    comparisons, bounds = aggregate(study)
    write(out / "document-agreement.csv", comparisons)
    write(out / "limits.csv", bounds)
    events = missing(study)
    if events:
        write(out / "reference-gaps.csv", events)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("data", "matrix", "output"):
        cli.add_argument(key, type=Path)
    args = cli.parse_args()
    main(args.data, args.matrix, args.output)
