"""Repeat the published machine-wide core benchmark on a reserved host.

Run with --dry-run first. The pinned layouts assume 32 physical cores numbered
0..31 and their 32 SMT siblings numbered 32..63, and four idle CUDA devices.
Each trial checks the whole output against an existing control in Q/out.
"""

import argparse
import os
import pathlib
import shlex
import subprocess
import sys

from signoff import checked_name
from trial import D, Q


def commands(args):
    paired = args.panel == "vacuum"
    fold = "p2scale" if args.panel == "scale" else "p2million"
    if args.panel == "scale":
        configs = [(n, 0) for n in (8, 16, 20, 32, 64)]
        configs.extend((64, g) for g in (1, 2, 4))
    else:
        configs = [(64, g) for g in (0, 4, 2, 1)]
        if not paired:
            configs.insert(0, (20, 0))
    models = Q / "models-vacuum" if paired else D / "models"
    index = (models if paired else Q / "models") / "core.idx"
    for iteration in range(3):
        for threads, cards in reversed(configs) if iteration == 1 else configs:
            target = f"gpu{cards}t{threads}" if cards else f"cpu{threads}"
            tag = args.prefix + ("-v" if paired else "-") + target
            cpu = "8-27" if threads == 20 else f"0-{threads - 1}"
            cmd = [
                sys.executable,
                "tools/phase2/trial.py",
                tag,
                fold,
                "--exe",
                str(args.exe),
                "--threads",
                str(threads),
                "--cpus",
                cpu,
                "--models",
                str(models),
                "--index",
                str(index),
                "--against",
                args.against,
                "--prefetch",
                "1",
                "--batch",
                "8192",
            ]
            if cards:
                cmd.extend(["--devices", ",".join(map(str, range(cards)))])
            cmd.extend(["--gpu-limit", "4300"])
            if iteration == 0:
                cmd.append("--keep")
            yield cmd


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", choices=("million", "scale", "vacuum"))
    parser.add_argument("--prefix", required=True, type=checked_name)
    parser.add_argument("--against", required=True, type=checked_name)
    parser.add_argument("--exe", type=pathlib.Path, default=Q / "build/nilc-cpp")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not args.dry_run and not set(range(64)).issubset(os.sched_getaffinity(0)):
        parser.error("the requested CPU layout is unavailable")
    for cmd in commands(args):
        print(shlex.join(cmd), flush=True)
        if not args.dry_run:
            subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
