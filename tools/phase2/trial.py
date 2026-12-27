"""Run and verify complete core extracts. All document-level data stay on scratch."""

from __future__ import annotations

import argparse
import csv
import fcntl
import json
import os
import pathlib
import re
import shlex
import signal
import subprocess
import time

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

from provenance import digest, inventory, seal, sidecar, verify

pa.set_cpu_count(2)
D = pathlib.Path(os.environ["D"])
Q = pathlib.Path(os.environ.get("Q", D / "phase2"))
CORE = sorted(pathlib.Path("tools/core").read_text().strip().split(","))
assert len(set(CORE)) == len(CORE) == 145


def compare(source, baseline, output, label=None, *, metrics=CORE):
    """Check every row, column and value. Null, +/-infinity and NaN are distinct."""
    ids = pq.read_table(source, columns=["document_id"], use_threads=False)[0]
    if ids.null_count or not len(ids):
        raise ValueError("empty or null IDs")
    files = [pq.read_table(path, use_threads=False) for path in (baseline, output)]
    for table in files:
        if (
            table.column_names != ["document_id", *metrics]
            or any(table.schema.field(k).type != pa.float64() for k in metrics)
            or not ids.equals(table[0])
        ):
            raise ValueError("schema, length or order mismatch")
    differences = {}
    diagnostics = []
    summaries = []
    for name in metrics:
        a, b = [table[name] for table in files]
        x, y = a.to_numpy(), b.to_numpy()
        null_a, null_b = a.is_null().to_numpy(), b.is_null().to_numpy()
        eq = ((x == y) | (np.isnan(x) & np.isnan(y))) & (null_a == null_b)
        count = int(len(x) - np.sum(eq))
        if count:
            differences[name] = count
            for i in np.flatnonzero(~eq)[:100]:
                diagnostics.append([int(i), name, a[int(i)].as_py(), b[int(i)].as_py()])
        summaries.append(
            [
                name,
                len(ids),
                len(ids) - count,
                count,
                int(np.sum(null_b)),
                int(np.sum(np.isnan(y) & ~null_b)),
            ]
        )
    if label:
        (Q / "state" / f"{label}.diff").write_text(json.dumps(diagnostics))
        with (Q / "state" / f"{label}.csv").open("w") as dest:
            w = csv.writer(dest, lineterminator="\n")
            w.writerow(["metric", "rows", "matched", "different", "null", "nan"])
            w.writerows(summaries)
    return len(ids), differences


def accelerators():
    cmd = [
        "nvidia-smi",
        "--query-gpu=index,memory.used,utilization.gpu,power.draw,temperature.gpu",
        "--format=csv,noheader,nounits",
    ]
    raw = subprocess.check_output(cmd, text=True)
    return {k.strip(): [float(s) for s in v] for k, *v in csv.reader(raw.splitlines())}


