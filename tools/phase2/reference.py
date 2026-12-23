"""Timed run of the pinned original core extractor. Requires tools/db.sh."""

import argparse
import json
import os
import pathlib
import subprocess
import time
import statistics
import pyarrow.parquet as pq
from trial import D, Q, digest

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("fold")
parser.add_argument("label")
parser.add_argument("--workers", type=int, default=6)
parser.add_argument("--cpus", default="2-7")
args = parser.parse_args()
src = D / "data" / (args.fold + ".parquet")
target = D / "data" / (args.label + ".ref")
if target.exists() or target.with_suffix(".ref.tmp").exists():
    raise FileExistsError(target)
name = "nilc-" + args.label
env = dict(os.environ, RUNNAME=name, NILC_REF_CPUS=args.cpus)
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
stamp = Q / "state" / args.label
start = time.time()
memory = cpu = 0
with (
    stamp.with_suffix(".progress").open("w") as prog,
    stamp.with_suffix(".log").open("w") as log,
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
            tmp = target.with_suffix(".ref.tmp")
            if tmp.is_file():
                count = subprocess.run(
                    ["wc", "-l", str(tmp)], capture_output=True, text=True
                )
                if count.returncode == 0:
                    print(
                        int(time.time()),
                        count.stdout.split()[0],
                        memory,
                        cpu,
                        file=prog,
                        flush=True,
                    )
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
data = dict(
    fold=args.fold,
    label=args.label,
    cpus=args.cpus,
    workers=args.workers,
    input_sha256=digest(src),
    output_sha256=digest(target),
    docs=len(ids),
    start=start,
    end=end,
    wall_s=end - start,
    docs_per_s=len(ids) / (end - start),
    worker_median_s=statistics.median(elapsed),
    worker_max_s=max(elapsed),
    worker_p95_s=statistics.quantiles(elapsed, n=100, method="inclusive")[94],
    sampled_peak_bytes=memory,
    sampled_cpu_s=cpu / 1e6,
    failed=errors,
)
pathlib.Path(f"reports/phase2/{args.label}.json").write_text(
    json.dumps(data, indent=2) + "\n"
)
print(data)
