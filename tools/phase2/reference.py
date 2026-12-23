"""Timed run of the pinned original core extractor. Requires tools/db.sh."""

import argparse
import fcntl
import json
import os
import pathlib
import re
import statistics
import subprocess
import time

import pyarrow.parquet as pq
from trial import D, Q, digest

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("fold")
parser.add_argument("label")
parser.add_argument("--workers", type=int, default=6)
parser.add_argument("--cpus", default="2-7")
parser.add_argument(
    "--long-first", action="store_true", help="schedule by input length and punctuation"
)
parser.add_argument(
    "--resume",
    action="store_true",
    help="recover complete rows from an interrupted run with the same resources",
)
args = parser.parse_args()
if not all(re.fullmatch("[a-zA-Z0-9_-]+", x) for x in (args.fold, args.label)):
    raise ValueError("invalid fold or label")
if args.workers < 1:
    raise ValueError("positive workers required")
src = D / "data" / (args.fold + ".parquet")
target = D / "data" / (args.label + ".ref")
tmp = target.with_suffix(".ref.tmp")
stamp = Q / "state" / args.label
lock = stamp.with_suffix(".lock").open("a")
fcntl.flock(lock.fileno(), fcntl.LOCK_NB | fcntl.LOCK_EX)
if target.exists() or tmp.exists() != args.resume:
    raise FileExistsError("use a fresh target, or --resume for a prior partial file")
name = "nilc-" + args.label
env = dict(os.environ, RUNNAME=name, NILC_REF_CPUS=args.cpus)
env.pop("NILC_REF_DONE", None)
env.pop("NILC_REF_LONG", None)
if args.long_first:
    env["NILC_REF_LONG"] = "1"
metadata = {
    "fold": args.fold,
    "input_sha256": digest(src),
    "keys": digest(pathlib.Path("tools/core")),
    "image": os.environ["IMG"],
    "oracle": digest(pathlib.Path("tools/oracle.py")),
    "source": subprocess.check_output(
        ["git", "-C", os.environ["N"], "rev-parse", "HEAD"], text=True
    ).strip(),
    "long_first": args.long_first,
    "workers": args.workers,
    "cpus": args.cpus,
}
manifest = stamp.with_suffix(".reference.json")
count = offset = 0
if args.resume:
    prior = json.loads(manifest.read_text())
    if metadata != prior["settings"]:
        raise ValueError("different reference configuration")
    if subprocess.check_output(
        ["docker", "ps", "-q", "--filter", f"name=^/{name}$"], text=True
    ).strip():
        raise ValueError("reference container is still running")
    seen = set()
    done = stamp.with_suffix(".done")
    with tmp.open("rb") as src_rows, done.open("w") as dest:
        for line in src_rows:
            if not line.endswith(b"\n"):
                break
            key = json.loads(line)["id"]
            if key in seen:
                raise ValueError("duplicate reference key")
            seen.add(key)
            dest.write(json.dumps(key) + "\n")
            offset += len(line)
    count = len(seen)
    if offset != tmp.stat().st_size:
        # Only the incomplete last JSON record is discarded, after backup.
        with tmp.open("rb+") as f:
            f.seek(offset)
            stamp.with_suffix(f".tail-{time.time_ns()}").write_bytes(f.read())
            f.truncate(offset)
    env["NILC_REF_DONE"] = str(done)
    start = prior["start"]
else:
    start = time.time()
    manifest.write_text(
        json.dumps({"settings": metadata, "start": start}, indent=2) + "\n"
    )
command = [
    "taskset",
    "-c",
    args.cpus,
    "bash",
    "tools/oracle.sh",
    args.fold,
    pathlib.Path("tools/core").read_text().strip(),
    str(args.workers),
    args.label,
]
memory = cpu = 0
mode = "a" if args.resume else "w"
with (
    stamp.with_suffix(".progress").open(mode) as prog,
    stamp.with_suffix(".log").open(mode) as log,
):
    run = subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT)
    while run.poll() is None:
        try:
            run.wait(timeout=5)
        except subprocess.TimeoutExpired:
            stat = subprocess.run(
                [
                    "docker",
                    "exec",
                    name,
                    "sh",
                    "-c",
                    "cat /sys/fs/cgroup/memory.peak /sys/fs/cgroup/cpu.stat",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            if stat.returncode == 0:
                lines = stat.stdout.splitlines()
                memory = max(memory, int(lines[0]))
                cpu = max(
                    cpu,
                    int(
                        next(l.split()[1] for l in lines if l.startswith("usage_usec "))
                    ),
                )
            if tmp.is_file():
                try:
                    with tmp.open("rb") as f:
                        f.seek(offset)
                        while chunk := f.read(1 << 20):
                            count += chunk.count(b"\n")
                            offset += len(chunk)
                except FileNotFoundError:
                    continue
                print(int(time.time()), count, memory, cpu, file=prog, flush=True)
    if run.returncode != 0:
        raise RuntimeError(f"original failed, see {stamp}.log")
end = time.time()
ids = pq.read_table(src, columns=["document_id"])[0].to_pylist()
seen = set()
elapsed = []
errors = 0
with target.open() as f:
    for line in f:
        r = json.loads(line)
        seen.add(r["id"])
        elapsed.append(r["seconds"])
        errors += int("values" not in r)
if set(ids) != seen or len(ids) != len(seen) or len(ids) != len(elapsed):
    raise RuntimeError("partial reference")
data = {
    "fold": args.fold,
    "label": args.label,
    "cpus": args.cpus,
    "workers": args.workers,
    "input_sha256": metadata["input_sha256"],
    "long_first": args.long_first,
    "resumed": args.resume,
    "output_sha256": digest(target),
    "docs": len(ids),
    "start": start,
    "end": end,
    "wall_s": end - start,
    "docs_per_s": len(ids) / (end - start),
    "worker_median_s": statistics.median(elapsed),
    "worker_max_s": max(elapsed),
    "worker_p95_s": (
        statistics.quantiles(elapsed, n=100, method="inclusive")[94]
        if len(elapsed) > 1
        else elapsed[0]
    ),
    "sampled_peak_bytes": memory,
    "sampled_cpu_s": cpu / 1e6,
    "failed": errors,
}
pathlib.Path(f"reports/phase2/{args.label}.json").write_text(
    json.dumps(data, indent=2) + "\n"
)
print(data)
