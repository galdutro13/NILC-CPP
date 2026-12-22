"""Aggregate the standalone parser timings by sentence size."""

import sys, csv
from collections import defaultdict

rows = defaultdict(lambda: [0] * 7)
for line in sys.stdin:
    n, *times = map(float, line.split())
    assert len(times) == 6
    bucket = next(
        b for b in [8, 16, 32, 64, 96, 128, 190, 300, 700, float("inf")] if n <= b
    )
    r = rows[bucket]
    r[0] += 1
    for i, t in enumerate(times):
        r[i + 1] += t
w = csv.writer(sys.stdout, lineterminator="\n")
w.writerow(
    [
        "max_positions",
        "n",
        "setup_s",
        "inside_s",
        "outside_s",
        "dependency_s",
        "agenda_s",
        "tree_s",
    ]
)
for b in sorted(rows):
    w.writerow([b, rows[b][0], *(round(t, 6) for t in rows[b][1:])])
