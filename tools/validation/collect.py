"""Run one frozen native build or resource counterfactual on the private panels."""

import argparse
import json
import os
import subprocess
import time
from pathlib import Path

from boundaries import sha
from panel import (
    REV,
    check_inputs,
    diagnostic_inventory,
    draw,
    inventory,
    parts,
    require,
    table,
)


def model_hashes(models):
    return {path.name: sha(path) for path in sorted(models.iterdir()) if path.is_file()}


def command(exe, models, source, target, profile, serial):
    heavy = "extreme" in source.stem
    return [
        str(exe),
        "extract",
        "--models",
        str(models),
        "--threads",
        "1" if serial or heavy else "4",
        "--input",
        str(source),
        "--output",
        str(target),
        "--profile",
        profile,
        "--batch-size",
        "1" if heavy else "16",
        "--prefetch",
        "0",
    ] + (["--audit", "1"] if profile == "full" else [])


def execute(cmd, log, trace):
    env = {k: v for k, v in os.environ.items() if not k.startswith("NILC_")}
    env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    if trace:
        env["NILC_TRACE"] = "1"
    with log.open("xb") as stream:
        start = time.monotonic()
        subprocess.run(
            cmd, stdout=subprocess.DEVNULL, stderr=stream, env=env, check=True
        )
        return time.monotonic() - start


def collect(root, mode, exe, models):
    meta = draw(root / "data")
    check_inputs(root / "data/main.parquet", meta)
    trace = mode in ("binary", "counters")
    expected = diagnostic_inventory(mode) if trace else inventory(mode)
    require(model_hashes(models) == expected, "model manifest mismatch")
    frozen = sha(exe)
    for label, group in parts(meta):
        src = root / "data" / (label + ".parquet")
        ids = check_inputs(src, group)
        for profile in ["core"] if trace else ("core", "full"):
            if trace:
                base = root / "analysis" / mode
                dst = base / (label + ".parquet")
                save = base / (label + ".json")
                log = base / (label + ".trace")
            else:
                stem = f"{label}-{mode}-{profile}"
                dst = root / "results" / (stem + ".parquet")
                save = root / "state" / (dst.name + ".json")
                log = root / "logs" / (stem + ".log")
            for p in (save, dst, log):
                p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            cmd = command(exe, models, src, dst, profile, trace)
            config = {
                "cmd": cmd,
                "models": expected,
                "exe": frozen,
                "n": len(ids),
                "profile": profile,
                "rev": REV["B" if trace else mode],
                "input" if trace else "input_sha256": sha(src),
            }
            if save.exists():
                prior = json.loads(save.read_text())
                require(
                    all(prior[k] == v for k, v in config.items())
                    and prior["out" if trace else "output"] == sha(dst)
                    and prior["trace" if trace else "log"] == sha(log),
                    "stale result",
                )
                continue
            elapsed = execute(cmd, log, trace)
            require(
                sha(exe) == frozen
                and sha(src) == config["input" if trace else "input_sha256"],
                "changed input or program",
            )
            table(dst, ids, profile)
            config.update(
                {
                    "seconds": elapsed,
                    "out" if trace else "output": sha(dst),
                    "trace" if trace else "log": sha(log),
                }
            )
            with save.open("x") as f:
                json.dump(config, f, indent=2)
            print(mode, label, profile, len(ids), flush=True)
    require(
        model_hashes(models) == expected and sha(exe) == frozen,
        "resources changed during extraction",
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("workspace", type=Path)
    cli.add_argument("mode", choices=["A", "B", "binary", "counters"])
    cli.add_argument("executable", type=Path)
    cli.add_argument("models", type=Path)
    args = cli.parse_args()
    collect(args.workspace, args.mode, args.executable.resolve(), args.models.resolve())
