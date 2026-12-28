"""Tabulate exposure and actual LX changes against the whole frozen pt-BR frame."""

import argparse
import csv
import json
from bisect import bisect_left
from collections import Counter
from pathlib import Path

import carolina
import pyarrow.parquet as pq
from lx_reference import authenticated
from panel import AUX, LX, REPORTS, require, same


def categories(meta):
    return {
        "band": str(bisect_left((213, 2888, 90896), meta["length"])),
        "source": meta["source"],
        "genre": meta["genre"],
    }


def reported(path):
    result = {}
    with path.open(newline="") as src:
        for row in csv.DictReader(src):
            level = row["level"]
            if level not in {"band", "source", "genre"} or row["profile"] != "full":
                continue
            key = (level, row[level])
            require(key not in result, "repeated population group")
            result[key] = int(row["N"])
    return result


def sizes(frame, covered):
    # The survey reports estimates only above its minimum sample count.
    # A census needs the complete denominator, even for the smallest genres.
    cols = ["uid", "genre", "source", "length", "text_sha"]
    rows = pq.read_table(frame, columns=cols).to_pylist()
    carolina.validate("frame", rows)
    selected = {row["uid"]: row for row in covered}
    require(len(selected) == len(covered), "duplicate case")
    result = Counter()
    for row in rows:
        result.update(categories(row).items())
        data = selected.pop(row["uid"], None)
        if data is not None:
            require(all(row[k] == data[k] for k in cols), "inconsistent exposure")
    require(not selected, "input outside the frame")
    for key, size in reported(REPORTS / "carolina/groups.csv").items():
        require(result[key] == size, "disagreement with the sampling frame")
    return result


FIELDS = ("exposed", "with_200b", "with_2060", "changed", "cells", "audit", "status")


def tabulate(meta, scores, frame, denominators):
    by_group = {k: Counter() for k in denominators}
    for info, (a, b) in zip(meta, scores, strict=True):
        n = sum(not same(a[k], b[k]) for k in LX)
        stats = {
            "exposed": 1,
            "with_200b": int("\u200b" in info["text"]),
            "with_2060": int("\u2060" in info["text"]),
            "changed": int(n > 0),
            "cells": n,
            "audit": int(any(a[k] != b[k] for k in AUX)),
            "status": int(any((a[k] is None) != (b[k] is None) for k in LX)),
        }
        for key in categories(info).items():
            by_group[key].update(stats)
    total = frame["frame"]
    expected = {
        "exposed": total["n"],
        "with_200b": total["marks"]["U+200B"],
        "with_2060": total["marks"]["U+2060"],
        "changed": frame["changed_documents"],
        "cells": frame["changed_cells"],
        "audit": frame["changed_audit_documents"],
        "status": frame["changed_status_documents"],
    }
    require(not total["marks"]["U+180E"], "new frame")
    for dimension in ("band", "genre", "source"):
        keys = [k for k in by_group if k[0] == dimension]
        require(sum(denominators[k] for k in keys) == total["size"], "population total")
        for field in FIELDS:
            require(sum(by_group[k][field] for k in keys) == expected[field], field)
    for key, data in sorted(by_group.items()):
        size = denominators[key]
        require(
            0 <= data["changed"] <= data["exposed"] <= size and size > 0,
            "invalid rates",
        )
        yield {
            "dimension": key[0],
            "group": key[1],
            "eligible": size,
            **{name: data[name] for name in FIELDS},
            "changed_per_eligible": data["changed"] / size,
            "changed_per_exposed": data["changed"] / data["exposed"]
            if data["exposed"]
            else None,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("frame", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    metadata, native = authenticated(args.work)
    frame = json.loads((args.work / "comparison.json").read_text())
    rows = list(tabulate(metadata, native, frame, sizes(args.frame, metadata)))
    with args.output.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "groups", len(metadata), "documents")
