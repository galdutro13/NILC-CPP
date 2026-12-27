"""Pair two Linux Release builds on one input and one backend per invocation."""

import argparse
import json
import os
import platform
import re
import shlex
from pathlib import Path

import numpy as np
from trial import D, Q, digest, trial


def interval(pairs):
    """Bootstrap the median candidate/base ratio, keeping each AB pair intact."""
    a = np.asarray(pairs, dtype=float)
    if a.ndim != 2 or a.shape[1] != 2 or not np.isfinite(a).all() or (a <= 0).any():
        raise ValueError("expected positive finite rate pairs")
    ratios = a[:, 1] / a[:, 0]
    samples = np.random.default_rng(2026).choice(ratios, (10000, len(a)))
    low, high = np.quantile(np.median(samples, axis=1), [0.025, 0.975])
    verdict = "inconclusive"
    if len(a) >= 10:
        if high < 1:
            verdict = "regression"
        elif low >= 1:
            verdict = "preserved"
    return {
        "median": float(np.median(ratios)),
        "ci95": [float(low), float(high)],
        "verdict": verdict,
    }


def schedule(count):
    # Only the first unmeasured extraction creates the reference Parquet.
    yield -1, "base"
    yield -1, "candidate"
    for rep in range(count):
        for side in ("candidate", "base") if rep % 2 else ("base", "candidate"):
            yield rep, side


def summary(pairs, cuda):
    result = {}
    for metric in ("rate", "loaded_rate"):
        values = [[pair[k][metric] for k in ("base", "candidate")] for pair in pairs]
        result[metric] = interval(values)
    for side in ("base", "candidate"):
        rows = [pair[side] for pair in pairs]
        if any(r["different"] or not r["compared"] for r in rows):
            raise ValueError("invalid comparison")
        result[side] = {"peak_rss_kib": max(r["rss_KiB"] for r in rows)}
        if cuda:
            if any(not r["gpu_samples"] or not r["gpu_util"] for r in rows):
                raise ValueError("GPU activity unconfirmed; use a longer input")
            result[side]["peak_gpu_mib"] = float(max(r["gpu_peak_mib"] for r in rows))
    return result


def model_hashes(models):
    return {p.name: digest(p) for p in sorted(models.iterdir()) if p.is_file()}


def run(args):
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", args.fold) or args.pairs < 1:
        raise ValueError("invalid fold or pair count")
    if args.devices and not re.fullmatch(r"\d+(,\d+)*", args.devices):
        raise ValueError("invalid devices")
    if args.devices and "CUDA_VISIBLE_DEVICES" in os.environ:
        raise ValueError("use physical NVIDIA indices, without CUDA_VISIBLE_DEVICES")
    if not args.dry_run:
        if platform.system() != "Linux" or "Q" not in os.environ:
            raise ValueError("run on Linux and set Q to a fresh output directory")
        Q.mkdir(parents=True, exist_ok=False)
        for sub in ("state", "out"):
            (Q / sub).mkdir()
        manifest = {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "arguments": vars(args),
            "models": model_hashes(args.models),
            "binaries": {k: digest(getattr(args, k)) for k in ("base", "candidate")},
            "source": digest(D / "data" / (args.fold + ".parquet")),
            "index": digest(args.index) if args.index else None,
        }
        (Q / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str))

    results = {}
    for profile in ("core", "full"):
        pairs = [{} for _ in range(args.pairs)]
        for rep, side in schedule(args.pairs):
            options = argparse.Namespace(
                **vars(args),
                exe=getattr(args, side),
                tag=f"{profile}-{side}",
                against=f"{profile}-control",
                freeze=rep == -1 and side == "base",
                batch=8192 if profile == "core" else 2048,
                prefetch=int(profile == "core"),
                csv=Q / "state" / "trials.csv",
                span_solver=None,
                sample=False,
                quiet=False,
                keep=False,
                continue_on_diff=False,
            )
            row = trial(options, args.fold, rep, profile=profile, preview=args.dry_run)
            if args.dry_run:
                print(profile, rep, side, shlex.join(row))
                continue
            if (
                row["binary_sha256"] != manifest["binaries"][side]
                or row["input_sha256"] != manifest["source"]
            ):
                raise RuntimeError("binary or input changed during benchmark")
            if rep >= 0:
                pairs[rep][side] = row
        if not args.dry_run:
            results[profile] = summary(pairs, bool(args.devices))
    if not args.dry_run:
        if manifest["models"] != model_hashes(args.models):
            raise RuntimeError("models changed during benchmark")
        if args.index and digest(args.index) != manifest["index"]:
            raise RuntimeError("index changed during benchmark")
        report = json.dumps(results, indent=2)
        (Q / "summary.json").write_text(report)
        print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fold", help="basename in $D/data, without .parquet")
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--models", type=Path, default=D / "models")
    parser.add_argument("--index", type=Path)
    parser.add_argument("--threads", type=int, required=True)
    parser.add_argument("--cpus", required=True)
    parser.add_argument("--devices", default="")
    parser.add_argument("--gpu-limit", type=float, default=4300)
    parser.add_argument("--pairs", type=int, default=10)
    parser.add_argument("--dry-run", action="store_true")
    run(parser.parse_args())