def trial(args, fold, rep, *, profile="core", preview=False):
    if profile == "core":
        metrics = CORE
    elif profile == "full":
        metrics = sorted(pathlib.Path("tools/profile").read_text().strip().split(","))
        if len(set(metrics)) != 152 or len(metrics) != 152:
            raise ValueError("invalid full profile")
    else:
        raise ValueError(profile)
    exe = pathlib.Path(args.exe)
    inp = D / "data" / (fold + ".parquet")
    devices = args.devices.split(",") if args.devices else []
    label = f"{args.tag}-{fold}-{args.threads}-{rep}-{time.time_ns()}"
    stamp = Q / "state" / label
    out = Q / "out" / label
    baseline = Q / "out" / f"{args.against}-{fold}"
    if (
        not preview
        and args.freeze
        and (baseline.exists() or sidecar(baseline).exists())
    ):
        raise FileExistsError(baseline)
    if not preview and not baseline.exists() and not args.freeze:
        raise FileNotFoundError(baseline)
    cpu = args.cpus or f"2-{max(3, 1 + args.threads)}"
    cmd = [
        "taskset",
        "-c",
        cpu,
        str(exe),
        "extract",
        "--threads",
        str(args.threads),
        "--profile",
        profile,
        "--models",
        str(args.models),
        "--input",
        str(inp),
        "--output",
        str(out),
        "--batch-size",
        str(args.batch),
        "--prefetch",
        str(args.prefetch),
    ]
    if args.index:
        cmd += ["--index", str(args.index)]
    if args.span_solver:
        cmd += ["--span-solver", args.span_solver]
    if devices:
        cmd += ["--devices", args.devices]
    if preview:
        return cmd
    env = os.environ.copy()
    if not args.quiet:
        env["NILC_TIMING"] = "1"
    if args.sample:
        cmd[3:3] = ["env", f"LD_PRELOAD={Q}/bin/sample.so", f"NILC_SAMPLE={stamp}.raw"]
    settings = {
        k: v
        for k, v in env.items()
        if k.startswith(("NILC_", "OMP_", "OPENBLAS_", "GOMP_"))
    }
    if args.against != "init":
        settings["against"] = args.against
    if args.index:
        settings["index"] = pathlib.Path(args.index).name
        settings["index_sha"] = digest(pathlib.Path(args.index))[:20]
    if args.span_solver:
        settings["span_solver"] = args.span_solver
    record = {
        "label": label,
        "tag": args.tag,
        "fold": fold,
        "rep": rep,
        "threads": args.threads,
        "cpus": cpu,
        "batch": args.batch,
        "prefetch": args.prefetch,
        "devices": args.devices,
        "binary_sha256": digest(exe),
        "input_sha256": digest(inp),
        "extra": json.dumps(settings, sort_keys=True),
        "load1": os.getloadavg()[0],
    }
    if not args.freeze:
        previous = verify(baseline, inp, "cpp", profile)
    else:
        resources = inventory(args.models)
        index_sha = digest(args.index) if args.index else None
    if devices:
        # Utilization reports a trailing interval. A finished trial can
        # still contribute a busy sample after it has freed all memory.
        for _ in range(8):
            stats = accelerators()
            if any(stats[d][0] > 512 for d in devices):
                raise SystemExit("device has allocated memory, skipping trial")
            if all(stats[d][1] == 0 for d in devices):
                break
            time.sleep(0.25)
        else:
            raise SystemExit("device in use, skipping trial")
    log = pathlib.Path(str(stamp) + ".log")
    samples = []
    begin = time.perf_counter()
    with log.open("w") as f:
        proc = subprocess.Popen(
            ["/usr/bin/time", "-f", "resources %U %S %M", *cmd],
            stdout=f,
            stderr=f,
            env=env,
            start_new_session=True,
        )
        try:
            if devices:
                while proc.poll() is None:
                    try:
                        proc.wait(timeout=0.25)
                    except subprocess.TimeoutExpired:
                        st = accelerators()
                        samples.append([st[d] for d in devices])
                        if any(st[d][0] > args.gpu_limit for d in devices):
                            raise RuntimeError("GPU memory busy, giving way")
            code = proc.wait()
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait()
    wall = time.perf_counter() - begin
    raw = log.read_text()
    if code:
        print(raw[-1000:])
        raise RuntimeError("extract failed")
    if digest(exe) != record["binary_sha256"] or digest(inp) != record["input_sha256"]:
        raise ValueError("binary or input changed during trial")
    if args.freeze:
        if resources != inventory(args.models) or (
            args.index and digest(args.index) != index_sha
        ):
            raise ValueError("model resources changed during trial")
        n, diff = compare(inp, out, out, label, metrics=metrics)
        os.link(out, baseline)
        out.unlink()
        out = baseline
        seal(
            out,
            inp,
            "cpp",
            profile,
            {**record, "models": resources, "index": index_sha, "command": cmd},
        )
    else:
        n, diff = compare(inp, baseline, out, label, metrics=metrics)
        if previous != verify(baseline, inp, "cpp", profile):
            raise ValueError("baseline changed during trial")
    m = re.search(r"resources (\S+) (\S+) (\S+)", raw)
    user, sys, rss = map(float, m.groups())
    find = lambda key: (
        float(m[1])
        if (m := re.search(r"(?:^| )" + key + r"=([0-9.e+-]+)", raw, re.MULTILINE))
        else None
    )
    cli = re.search(r"^(\d+) ([0-9.e+-]+) ([0-9.e+-]+)$", raw, re.MULTILINE)
    if int(cli[1]) != n:
        raise RuntimeError("count mismatch")
    elapsed = float(cli[2])
    startup = find("startup")
    record.update(
        rows=n,
        wall_s=round(wall, 6),
        rate=round(n / wall, 3),
        user_s=user,
        sys_s=sys,
        rss_KiB=int(rss),
        cli_s=elapsed,
        loaded_rate=round(n / (elapsed - startup), 3) if startup is not None else None,
        compared=0 if args.freeze else n * len(metrics),
        different=sum(diff.values()),
        sampled=int(args.sample),
    )
    for key in ["startup", "batch_work", "other", "text", "kenlm", "nlpnet", "metrics"]:
        record[key] = find(key)
    record.update(
        gpu_samples=len(samples), gpu_peak_mib=None, gpu_util=None, gpu_w=None
    )
    if samples:
        a = np.array(samples)
        record.update(
            gpu_peak_mib=a[:, :, 0].max(),
            gpu_util=round(a[:, :, 1].mean(), 2),
            gpu_w=round(a[:, :, 2].sum(axis=1).mean(), 2),
        )
    with open(str(stamp) + ".json", "w") as f:
        json.dump(
            {
                "cmd": shlex.join(cmd),
                "record": record,
                "gpu": samples,
                "differences": diff,
            },
            f,
            indent=2,
        )
    with open(args.csv, "a") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        f.seek(0, 2)
        writer = csv.DictWriter(f, list(record), lineterminator="\n")
        if not f.tell():
            writer.writeheader()
        writer.writerow(record)
    print(
        f"{label}: {n} docs, {wall:.4f} s, {n / wall:.1f}/s, loaded {record['loaded_rate']}/s, {user + sys:.2f} CPU-s, {int(rss / 1024)} MiB, diff {diff}",
        flush=True,
    )
    if diff and not args.continue_on_diff:
        raise SystemExit(1)
    if not diff and not args.freeze and not args.keep:
        out.unlink()
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("folds", nargs="+")
    parser.add_argument("--threads", type=int, default=28)
    parser.add_argument("--cpus")
    parser.add_argument("--devices", default="")
    parser.add_argument(
        "--gpu-limit",
        type=float,
        default=3000,
        help="yield when any selected GPU exceeds this many MiB",
    )
    parser.add_argument("--batch", type=int, default=2048)
    parser.add_argument("--prefetch", type=int, choices=(0, 1), default=0)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--keep", action="store_true")
    parser.add_argument("--sample", action="store_true")
    parser.add_argument(
        "--quiet", action="store_true", help="disable diagnostic timers"
    )
    parser.add_argument("--continue-on-diff", action="store_true")
    parser.add_argument(
        "--freeze", action="store_true", help="write baseline for a new fold"
    )
    parser.add_argument("--against", default="init", help="prefix of reference outputs")
    parser.add_argument("--index")
    parser.add_argument("--span-solver", choices=["adaptive", "reference"])
    parser.add_argument("--models", default=D / "models")
    parser.add_argument("--exe", default=Q / "build" / "nilc-cpp")
    parser.add_argument("--csv", default=Q / "state" / "trials.csv")
    args = parser.parse_args()
    if any(
        not re.fullmatch("[a-zA-Z0-9_-]+", name)
        for name in [args.tag, args.against, *args.folds]
    ):
        raise ValueError("invalid identifier")
    for part in ["out", "state"]:
        (Q / part).mkdir(parents=True, exist_ok=True)
    for rep in range(args.repeat):
        for fold in args.folds:
            trial(args, fold, rep)
