"""Reconstruct the per-issue sequence from independently built executables."""

import argparse
import json
from pathlib import Path

import pyarrow.parquet as pq
from boundaries import sha
from collect import command, execute, model_hashes
from panel import check_inputs, draw, inventory, parts, require, table
from trajectory import BRIDGE, PATTERNS_9, STAGES, expected_resources


def materialize(root, old, new):
    files = {}
    for folder, key in [(old, "A"), (new, "B")]:
        expected = inventory(key)
        require(model_hashes(folder) == expected, f"resource mismatch on side {key}")
        files.update({(k, h): (folder / k).resolve() for k, h in expected.items()})
    root.mkdir(parents=True, exist_ok=True)
    fix = root / "operators.json"
    if not fix.exists():
        patterns = json.loads((old / "patterns.json").read_text())
        patterns["patterns"] = json.loads((new / "patterns.json").read_text())[
            "patterns"
        ]
        with fix.open("x") as f:
            json.dump(patterns, f, ensure_ascii=False)
    require(sha(fix) == PATTERNS_9, "operators unexpectedly changed another inventory")
    files["patterns.json", PATTERNS_9] = fix.resolve()
    resources = {}
    for stage in STAGES:
        tag = stage["tag"]
        folder = root / tag
        folder.mkdir(exist_ok=True)
        for key, h in expected_resources(tag).items():
            dest = folder / key
            if not dest.exists():
                dest.symlink_to(files[key, h])
            require(dest.resolve() == files[key, h], "wrong model link")
        resources[tag] = folder
    return resources


def run(src, dst, ids, exe, resources, profile, config):
    save = dst.with_suffix(".json")
    log = dst.with_suffix(".log")
    dst.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    cmd = command(exe, resources, src, dst, profile, True)
    config.update(cmd=cmd, n=len(ids), exe=sha(exe), profile=profile)
    if save.exists():
        previous = json.loads(save.read_text())
        require(
            all(previous[k] == v for k, v in config.items())
            and previous["output"] == sha(dst)
            and previous["log"] == sha(log),
            "different replay inputs or output",
        )
        return
    elapsed = execute(cmd, log, False)
    table(dst, ids, profile)
    require(sha(exe) == config["exe"], "executable changed")
    config.update(output=sha(dst), elapsed=elapsed, log=sha(log))
    with save.open("x") as f:
        json.dump(config, f, indent=2)
    print(dst.name, len(ids), round(elapsed, 1), flush=True)


def main(args):
    root = args.root
    work = root / "analysis"
    resources = materialize(work / "snapshots", args.old, args.new)
    for label, group in parts(draw(root / "data")):
        src = root / "data" / (label + ".parquet")
        ids = check_inputs(src, group)
        h = sha(src)
        for stage in STAGES[:-1]:
            tag = stage["tag"]
            dest = work / ("bridge" if tag in BRIDGE else "chain")
            dst = dest / (label.removeprefix("main-") + "-before" + tag + ".parquet")
            profile = "full" if tag in {"27", "30", "31", "14"} else "core"
            config = {
                "src": h,
                "rev": stage["revision"],
                "models": expected_resources(tag),
            }
            run(
                src,
                dst,
                ids,
                args.bins / stage["revision"][:7],
                resources[tag],
                profile,
                config,
            )
        subset = work / "boundaries" / (label + ".parquet")
        matched = pq.read_table(subset, columns=["document_id"])[0].to_pylist()
        require(set(matched) <= set(ids), "invalid subset for #25")
        for tag in ("25", "26"):
            dst = work / "boundaries" / f"{label}-only{tag}.parquet"
            run(
                subset,
                dst,
                matched,
                args.bins / ("only" + tag),
                args.old,
                "full",
                {"input": sha(subset), "models": inventory("A")},
            )
        require(sha(src) == h, "dataset changed during replay")
    materialize(work / "snapshots", args.old, args.new)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "bins", "old", "new"):
        cli.add_argument(name, type=Path)
    main(cli.parse_args())
