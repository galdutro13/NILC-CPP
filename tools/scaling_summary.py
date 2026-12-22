"""Summarize wall-clock and peak RSS. Reject missing or duplicate trials."""

import csv, statistics as stats, collections, pathlib

with open("reports/scaling.csv", "w") as dest:
    w = csv.writer(dest, lineterminator="\n")
    w.writerow(
        [
            "name",
            "threads",
            "docs",
            "wall_min",
            "wall_median",
            "wall_max",
            "median_docs_s",
            "max_RSS_GiB",
            "speedup_vs_one",
            "efficiency",
        ]
    )
    for label in ["scaleCore", "scaleFull", "longFull"]:
        rows = collections.defaultdict(list)
        for r in csv.DictReader(open("reports/" + label + ".csv")):
            rows[int(r["threads"])].append(r)
        base = None
        for n, group in sorted(rows.items()):
            assert sorted(int(r["repeat"]) for r in group) == [0, 1, 2]
            wall = [float(r["wall_s"]) for r in group]
            seconds = stats.median(wall)
            size = int(group[0]["docs"])
            if n == 1:
                base = seconds
            w.writerow(
                [
                    label,
                    n,
                    size,
                    min(wall),
                    seconds,
                    max(wall),
                    round(size / seconds, 4),
                    round(max(int(r["rss_KiB"]) for r in group) / 1048576, 4),
                    round(base / seconds, 4) if base else "",
                    round(base / (seconds * n), 4) if base else "",
                ]
            )
