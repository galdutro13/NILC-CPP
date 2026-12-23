"""Aggregate completed trials only, including the CPU controls under load."""

import statistics as stats
import csv
from collections import defaultdict
from pathlib import Path

root = Path("reports")
times = {
    line.split()[0]: line.split()
    for line in (root / "benchmarks.txt").read_text().splitlines()
}
groups = defaultdict(list)
for r in csv.DictReader((root / "gpu.csv").open()):
    if r["status"] == "passed":
        groups[r["profile"], int(r["count"])].append(
            (r["run"], float(r["avg_util_pct"]), int(r["peak_MiB"]))
        )
for line in (root / "concurrent.txt").read_text().splitlines():
    profile, trial, run = line.split()
    groups[profile, 0].append((run, 0, 0))
assert len(groups) == 8
with (root / "gpu-summary.csv").open("w") as f:
    writer = csv.writer(f, lineterminator="\n")
    writer.writerow(
        "profile threads GPUs wall_min wall_median wall_max docs_s RSS_peak_GiB median_avg_GPU_pct device_peak_MiB".split()
    )
    for (profile, count), group in sorted(groups.items()):
        assert len(group) == len(set(x[0] for x in group)) == 3
        rows = [times[name] for name, u, m in group]
        threads = 8 if profile == "core" else 12
        assert all(int(r[2]) == threads and int(r[3]) == 5000 for r in rows)
        wall = [float(r[6]) for r in rows]
        writer.writerow(
            [
                profile,
                threads,
                count,
                min(wall),
                stats.median(wall),
                max(wall),
                round(5000 / stats.median(wall), 3),
                round(max(int(r[7]) for r in rows) / 1048576, 3),
                round(stats.median(u for _, u, _ in group), 3) if count else "",
                max(m for _, _, m in group) if count else "",
            ]
        )
