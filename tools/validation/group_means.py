"""Compare standardized mean contrasts on complete common support in A, B and R."""

import argparse
import math
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import numpy as np
from attribution import ISSUES, read
from impact import Study, write
from panel import FULL, published, require
from strata import contrasts

SCALE = 100000


def exact_weights(design, x, y):
    """Recover the integer population of each matched pair of strata."""
    population = sum(N for idx, N in design.strata if (x + y)[idx[0]] > 0)
    sides = []
    for weights in (x, y):
        blocks = []
        for idx, _ in design.strata:
            if weights[idx[0]]:
                n = len(idx)
                mass = round(weights[idx[0]] * n * population)
                w = Fraction(mass, population * n)
                require(
                    mass > 0
                    and np.allclose(weights[idx], float(w), rtol=1e-14, atol=0),
                    "weight is not pooled by stratum",
                )
                blocks.append((idx, w))
        require(sum(len(idx) * w for idx, w in blocks) == 1, "incomplete support")
        sides.append(blocks)
    return sides


def contrast(design, x, y, values):
    """Use exact signs for the five-place scores. Never remove individual rows."""
    active = (x + y) > 0
    require(not np.any((x > 0) & (y > 0)), "overlapping domains")
    blocks = exact_weights(design, x, y)
    scores = {}
    for key in "abr":
        m = np.asarray(values[key], dtype=float)
        require(np.isfinite(m[active]).all(), "missing observation in support")
        # Values outside the domain have exactly zero weight.
        m = np.where(active[:, None], m, 0.0)
        q = np.rint(m * SCALE).astype(np.int64)
        require(np.array_equal(q / SCALE, m), "values not on publication grid")
        means = []
        for side in blocks:
            means.append(
                [
                    sum(w * sum(map(int, col[idx])) for idx, w in side) / SCALE
                    for col in q.T
                ]
            )
        scores[key] = means
    results = [{} for _ in range(values["a"].shape[1])]
    for label in ("a", "b", "r", "ba", "br", "ar"):
        first = label[0]
        data = values[first]
        if len(label) == 2:
            data = data - values[label[1]]
        data = np.where(active[:, None], data, 0.0)
        stats = [design.intervals(data, weights=w) for w in (x, y)]
        for j, row in enumerate(results):
            means = [m[j] for m in scores[first]]
            if len(label) == 2:
                means = [
                    m - other[j]
                    for m, other in zip(means, scores[label[1]], strict=True)
                ]
            else:
                row[label + "_left"], row[label + "_right"] = map(float, means)
            difference = float(means[1] - means[0])
            row[label + "_diff"] = difference
            require(
                math.isclose(
                    stats[1][j]["mean"] - stats[0][j]["mean"],
                    difference,
                    rel_tol=1e-11,
                    abs_tol=1e-10,
                ),
                "wrong standardized contrast",
            )
            se = [s[j]["se"] for s in stats]
            margin = None if None in se else 1.95996398454 * math.hypot(*se)
            row[label + "_lo"] = difference - margin if margin is not None else None
            row[label + "_hi"] = difference + margin if margin is not None else None
    for row in results:
        for pair in ("ab", "ar", "br"):
            p, q = (row[k + "_diff"] for k in pair)
            row[pair + "_order"] = (
                "tie"
                if not p and not q
                else "split"
                if not p
                else "joined"
                if not q
                else "reversed"
                if p * q < 0
                else "preserved"
            )
    return results


def contributions(design, x, y, chains):
    """Telescoping sum, conditional on the registered order of interventions."""
    movements = defaultdict(Fraction)
    counts = defaultdict(int)
    for sign, blocks in zip((-1, 1), exact_weights(design, x, y), strict=True):
        for idx, w in blocks:
            for i in idx:
                uid = design.rows[i]["uid"]
                for metric in FULL:
                    for step in chains.get((uid, metric), ()):
                        key = metric, step["issue"]
                        a, b = step["before"], step["after"]
                        require(
                            published(a) and published(b), "non-numeric intermediate"
                        )
                        delta = round(b * SCALE) - round(a * SCALE)
                        movements[key] += sign * w * delta / SCALE
                        counts[key] += 1
    return movements, counts


def compute(study, chains):
    records = []
    changes = []
    for header, x, y in contrasts(study.meta):
        active = x + y > 0
        require(all(study.ok[k][active].all() for k in "abr"), "incomplete domain")
        moves, counts = contributions(study.design, x, y, chains)
        for metric, r in zip(FULL, contrast(study.design, x, y, study.v), strict=True):
            records.append({**header, "metric": metric, **r})
            total = Fraction()
            for issue in ISSUES:
                key = metric, issue
                if key not in moves:
                    continue
                total += moves[key]
                changes.append(
                    {
                        **header,
                        "metric": metric,
                        "issue": issue,
                        "events": counts[key],
                        "contribution": float(moves[key]),
                    }
                )
            require(
                float(total) == r["ba_diff"], "changes do not recover paired contrast"
            )
    return records, changes


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for a in ("data", "matrix", "trajectory", "output"):
        p.add_argument(a, type=Path)
    args = p.parse_args()
    _, _, chain, _ = read(args.data, args.matrix, args.trajectory)
    rows, effects = compute(Study(args.data, args.matrix), chain)
    args.output.mkdir(exist_ok=False)
    write(args.output / "group-means.csv", rows)
    write(args.output / "group-contributions.csv", effects)
