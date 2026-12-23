"""Validate and publish aggregate-only performance records from local trials."""

import argparse
import csv
import json
import os
import pathlib
import re
import shlex

from trial import CORE, D, Q

reports = pathlib.Path("reports/phase2")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--prefix", help="only this benchmark label and its variants")
options = parser.parse_args()
if options.prefix and not re.fullmatch(r"[a-zA-Z0-9_-]+", options.prefix):
    parser.error("invalid label")
records = []
seen = set()
for row in csv.DictReader((Q / "state/trials.csv").open()):
    if options.prefix and not row["tag"].startswith(options.prefix + "-"):
        continue
    key = row["label"]
    if not re.fullmatch("[a-zA-Z0-9_-]+", key) or key in seen:
        raise ValueError(key)
    seen.add(key)
    state = Q / "state" / key
    data = json.loads(state.with_suffix(".json").read_text())
    command = shlex.split(data["cmd"])
    models = pathlib.Path(command[command.index("--models") + 1]).resolve()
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
    # This is a wall interval contained in batch_work. In particular it
    # must not be added to the per-worker times in text, kenlm, etc.
    log = state.with_suffix(".log")
    match = (
        re.search(r"\brun_check_wall=([\deE.+-]+)", log.read_text())
        if log.is_file()
        else None
    )
    row["run_check_wall"] = float(match[1]) if match else ""
    # Keep paths private. The name describes the campaign directory,
    # not a guarantee about its contents. Check the resource manifests.
    row["model_set"] = {
        (D / "models").resolve(): "historical",
        (Q / "models-vacuum").resolve(): "vacuum",
    }.get(models, "custom")
    records.append(row)
assert records
reports.mkdir(parents=True, exist_ok=True)
path = reports / ((options.prefix + "-" if options.prefix else "") + "experiments.csv")
tmp = path.with_suffix(".tmp")
with tmp.open("w") as dest:
    w = csv.DictWriter(dest, records[0].keys(), lineterminator="\n")
    w.writeheader()
    w.writerows(records)
os.replace(tmp, path)
print(len(records), "trials")
