"""Launch comparison trials only on devices observed free. Never stop third-party jobs."""

import csv, os, pathlib, subprocess, time, sys, signal, statistics

root = pathlib.Path(os.environ["D"])
state = root / "state"
deadline = min(
    int((state / "start").read_text()) + 172200, time.time() + float(sys.argv[1]) * 3600
)
report = pathlib.Path("reports/gpu.csv")
done = set()
if report.exists():
    for r in csv.DictReader(report.open()):
        if r["status"] == "passed":
            done.add((r["profile"], int(r["count"]), int(r["repeat"])))
jobs = [
    (profile, count, r)
    for r in range(3)
    for profile in ("core", "full")
    for count in ([4, 2, 1] if r % 2 == 0 else [1, 2, 4])
]


def poll():
    out = subprocess.check_output(
        [
            "nvidia-smi",
            "--query-gpu=index,memory.used,utilization.gpu,power.draw",
            "--format=csv,noheader,nounits",
        ],
        text=True,
    )
    return {
        int(k): (int(m), int(u), float(p))
        for k, m, u, p in csv.reader(out.splitlines())
    }


heartbeat = 0
while time.time() < deadline and any(job not in done for job in jobs):
    stats = poll()
    free = [k for k, (m, u, p) in stats.items() if m <= 512 and u == 0]
    now = time.time()
    if now >= heartbeat:
        with (state / "gpu-watch.log").open("a") as log:
            print(int(now), len(free), len(done), stats, file=log)
        heartbeat = now + 60
    job = next((j for j in jobs if j not in done and j[1] <= len(free)), None)
    if job is None:
        time.sleep(4)
        continue
    profile, count, r = job
    ids = free[:count]
    devices = ",".join(map(str, ids))
    trial = f"cuda-{int(time.time())}-{count}"
    print(trial, devices, flush=True)
    with (state / (trial + ".log")).open("w") as log:
        proc = subprocess.Popen(
            ["bash", "tools/gpu_trial.sh", profile, devices],
            env=dict(os.environ, NILC_TIMING="1"),
            start_new_session=True,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        samples = []
        while proc.poll() is None:
            stats = poll()
            if any(stats[k][0] > 3000 for k in ids) or time.time() >= deadline:
                # Only the isolated process group started by this script.
                if proc.poll() is None:
                    os.killpg(proc.pid, signal.SIGTERM)
                proc.wait()
                break
            samples.extend(stats[k] for k in ids)
            time.sleep(0.5)
        status = proc.wait()
    if status not in (0, 77, -signal.SIGTERM):
        raise SystemExit(status)
    if status == 0:
        done.add(job)
    run = ""
    if status == 0:
        run = next(
            pathlib.Path(l).stem
            for l in (state / (trial + ".log")).read_text().splitlines()
            if l.endswith(".out")
        )
    with report.open("a") as f:
        w = csv.writer(f, lineterminator="\n")
        if not f.tell():
            w.writerow(
                [
                    "profile",
                    "count",
                    "repeat",
                    "trial",
                    "devices",
                    "status",
                    "run",
                    "samples",
                    "peak_MiB",
                    "avg_util_pct",
                    "avg_power_W",
                ]
            )
        w.writerow(
            [
                *job,
                trial,
                devices,
                "passed" if status == 0 else "busy",
                run,
                len(samples),
                max((m for m, u, p in samples), default=0),
                statistics.mean(u for m, u, p in samples) if samples else 0,
                statistics.mean(p for m, u, p in samples) if samples else 0,
            ]
        )
    if status:
        time.sleep(10)
