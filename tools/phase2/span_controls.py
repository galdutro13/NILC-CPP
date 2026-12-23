"""Validate all modified projections with the original extractor.

Use the per-run diagnostic *only* to select rows. Refuse a truncated audit.
The reference supplies both original LSA metrics, including SVD errors.
"""

import csv
import json
import math
import os
import pathlib
import sys

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from length_controls import FOLDS
from trial import CORE, D, Q, digest

COLS = ["lsa_span_mean", "lsa_span_std"]


def gather(name, base, tag):
    rows = []
    hashes = {}
    for fold in FOLDS:
        logs = sorted((Q / "state").glob(f"{tag}-{fold}-*.json"))
        if not logs:
            raise ValueError(f"no audit for {fold}")
        log = logs[-1]
        info = json.loads(log.read_text())
        r = info["record"]
        source = D / "data" / f"{fold}.parquet"
        hashes[fold] = digest(source)
        assert json.loads(r["extra"])["against"] == base
        assert hashes[fold] == r["input_sha256"]
        assert (
            r["compared"]
            == len(CORE) * r["rows"]
            == len(CORE) * pq.ParquetFile(source).metadata.num_rows
        )
        diff = json.loads(log.with_suffix(".diff").read_text())
        assert len(diff) == r["different"] and all(a[1] in COLS for a in diff)
        changed = set(a[0] for a in diff)
        if not changed:
            continue
        off = 0
        for b in pq.ParquetFile(source).iter_batches(
            4096, columns=["text"], use_threads=False
        ):
            for j in sorted(i for i in changed if off <= i < off + len(b)):
                rows.append(
                    {"document_id": f"{fold}/{j}", "text": b[0][j - off].as_py()}
                )
                changed.remove(j)
            off += len(b)
        assert not changed
    sample = D / "data" / f"{name}.parquet"
    if sample.exists():
        raise FileExistsError(sample)
    pq.write_table(pa.Table.from_pylist(rows), sample)
    (Q / "state" / f"{name}.json").write_text(
        json.dumps(
            {"sources": hashes, "sample": digest(sample), "base": base, "tag": tag}
        )
        + "\n"
    )
    print(len(rows), "documents", digest(sample), flush=True)


def apply(name, to):
    manifest = json.loads((Q / "state" / f"{name}.json").read_text())
    sample = D / "data" / f"{name}.parquet"
    assert manifest["sample"] == digest(sample)
    ref = D / "data" / f"{name}.ref"
    cases = {}
    for line in ref.open():
        r = json.loads(line)
        assert r["id"] not in cases
        v = [r["values"][k] for k in COLS]
        assert v == ["LinAlgError"] * 2 or all(math.isfinite(x) for x in v)
        cases[r["id"]] = [x if x != "LinAlgError" else None for x in v]
    ids = pq.read_table(sample, columns=["document_id"])[0].to_pylist()
    assert set(ids) == cases.keys() and len(cases) == len(ids)
    out = []
    for fold, sha in manifest["sources"].items():
        assert sha == digest(D / "data" / f"{fold}.parquet")
        source = Q / "out" / f"{manifest['base']}-{fold}"
        target = Q / "out" / f"{to}-{fold}"
        replace = {
            int(key.split("/")[1]): v
            for key, v in cases.items()
            if key.startswith(fold + "/")
        }
        changed = set()
        counts = [0] * 2
        if replace:
            t = pq.read_table(source, use_threads=False)
            assert t.column_names == ["document_id", *CORE]
            for j, col in enumerate(COLS):
                a = t[col].to_numpy().copy()
                null = t[col].is_null().to_numpy().copy()
                for i, pair in replace.items():
                    x = pair[j]
                    if x != t[col][i].as_py():
                        changed.add(i)
                        counts[j] += 1
                        null[i] = x is None
                        a[i] = x if x is not None else 0.0
                if counts[j]:
                    t = t.set_column(
                        t.column_names.index(col), col, pa.array(a, mask=null)
                    )
        if target.exists():
            if not changed:
                assert digest(target) == digest(source)
            else:
                prior = pq.read_table(target, use_threads=False)
                assert prior[0].equals(t[0]) and all(
                    prior[k].is_null().equals(t[k].is_null())
                    and np.array_equal(
                        prior[k].to_numpy(), t[k].to_numpy(), equal_nan=True
                    )
                    for k in CORE
                )
        elif changed:
            tmp = target.with_suffix(".partial")
            pq.write_table(t, tmp, row_group_size=8192)
            os.replace(tmp, target)
        else:
            target.symlink_to(source.name)
        out.append(
            [
                fold,
                pq.ParquetFile(target).metadata.num_rows,
                len(replace),
                len(changed),
                *counts,
                digest(target),
            ]
        )
        if replace:
            print(*out[-1][:-1], flush=True)
    with pathlib.Path(f"reports/phase2/{name}-controls.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["fold", "rows", "replayed", "changed", *COLS, "sha256"])
        w.writerows(out)


if __name__ == "__main__":
    {"gather": gather, "apply": apply}[sys.argv[1]](*sys.argv[2:])
