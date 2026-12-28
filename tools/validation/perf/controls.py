"""Validate the outputs of each side and the AB difference before timing.

Keep the private controls, stage files and receipts together. Use the same
dataset name on the measurement host. No input text or ID goes in the seal.
"""

import argparse
import json
import os
import sys
from pathlib import Path

import pyarrow.parquet as pq
from signature import PROFILES, check, parquet, sha, source

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from panel import CORE, FULL, REV, inventory, syntax
from replay import materialize, run
from trajectory import ALLOWED, STAGES, expected_resources


def run_controls(src, work, bins, models, resources):
    ids, info = source(src)
    path = work / "input.bin"
    if not path.exists():
        source(src, path)
    check(sha(path) == info["content"], "API and CLI inputs differ")

    def collect(tag, rev, files, profile):
        dst = work / (tag + "-" + profile + ".parquet")
        exe = bins / rev[:7]
        config = {
            "rev": rev,
            "src": info["sha256"],
            "models": inventory(tag) if tag in models else expected_resources(tag),
        }
        run(src, dst, ids, exe, files, profile, config)
        return parquet(dst, profile, ids, profile == "full")

    controls = {}
    artifacts = {}
    for v in models:
        core = collect(v, REV[v], models[v], "core")
        full = collect(v, REV[v], models[v], "full")
        check(not core.delta(full.subset(core.names)).any(), "mismatched profiles")
        controls[v] = {"core": core, "full": full}
        path = work / (v + "-full.parquet")
        rows = pq.read_table(path).to_pylist()
        failures = syntax(rows, path.with_suffix(".log")) if v == "B" else {}
        artifacts[v] = {
            "omitted": sum(r["lx_omitted"] for r in rows),
            "failed": len(failures),
            "trees": sum(r["lx_trees"] for r in rows),
            "max_tokens": max(r["lx_max_tokens"] for r in rows),
            "work": {
                k: sum(r[k] for r in rows)
                for k in ("words", "sentences", "paragraphs")
                if k in full.names
            },
            "missing": int(full.missing.sum()),
        }
    cross = {k: controls["A"][k].cross(controls["B"][k]) for k in PROFILES}
    last = controls["A"]["full"]
    steps = []
    for stage in STAGES:
        t = stage["tag"]
        issue = stage["issue"]
        profile = "full" if t in {"27", "30", "31", "14"} else "core"
        current = (
            controls["B"][profile]
            if t == "B"
            else collect(t, stage["revision"], resources[t], profile)
        )
        previous = last.subset(current.names)
        delta = previous.cross(current)
        check(
            set(delta["columns"]) <= ALLOWED[issue],
            f"unexplained difference at step {issue}",
        )
        steps.append({"issue": issue, **delta})
        if t == "14":
            names = sorted(set(FULL) - set(CORE))
            check(
                not current.subset(names)
                .delta(controls["B"]["full"].subset(names))
                .any(),
                "later syntax change",
            )
        last = current
    check(source(src) == (ids, info), "input changed")
    return {"input": info, "artifacts": artifacts, "cross": cross, "stages": steps}


def main(args):
    models = {"A": args.old, "B": args.new}
    resources = materialize(args.root / "snapshots", args.old, args.new)
    for src in args.inputs:
        out = args.root / src.stem
        out.mkdir(exist_ok=True)
        report = run_controls(src, out, args.bins, models, resources)
        report["revs"] = REV
        report["receipts"] = {
            p.name: sha(p) for p in sorted(out.glob("*.json")) if p.name != "seal.json"
        }
        seal = out / "seal.json"
        if seal.exists():
            check(json.loads(seal.read_text()) == report, "control changed")
        else:
            with seal.open("x") as f:
                json.dump(report, f, indent=2, sort_keys=True, allow_nan=False)
        print(src.stem, sha(seal), report["cross"]["full"]["n_changed"], flush=True)
    materialize(args.root / "snapshots", args.old, args.new)


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    for k in ("root", "bins", "old", "new"):
        cli.add_argument(k, type=Path)
    cli.add_argument("inputs", type=Path, nargs="+")
    main(cli.parse_args())
