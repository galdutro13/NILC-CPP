"""Explain decimal-boundary cases by replaying the original mixed precision.

Compare the independent all-binary64 calculation against the actual C++ output.
For each difference, enumerate the relevant pairs using typed operations.
Report R observations separately. This script never fills gaps in that series.
"""

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from lsa_check import vectors
from lsa_export import key
from panel import LABELS, REV, require, sha


def precision(positions, ends):
    """A vector is single only for a nonempty list of all known words."""
    unknown = np.r_[0, np.cumsum(positions < 0)][ends]
    sizes = np.diff(ends, prepend=0)
    return (sizes > 0) & (np.diff(unknown, prepend=0) == 0), (ends > 0) & (unknown == 0)


def dot(a, b, single):
    # NumPy on the reference image uses an ordered float32 accumulation.
    # Multiplication is performed after the cast, not after summing.
    out = np.einsum("ij,ij->i", a, b)
    if single.any():
        values = a[single].astype("f") * b[single].astype("f")
        out[single] = np.add.accumulate(values, axis=1)[:, -1]
    return out


def norms(x, flag):
    lengths = dot(x, x, flag)
    lengths[flag] = np.sqrt(lengths[flag].astype("f"))
    lengths[~flag] = np.sqrt(lengths[~flag])
    return lengths


def cosines(x, y, n1, n2, single):
    denom = n1 * n2
    prod = dot(x, y, single)
    valid = denom != 0
    out = np.divide(prod, denom, out=np.zeros_like(prod), where=valid)
    k = valid & single
    out[k] = prod[k].astype("f") / denom[k].astype("f")
    return out


def direct(family, rows, history, singles):
    current, prefix = singles
    nx = norms(rows, current)
    if family == "adj":
        return cosines(rows[:-1], rows[1:], nx[:-1], nx[1:], current[:-1] & current[1:])
    if family == "givenness":
        return cosines(
            rows[1:],
            history[:-1],
            nx[1:],
            norms(history, prefix)[:-1],
            current[1:] & prefix[:-1],
        )
    require(family == "all", "span must be double")
    blocks = []
    for i in range(len(rows) - 1):
        y = rows[i + 1 :]
        x = np.broadcast_to(rows[i], y.shape)
        blocks.append(cosines(x, y, nx[i], nx[i + 1 :], current[i] & current[i + 1 :]))
    return np.concatenate(blocks) if blocks else np.empty(0)


def replay(rows, history, singles, names):
    recorded = {}
    for family in sorted({k.split("_")[1] for k in names}):
        values = direct(family, rows, history, singles)
        for stat in ("mean", "std"):
            name = "lsa_" + family + "_" + stat
            if name in names:
                x = (
                    (
                        sum(map(float, values)) / len(values)
                        if stat == "mean"
                        else values.std()
                    )
                    if len(values)
                    else 0.0
                )
                recorded[name] = {"raw": float(x), "published": float(round(x, 5))}
    return recorded


def compare(root, models, folder, matrix, output):
    manifest = json.loads((matrix / "manifest.json").read_text())
    require(
        manifest["rev"] == REV and sha(matrix / "cells.parquet") == manifest["output"],
        "matrix provenance",
    )
    cells = pq.read_table(
        matrix / "cells.parquet", columns=["document_id", "metric", "b", "r", "r_state"]
    )
    observed = {
        (r["document_id"], r["metric"]): r
        for r in cells.to_pylist()
        if r["metric"].startswith("lsa_")
    }
    model = np.memmap(models / "lsa.vec", dtype="<f8", mode="r").reshape(-1, 300)
    total = Counter()
    changed = Counter()
    largest = 0.0
    with output.open("x") as out:
        for group in LABELS:
            docs = pq.read_table(
                root / "data" / (group + ".parquet"), columns=["document_id"]
            )[0].to_pylist()
            sub = folder / group
            receipt = json.loads((sub / "inputs.json").read_text())
            with (folder / (group + ".jsonl")).open() as fp:
                for index, (uid, row) in enumerate(
                    zip(docs, map(json.loads, fp), strict=True)
                ):
                    require(row["index"] == index and len(row["values"]) == 8, "index")
                    total.update(
                        documents=1,
                        sentences=row["size"],
                        prefixes=row["checked_prefixes"],
                        certified=int(bool(row["bound"])),
                    )
                    names = set()
                    for k, v in row["values"].items():
                        rec = observed[uid, k]
                        require(
                            rec["b"] is not None and np.isfinite(v), "undefined LSA"
                        )
                        total["comparisons"] += 1
                        if rec["r_state"] in ("finite", "zero"):
                            total["actual_R"] += 1
                            total["R_equals_B"] += int(rec["r"] == rec["b"])
                        if rec["b"] != round(v, 5):
                            names.add(k)
                    require(set(row["other"]) == names, "inconsistent mismatch set")
                    if not names:
                        continue
                    total["documents_replayed"] += 1
                    name = key(uid)
                    path = sub / name
                    require(sha(path) == receipt["arrays"][name], "input changed")
                    with np.load(path, allow_pickle=False) as arrays:
                        m = json.loads(str(arrays["metadata"]))
                        ids = arrays["positions"]
                        ends = arrays["ends"]
                        x, history = vectors(ids, ends, model, m)
                    mixed = replay(x, history, precision(ids, ends), names)
                    for k in sorted(names):
                        rec = observed[uid, k]
                        alt = mixed[k]
                        changed[k] += 1
                        total["equal_on_replay"] += int(alt["published"] == rec["b"])
                        total["actual_R_replay"] += int(
                            rec["r_state"] in ("finite", "zero")
                            and rec["r"] == alt["published"]
                        )
                        raw = row["values"][k]
                        gap = abs(alt["raw"] - raw)
                        largest = max(largest, gap)
                        evidence = {
                            "group": group,
                            "index": index,
                            "metric": k,
                            "double": raw,
                            "mixed": alt["raw"],
                            "replay": alt["published"],
                            "b": rec["b"],
                            "r": rec["r"],
                            "state": rec["r_state"],
                        }
                        print(json.dumps(evidence), file=out, flush=True)
    print(
        json.dumps(
            {"total": dict(total), "changed": dict(changed), "max_gap": largest},
            indent=2,
        )
    )
    require(
        sum(changed.values()) == total["equal_on_replay"],
        "unresolved mixed-precision result",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for field in ("root", "models", "folder", "matrix", "output"):
        p.add_argument(field, type=Path)
    compare(**vars(p.parse_args()))
