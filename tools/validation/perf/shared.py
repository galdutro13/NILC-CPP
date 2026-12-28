"""Create per-version controls for the supplemental equal-record experiment."""

import argparse
import json
import os
from pathlib import Path

import pyarrow.parquet as pq
from bench import controls
from collect import model_hashes
from panel import REV
from replay import run
from resources import equivalent_inventory
from signature import PROFILES, check, parquet, sha
from trajectory import ALLOWED


def main(args):
    ids, info, base, _, meta = controls(args.control, args.seal, args.src)
    resources = equivalent_inventory("A", True)
    check(model_hashes(args.converted) == resources, "lexical records")
    out = args.dest
    out.mkdir(exist_ok=True, parents=True)
    reuse = ["input.bin"] + [
        f"B-{p}.{s}" for p in PROFILES for s in ("log", "json", "parquet")
    ]
    for name in reuse:
        f = out / name
        original = (args.control / name).resolve()
        if not f.exists():
            f.symlink_to(original)
        check(f.resolve() == original, "wrong candidate")
    shared = {}
    cross = {}
    permitted = ALLOWED["15"] | ALLOWED["29"] | ALLOWED["9"] | ALLOWED["18"]
    for profile in PROFILES:
        path = out / f"A-{profile}.parquet"
        run(
            args.src,
            path,
            ids,
            args.bins / REV["A"][:7],
            args.converted,
            profile,
            {"rev": REV["A"], "src": info["sha256"], "models": resources},
        )
        a = parquet(path, profile, ids, profile == "full")
        change = base["A"][profile].cross(a)
        check(set(change["columns"]) <= permitted, "unexpected resource effect")
        shared[profile] = change
        cross[profile] = a.cross(base["B"][profile])
        if profile == "full":
            keys = [
                "lx_trees",
                "lx_omitted",
                "lx_max_tokens",
                "sentences",
                "words",
                "paragraphs",
            ]
            check(
                pq.read_table(path, columns=keys).equals(
                    pq.read_table(args.control / path.name, columns=keys)
                ),
                "syntax or segmentation change",
            )
    check(model_hashes(args.converted) == resources, "resources changed")
    report = {
        **meta,
        "shared": {"parent": args.seal, "resource_changes": shared},
        "cross": cross,
    }
    for profile in PROFILES:
        name = f"A-{profile}.json"
        report["receipts"][name] = sha(out / name)
    seal = out / "seal.json"
    if not seal.exists():
        with seal.open("x") as f:
            json.dump(report, f, indent=2, sort_keys=True, allow_nan=False)
    check(json.loads(seal.read_text()) == report, "seal changed")
    digest = sha(seal)
    controls(out, digest, args.src, True)
    print(args.src.stem, digest, cross["full"]["n_changed"], flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    os.umask(0o077)
    for arg in ("src", "control", "converted", "bins", "dest"):
        cli.add_argument(arg, type=Path)
    cli.add_argument("--seal", required=True)
    main(cli.parse_args())
