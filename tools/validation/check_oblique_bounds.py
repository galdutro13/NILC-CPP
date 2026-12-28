"""Exhaustively check the 81 sensitivity intervals from the public counts."""

import argparse
import csv
from pathlib import Path

import numpy as np


def verify(r):
    def values(keys):
        return (int(r[k]) for k in keys.split())

    tp, fp, fn = values("reference_tp reference_fp reference_fn")
    tq, fq, nq = values("variant_tp variant_fp variant_fn")
    n00, n10, n01, n11 = values("neither reference_only variant_only both")
    # In these panels no reference-only expletive was detected. All possible
    # tables are indexed by three integers, no matter how many labels vary.
    if n10 != 0 or tp + fn != tq + nq:
        raise ValueError("unexpected paired counts")
    missed = np.arange(n00 + 1)[:, None]
    shared = np.arange(n11 + 1)[None, :]
    p0 = tp + fp + n11
    p1 = tq + fq + n11 + n01
    a = tp + shared
    bounds = []
    for y in range(n01 + 1):
        positive = missed + shared + y + tp + fn
        b = tq + shared + y
        delta = {
            "precision": b / p1 - a / p0,
            "recall": (b - a) / positive,
            "f1": 2 * b / (positive + p1) - 2 * a / (positive + p0),
        }[r["measure"]]
        bounds.append((delta.min(), delta.max()))
    z = np.asarray(bounds)
    if not np.allclose(
        [z.min(), z.max()],
        [float(r["lower_delta"]), float(r["upper_delta"])],
        rtol=0,
        atol=1e-14,
    ):
        raise ValueError(f"wrong bounds for {r['panel']} {r['variant']} {r['measure']}")
    if r["measure"] == "f1" and r["variant"] == "meso" and n01:

        def threshold(k):
            wins = np.flatnonzero(z[:, k] > 0)
            return int(wins.min()) if wins.size else None

        return {"new": n01, "possible": threshold(1), "guaranteed": threshold(0)}
    return None


def check(path):
    seen = set()
    thresholds = {}
    with path.open(encoding="utf-8", newline="") as stream:
        for r in csv.DictReader(stream):
            key = r["panel"], r["variant"], r["measure"]
            if key in seen:
                raise ValueError(f"duplicate {key}")
            seen.add(key)
            result = verify(r)
            if result:
                thresholds[r["panel"]] = result
    panels = {
        "Porttinari",
        "Bosque.CF",
        "Bosque.CP",
        "PetroGold",
        "Alienista",
        "PortJur",
        "PPrincipe",
        "DANTEStocks",
        "CINTIL",
    }
    if seen != {
        (p, v, m)
        for p in panels
        for v in ("inf", "meso", "inf+meso")
        for m in ("precision", "recall", "f1")
    }:
        raise ValueError("incomplete or unexpected matrix")
    print(len(seen), "intervals verified")
    return thresholds


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("table", type=Path)
    print(check(cli.parse_args().table))
