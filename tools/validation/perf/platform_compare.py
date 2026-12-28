"""Diagnose rejected controls. All differences are failures, including baseline drift.

Never use the results for timing. For one interface and profile, produce a private
report for both sides before returning a nonzero status on any discrepancy.
"""

import os
import platform
import subprocess
from pathlib import Path

import bench
import numpy as np
from signature import api, check, parquet, sha


def number(data, row, col):
    if data.missing[row, col]:
        return "null"
    value = data.values[row, col]
    return float(value) if np.isfinite(value) else str(value)


def compare(actual, reference):
    changes = reference.cross(actual)
    delta = reference.delta(actual)
    check(delta.any() or changes["A"] == changes["B"], "different binary digest")
    cells = []
    for row, col in zip(*np.nonzero(delta), strict=True):
        cells.append(
            [
                int(row),
                reference.names[col],
                number(reference, row, col),
                number(actual, row, col),
            ]
        )
    return {
        "control": changes["A"],
        "observed": changes["B"],
        "columns": changes["columns"],
        "changed_rows": changes["n_documents"],
        "positions": int(delta.size),
        "delta": cells,
    }


def main(args):
    bench.validate(args)
    check(
        args.mode == "check"
        and args.kind in ("api", "cli")
        and args.pairs == 1
        and args.calls == 1,
        "diagnostic only",
    )
    root = args.output
    root.mkdir(exist_ok=False, parents=True, mode=0o700)
    expected = bench.stat(args)
    integrity = bench.manifest(args)
    ids, _, base, complete, _ = bench.controls(
        args.controls, args.seal, args.input, args.shared
    )
    result = {
        "script": sha(Path(__file__)),
        "manifest": integrity,
        "threads": args.threads,
        "profile": args.profile,
        "interface": args.kind,
        "arch": platform.machine(),
        "rows": len(ids),
    }
    failed = False
    for side in ("B", "A"):
        path = root / side
        path.mkdir()
        target = path / "out"
        stdout = path / "stdout"
        stderr = path / "stderr"
        bench.check_stat(args, expected, "before diagnostic")
        print(args.kind, args.profile, side, flush=True)
        with stdout.open("xb") as out, stderr.open("xb") as err:
            subprocess.run(
                bench.commands(args, side, target),
                check=True,
                env=bench.env(args),
                stdout=out,
                stderr=err,
            )
        bench.check_stat(args, expected, "during diagnostic")
        if args.kind == "api":
            actual, _ = api(stdout, args.profile, ids, 1)
        else:
            actual = parquet(target, args.profile, ids)
            if side == "B" and args.profile == "full":
                check(
                    bench.parse_log(stderr, len(ids)) == complete[side]["failures"],
                    "syntax failures",
                )
        row = compare(actual, base[side][args.profile])
        bench.write(path / "delta.json", row)
        failed |= bool(row["delta"])
        result[side] = row
        print(side, row["columns"], flush=True)
    check(bench.manifest(args) == integrity, "changed artifacts")
    bench.write(root / "comparison.json", result)
    return int(failed)


if __name__ == "__main__":
    os.umask(0o077)
    raise SystemExit(main(bench.parser().parse_args()))
