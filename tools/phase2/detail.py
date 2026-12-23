"""Summarize nested stage intervals from NILC_DETAIL=1 using aggregate data."""

import sys
import pathlib
import numpy as np

rows = []
for name in sys.argv[1:]:
    for line in pathlib.Path(name).read_text().splitlines():
        if line.startswith("detail "):
            rows.append(
                {k: float(v) for k, v in (s.split("=") for s in line.split()[1:])}
            )
print("n", len(rows))
print("field,total,p50,p95,p99,max")
for key in rows[0]:
    vals = np.array([r[key] for r in rows])
    print(
        key,
        *[f"{x:.8g}" for x in [vals.sum(), *np.quantile(vals, [0.5, 0.95, 0.99, 1])]],
        sep=",",
    )
