"""Validate and publish aggregate-only performance records from local trials."""

import csv
import json
import pathlib
import os
import re

from trial import Q, CORE

reports = pathlib.Path("reports/phase2")
records = []
seen = set()
for row in csv.DictReader((Q / "state/trials.csv").open()):
    key = row["label"]
    if not re.fullmatch("[a-zA-Z0-9_-]+", key) or key in seen:
        raise ValueError(key)
    seen.add(key)
    state = Q / "state" / key
    data = json.loads(state.with_suffix(".json").read_text())
    stored = data["record"]
    for col, value in stored.items():
        if ("" if value is None else str(value)) != row[col]:
            raise ValueError((key, col))
    metrics = list(csv.DictReader(state.with_suffix(".csv").open()))
    count = int(row["rows"])
    assert [m["metric"] for m in metrics] == CORE
    assert all(int(m["matched"]) + int(m["different"]) == count for m in metrics)
    assert sum(int(m["different"]) for m in metrics) == int(row["different"])
    assert int(row["compared"]) in (0, count * len(CORE))
    # Never publish contents of .diff or the command with local paths.
    settings = json.loads(row["extra"])
    if any("/" in str(x) or len(str(x)) > 60 for x in settings.values()):
        raise ValueError(f"review local settings of {key}")
    gpu = data.get("gpu", [])
    row.update(
        reference=settings.pop("against", "init") if int(row["compared"]) else "freeze",
        index=settings.pop("index", ""),
        cpu_s=round(sum(float(row.get(k) or 0) for k in ("user_s", "sys_s")), 3),
    )
    row["extra"] = json.dumps(settings, sort_keys=True, separators=(",", ":"))
    row["gpu_peak_w"] = (
        round(max(sum(g[2] for g in sample) for sample in gpu), 2) if gpu else ""
    )
    records.append(row)
assert records
path = reports / "experiments.csv"
tmp = path.with_suffix(".tmp")
with tmp.open("w") as dest:
    w = csv.DictWriter(dest, records[0].keys(), lineterminator="\n")
    w.writeheader()
    w.writerows(records)
os.replace(tmp, path)
print(len(records), "trials")
