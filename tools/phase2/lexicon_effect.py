"""Count differences caused by switching the resource capture in a paired run."""

import argparse
import csv
import json
import pathlib

import numpy as np
import pyarrow.parquet as pq
from signoff import checked_name
from trial import CORE, D, Q, compare, digest


def inspect(label):
    raw = json.loads((Q / "state" / (label + ".json")).read_text())["record"]
    if (
        raw["label"] != label
        or raw["different"]
        or raw["compared"] != raw["rows"] * len(CORE)
    ):
        raise ValueError("select a verified run")
    settings = json.loads(raw.pop("extra"))
    index_sha = settings.pop("index_sha")
    settings.pop("against")
    fields = (
        "fold",
        "threads",
        "batch",
        "prefetch",
        "devices",
        "binary_sha256",
        "input_sha256",
        "rows",
    )
    return {key: raw[key] for key in fields}, settings, index_sha


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("report", "historical", "vacuum"):
        cli.add_argument(arg, type=checked_name)
    options = cli.parse_args()
    root = pathlib.Path("reports/phase2")
    environment = json.loads((root / "environment.json").read_text())["production"]
    info, params, history = inspect(options.historical)
    other, settings, vacuum = inspect(options.vacuum)
    if (
        info != other
        or params != settings
        or info["devices"]
        or info["binary_sha256"] != environment["cli_sha256"]
        or not environment["historical_index_sha256"].startswith(history)
        or not environment["vacuum_index_sha256"].startswith(vacuum)
    ):
        raise ValueError("select paired CPU trials from the release")
    source = D / "data" / (info["fold"] + ".parquet")
    if digest(source) != info["input_sha256"]:
        raise ValueError("input changed")
    paths = [Q / "out" / s for s in (options.historical, options.vacuum)]
    n, discrepancies = compare(source, *paths)
    if n != info["rows"]:
        raise ValueError("number of rows changed")
    mask = np.zeros(n, dtype=bool)
    if discrepancies:
        left, right = [
            pq.read_table(p, columns=list(discrepancies), use_threads=False)
            for p in paths
        ]
        for k, v in discrepancies.items():
            a, b = left[k], right[k]
            x, y = a.to_numpy(), b.to_numpy()
            diff = ~((x == y) | (np.isnan(x) & np.isnan(y))) | (
                a.is_null().to_numpy() != b.is_null().to_numpy()
            )
            if int(diff.sum()) != v:
                raise ValueError(k)
            mask |= diff
    with (root / (options.report + ".csv")).open("w") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["metric", "documents", "different"])
        writer.writerows((k, n, discrepancies.get(k, 0)) for k in CORE)
    info.update(
        historical=options.historical,
        vacuum=options.vacuum,
        different_metrics=len(discrepancies),
        different_cells=sum(discrepancies.values()),
        different_docs=int(mask.sum()),
        historical_output_sha256=digest(paths[0]),
        vacuum_output_sha256=digest(paths[1]),
    )
    (root / (options.report + ".json")).write_text(json.dumps(info, indent=2) + "\n")
    print(n, info["different_docs"], info["different_metrics"], info["different_cells"])


if __name__ == "__main__":
    main()
