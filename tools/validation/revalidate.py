"""Verify a later build against all measured values of the frozen candidate.

Leave A, B, all staged replays and the Python ledger intact. Each input
requires an independent receipt. Store resulting Parquet files privately.
"""

import argparse
import json
import re
from pathlib import Path

import pyarrow.parquet as pq
from boundaries import sha
from collect import model_hashes
from panel import (
    AUX,
    CORE,
    FULL,
    REV,
    check_inputs,
    draw,
    inventory,
    native,
    parts,
    require,
    same,
    syntax,
    table,
)
from replay import run


def datasets(root):
    data = root / "data"
    meta = draw(data)
    _, status, executables = native(root, meta)
    for label, group in parts(meta):
        ids = check_inputs(data / (label + ".parquet"), group)
        yield label, ids, {u: status[u] for u in ids if u in status}, executables["B"]


def run_checks(a):
    require(re.fullmatch("[a-f0-9]{40}", a.revision), "supply a full commit ID")
    exe = sha(a.exe)
    hashes = inventory("B")
    require(model_hashes(a.models) == hashes, "incorrect candidate resources")
    summary = {}
    for label, ids, expected_errors, original in datasets(a.root):
        src = a.root / "data" / (label + ".parquet")
        source_hash = sha(src)
        for profile, names in [("core", CORE), ("full", FULL)]:
            k = label + "-" + profile
            dst = a.output / (k + ".parquet")
            base = a.root / "results" / (label + "-B-" + profile + ".parquet")
            config = {
                "src": source_hash,
                "rev": a.revision,
                "models": hashes,
                "baseline": sha(base),
            }
            require(sha(a.exe) == exe, "executable changed")
            run(src, dst, ids, a.exe, a.models, profile, config)
            expected = table(base, ids, profile)
            actual = table(dst, ids, profile)
            require(
                pq.read_schema(dst) == pq.read_schema(base), "schema or column order"
            )
            for n, (x, y) in enumerate(zip(expected, actual, strict=True), 1):
                for col in x:
                    require(same(x[col], y[col]), f"change at {k} row {n}, {col}")
            if profile == "full":
                require(
                    expected_errors == syntax(actual, dst.with_suffix(".log")),
                    "diagnostics changed",
                )
            require(
                source_hash == sha(src) and config["baseline"] == sha(base),
                "inputs changed",
            )
            summary[k] = {
                "documents": len(ids),
                "values": len(ids) * len(names),
                "diagnostics": len(ids) * len(AUX) if profile == "full" else 0,
                "byte_identical": sha(dst) == sha(base),
                "receipt": sha(dst.with_suffix(".json")),
            }
            print("verified", k, summary[k]["values"], flush=True)
    require(sha(a.exe) == exe and model_hashes(a.models) == hashes, "execution changed")
    _, _, refs = native(a.root, draw(a.root / "data"))
    require(original == refs["B"], "original executable changed")
    info = {
        "baseline": REV["B"],
        "candidate": a.revision,
        "binary": exe,
        "verified": summary,
    }
    with (a.output / "verified.json").open("x") as f:
        json.dump(info, f, indent=2, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "exe", "models", "output"):
        cli.add_argument(name, type=Path)
    cli.add_argument("revision")
    run_checks(cli.parse_args())
