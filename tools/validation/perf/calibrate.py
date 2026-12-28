"""Precommit pair counts from the separate four-pair pilot for each profile/frontend."""

import argparse
import json
from pathlib import Path

import numpy as np
from bench import write
from report import interference, read
from signature import check


def select(ratios):
    # Log ratios make the dispersion invariant to exchanging A and B.
    x = np.asarray(ratios)
    check(
        len(x) == 4 and (x > 0).all() and np.isfinite(x).all(),
        "four valid ratios required",
    )
    d = np.log(x)
    mad = float(np.median(np.abs(d - np.median(d))))
    order = float(abs(np.median(d[::2]) - np.median(d[1::2])))
    return {
        "log_mad": mad,
        "log_order_gap": order,
        "pairs": 12 if mad > 0.03 or order > 0.06 else 10,
    }


def calibrate(root, checksums):
    results = {}
    identity = None
    for key, digest in checksums.items():
        check(Path(key).name == key and key not in ("..", "."), "bad pilot name")
        config, pairs, _ = read(root / key, digest)
        a = config["options"]
        target = a["kind"] + "-" + a["profile"]
        check(
            a["host"] == "native"
            and a["mode"] == "pilot"
            and a["kind"] in ("cli", "api")
            and a["threads"] == 4
            and a["calls"] == 1
            and a["index_a"]
            and a["index_b"]
            and Path(a["input"]).stem == "bench-long"
            and not a.get("shared")
            and not a["devices"]
            and len(pairs) == 4
            and target not in results,
            "invalid pilot",
        )
        check(
            identity is None or identity == config["manifest"]["hashes"],
            "different files",
        )
        identity = config["manifest"]["hashes"]
        info = interference(config["platform"], pairs)
        measure = "rate" if a["kind"] == "cli" else "loaded_rate"
        chosen = select([p["B"][measure] / p["A"][measure] for p in pairs])
        results[target] = {
            "run": key,
            "sha256": digest,
            "measure": measure,
            **info,
            **chosen,
        }
    check(
        set(results) == {f"{t}-{p}" for t in ("cli", "api") for p in ("core", "full")},
        "missing pilot",
    )
    return results


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "checksums", "out"):
        cli.add_argument(key, type=Path)
    args = cli.parse_args()
    write(args.out, calibrate(args.root, json.loads(args.checksums.read_text())))
