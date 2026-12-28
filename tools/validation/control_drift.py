"""Locate cross-platform drift at each frozen step, outside the timer.

Input folders are the two panels produced by perf/controls.py. Authenticate
both with their own seal. Emit only aggregates, then return a nonzero code
for any disagreement, even if the endpoint changes have identical masks.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from panel import REV, inventory
from trajectory import ALLOWED, STAGES, expected_resources

sys.path.insert(0, str(Path(__file__).resolve().parent / "perf"))
from bench import controls
from signature import check, parquet, sha


def steps(folder, digest, src):
    ids, info, data, _, meta = controls(folder, digest, src)
    hashes = {}
    for k in "AB":
        for profile in ("core", "full"):
            row = json.loads((folder / f"{k}-{profile}.json").read_text())
            check(
                hashes.setdefault(REV[k], row["exe"]) == row["exe"],
                "different binary across profiles",
            )
    previous = data["A"]["full"]
    yield "A", previous
    for spec, trace in zip(STAGES, meta["stages"], strict=True):
        tag, issue, rev = (spec[k] for k in ("tag", "issue", "revision"))
        profile = "full" if tag in {"27", "30", "31", "14"} else "core"
        out = folder / f"{tag}-{profile}.parquet"
        receipt = out.with_suffix(".json")
        check(sha(receipt) == meta["receipts"][receipt.name], "modified receipt")
        record = json.loads(receipt.read_text())
        check(
            record["rev"] == rev
            and record["profile"] == profile
            and record["src"] == info["sha256"]
            and record["n"] == len(ids)
            and record["models"]
            == (inventory("B") if tag == "B" else expected_resources(tag))
            and record["output"] == sha(out)
            and record["log"] == sha(out.with_suffix(".log"))
            and hashes.setdefault(rev, record["exe"]) == record["exe"],
            "unverified step " + issue,
        )
        current = parquet(out, profile, ids, profile == "full")
        diff = previous.subset(current.names).cross(current)
        check(
            trace == {"issue": issue, **diff}
            and set(diff["columns"]) <= ALLOWED[issue],
            "unexpected stage " + issue,
        )
        yield issue, current
        previous = current
    check(sha(folder / "seal.json") == digest, "seal changed")


def contrast(first, second, old, names):
    changed = first.delta(second)
    earlier = old[:, [names.index(k) for k in first.names]]
    numeric = (
        changed
        & ~first.missing
        & ~second.missing
        & np.isfinite(first.values)
        & np.isfinite(second.values)
    )
    diff = abs(first.values[numeric] - second.values[numeric])
    result = first.cross(second)
    result.pop("A")
    result.pop("B")
    result["positions"] = changed.size
    result["new"] = int((changed & ~earlier).sum())
    result["resolved"] = int((earlier & ~changed).sum())
    result["state"] = int((changed & ~numeric).sum())
    result["max_abs"] = round(float(np.max(diff, initial=0)), 5)
    return result, changed


def report(src, left, right, seal_a, seal_b):
    sha_input = sha(src)
    trajectories = (steps(left, seal_a, src), steps(right, seal_b, src))
    records = {}
    history = names = None
    for (key, x), (other, y) in zip(*trajectories, strict=True):
        check(key == other and key not in records, "inconsistent steps")
        if history is None:
            names, history = x.names, np.zeros_like(x.missing)
        records[key], history = contrast(x, y, history, names)
        names = x.names
    checks = [
        controls(folder, digest, src)
        for folder, digest in ((left, seal_a), (right, seal_b))
    ]
    final = {}
    for profile in ("core", "full"):
        x, y = (item[2]["B"][profile] for item in checks)
        masks = [item[4]["cross"][profile]["mask"] for item in checks]
        final[profile] = {
            "B_differences": int(x.delta(y).sum()),
            "same_mask": masks[0] == masks[1],
        }
    check(sha_input == sha(src), "input changed")
    return {
        "left": seal_a,
        "right": seal_b,
        "input": sha_input,
        "steps": records,
        "final": final,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("input", "left", "right", "output"):
        p.add_argument(k, type=Path)
    p.add_argument("seal_left")
    p.add_argument("seal_right")
    a = p.parse_args()
    data = report(a.input, a.left, a.right, a.seal_left, a.seal_right)
    with a.output.open("x") as out:
        json.dump(data, out, allow_nan=False, indent=2)
        out.write("\n")
    checks = data["steps"]
    print(
        len(checks),
        "steps",
        sum(r["positions"] for r in checks.values()),
        "positions",
        data["final"],
    )
    if any(r["n_changed"] for r in checks.values()) or any(
        v["B_differences"] or not v["same_mask"] for v in data["final"].values()
    ):
        raise SystemExit("different results between control sets")
