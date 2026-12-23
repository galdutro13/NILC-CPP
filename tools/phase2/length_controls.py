"""Replay only the LSA filters which depend on code-point expansion.

The old controls stay immutable. The replacements are computed by the
original Python extractor. IDs for this special fold contain only the
source fold and row offset and never leave the private scratch directory.
"""

import csv
import json
import math
import os
import pathlib
import sys

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from trial import CORE, D, Q, digest

FOLDS = [
    "dev",
    "edge",
    "holdout",
    "official",
    "p2million",
    "p2oracle",
    "p2scale",
    "p2special",
    "p2test",
    "p2tune",
    "perf",
    "reserve",
    "scaleCore",
    "unicode",
]
COLS = ["lsa_all_std", "lsa_paragraph_mean", "lsa_paragraph_std"]
SAMPLE = D / "data/p2upper.parquet"
MANIFEST = Q / "state/p2upper.json"


def gather():
    # Only U+0130 among Unicode lowercasing rules in the target Python
    # runtime expands into multiple code points. Include every occurrence
    # even if the token is long or removed in preprocessing.
    rows = []
    hashes = {}
    for fold in FOLDS:
        source = D / "data" / f"{fold}.parquet"
        hashes[fold] = digest(source)
        off = 0
        for b in pq.ParquetFile(source).iter_batches(
            4096, columns=["text"], use_threads=False
        ):
            text = b.column(0)
            for j in pc.indices_nonzero(pc.match_substring(text, "İ")).to_pylist():
                rows.append(
                    {"document_id": f"{fold}/{off + j}", "text": text[j].as_py()}
                )
            off += b.num_rows
    pq.write_table(pa.Table.from_pylist(rows), SAMPLE)
    MANIFEST.write_text(
        json.dumps({"sources": hashes, "sample": digest(SAMPLE)}) + "\n"
    )
    print(len(rows), "documents", digest(SAMPLE))


def apply():
    info = json.loads(MANIFEST.read_text())
    assert info["sample"] == digest(SAMPLE)
    ref = D / "data/p2upper.ref"
    records = {}
    for line in ref.open():
        r = json.loads(line)
        assert r["id"] not in records
        assert all(math.isfinite(r["values"][k]) for k in COLS)
        records[r["id"]] = r["values"]
    ids = pq.read_table(SAMPLE, columns=["document_id"])[0].to_pylist()
    assert set(ids) == records.keys() and len(ids) == len(records)
    audits = []
    for fold in FOLDS:
        assert digest(D / "data" / f"{fold}.parquet") == info["sources"][fold]
        source = Q / "out" / f"fixed-{fold}"
        target = Q / "out" / f"gold-{fold}"
        subset = {
            int(key.split("/")[1]): r
            for key, r in records.items()
            if key.startswith(fold + "/")
        }
        table = pq.read_table(source, use_threads=False)
        assert table.column_names == ["document_id", *CORE]
        changed = set()
        counts = []
        for col in COLS:
            a = table[col].to_numpy().copy()
            diff = 0
            for i, r in subset.items():
                if r[col] != a[i]:
                    changed.add(i)
                    diff += 1
                    a[i] = r[col]
            if diff:
                table = table.set_column(
                    table.column_names.index(col), col, pa.array(a)
                )
            counts.append(diff)
        if target.exists():
            import numpy as np

            old = pq.read_table(target, use_threads=False)
            if not old[0].equals(table[0]) or any(
                not (
                    old[k].is_null().equals(table[k].is_null())
                    and np.array_equal(
                        old[k].to_numpy(), table[k].to_numpy(), equal_nan=True
                    )
                )
                for k in CORE
            ):
                raise ValueError(f"inconsistent prior control {fold}")
        elif changed:
            temp = target.with_suffix(".tmp")
            pq.write_table(table, temp, row_group_size=8192)
            os.replace(temp, target)
        else:
            target.symlink_to(source.name)
        audits.append(
            [fold, len(table), len(subset), len(changed), *counts, digest(target)]
        )
        print(*audits[-1][:-1], flush=True)
    with pathlib.Path("reports/phase2/length-controls.csv").open("w") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["fold", "rows", "replayed", "changed", *COLS, "sha256"])
        writer.writerows(audits)


if __name__ == "__main__":
    {"gather": gather, "apply": apply}[sys.argv[1]]()
