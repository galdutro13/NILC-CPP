"""Cross-check the full study through the native library in reversed input order.

The index, API frame and raw results are private. This is not a timed experiment.
"""

import argparse
import json
import os
import subprocess
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from collect import model_hashes
from panel import check_inputs, draw, inventory, native, parts, require
from perf.signature import SPECIAL, Outputs, api, parquet, sha, source


def cli(root, groups, profile, ids):
    chunks = []
    for label, records in groups:
        panel_ids = [r["uid"] for r in records]
        path = root / "results" / f"{label}-B-{profile}.parquet"
        chunks.append(parquet(path, profile, panel_ids, audit=profile == "full"))
    original = [uid for c in chunks for uid in c.ids]
    idx = {uid: i for i, uid in enumerate(original)}
    require(
        len(idx) == len(original) == len(ids) and original != ids,
        "expected a permutation",
    )
    perm = [idx[uid] for uid in ids]
    return Outputs(
        ids,
        chunks[0].names,
        np.vstack([c.values for c in chunks])[perm],
        np.vstack([c.missing for c in chunks])[perm],
    )


def compare(reference, current):
    changed = reference.delta(current)
    require(not changed.any(), f"{int(changed.sum())} CLI/API differences")
    # Only syntax failures occur in this sample. Require exact coordinates,
    # including the NaN payload identifying syntax, not only a masked cell.
    syntax = current.values.view("<u8") == SPECIAL[1]
    require(np.array_equal(syntax, reference.missing), "wrong API error identity")
    require(
        np.array_equal(np.isfinite(current.values), ~syntax), "unexpected nonfinite"
    )
    return {
        "cells": changed.size,
        "syntax_errors": int(syntax.sum()),
        "failed_documents": int(syntax.any(axis=1).sum()),
        "fingerprint": current.fingerprint(),
    }


def run(args):
    out = args.output
    meta = draw(args.root / "data")
    native(args.root, meta)
    original = args.root / "data/main.parquet"
    check_inputs(original, meta)
    groups = list(parts(meta))

    def freeze():
        hashes = model_hashes(args.models)
        require(hashes == inventory("B"), "wrong resource set")
        return {
            "binary": sha(args.exe),
            "index": sha(args.index),
            "source": sha(original),
            "models": hashes,
            "runner": sha(__file__),
        }

    frozen = freeze()
    out.mkdir(mode=0o700, exist_ok=False)
    path = out / "reverse.parquet"
    pq.write_table(pq.read_table(original).take(list(reversed(range(len(meta))))), path)
    ids = check_inputs(path, list(reversed(meta)))
    frame = out / "input.bin"
    order, info = source(path, frame)
    require(ids == order, "order")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("NILC_", "OMP_"))}
    env.update(
        OPENBLAS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1", OMP_DYNAMIC="FALSE"
    )
    result = {}
    outputs = {}
    for profile in ("core", "full"):
        threads = 1 if profile == "core" else 2
        expected = cli(args.root, groups, profile, ids)
        target = out / (profile + ".bin")
        require(sha(frame) == info["content"], "input frame changed")
        with target.open("xb") as f, (out / (profile + ".log")).open("xb") as logs:
            subprocess.run(
                [
                    args.exe,
                    frame,
                    args.models,
                    profile,
                    args.index,
                    str(threads),
                    "-",
                    "1",
                ],
                stdout=f,
                stderr=logs,
                env=env,
                check=True,
            )
        actual, _ = api(target, profile, ids, 1)
        outputs[profile] = actual
        result[profile] = {"threads": threads, **compare(expected, actual)}
        print(profile, result[profile], flush=True)
        with (out / (profile + ".json")).open("x") as f:
            json.dump(result[profile], f, indent=2)
    core = outputs["core"]
    result["common"] = compare(core, outputs["full"].subset(core.names))
    require(frozen == freeze() and sha(frame) == info["content"], "changed execution")
    native(args.root, meta)
    with (out / "verified.json").open("x") as f:
        json.dump(
            {"inputs": frozen, "documents": len(ids), "comparisons": result},
            f,
            indent=2,
        )
    print("verified", len(ids), result["common"]["cells"], flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "exe", "models", "index", "output"):
        p.add_argument(name, type=Path)
    run(p.parse_args())
