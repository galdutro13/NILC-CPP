"""Aggregate corpus sizes and length distributions from actual ordered outputs."""

import csv
import pathlib
import sys

import numpy as np
import pyarrow.compute as pc
import pyarrow.parquet as pq
from signoff import checked_name
from trial import CORE, D, Q, digest


def summarize(arg):
    fold, result = map(checked_name, arg.split("=", 1))
    src = D / "data" / f"{fold}.parquet"
    out = Q / "out" / result
    schema = pq.ParquetFile(out).schema_arrow
    if schema.names != ["document_id", *CORE]:
        raise ValueError("not a core result")
    table = pq.read_table(
        out,
        columns=["document_id", "words", "sentences", "paragraphs"],
        use_threads=False,
    )
    keys = table[0]
    if keys.null_count or pc.count_distinct(keys).as_py() != len(keys):
        raise ValueError("incomplete or duplicate IDs")
    sizes = np.empty(len(keys), dtype=np.int64)
    start = 0
    for batch in pq.ParquetFile(src).iter_batches(
        4096, columns=["document_id", "text"], use_threads=False
    ):
        if batch[1].null_count or not keys.slice(
            start, len(batch)
        ).combine_chunks().equals(batch[0]):
            raise ValueError("missing text or changed order")
        sizes[start : start + len(batch)] = pc.binary_length(batch[1]).to_numpy()
        start += len(batch)
    if start != len(keys):
        raise ValueError("row count")
    data = {
        "fold": fold,
        "documents": len(keys),
        "input_parquet_bytes": src.stat().st_size,
        "output_parquet_bytes": out.stat().st_size,
        "input_sha256": digest(src),
        "output_sha256": digest(out),
    }
    for name, v in [
        ("utf8_bytes", sizes),
        *((k, table[k].to_numpy()) for k in table.column_names[1:]),
    ]:
        if not np.all(np.isfinite(v) & (v >= 0) & (v == np.floor(v))):
            raise ValueError(name)
        data[f"{name}_total"] = int(v.sum())
        data[f"{name}_mean"] = round(float(v.mean()), 5)
        for p, x in zip(
            ["min", "p50", "p95", "p99", "max"],
            np.quantile(v, [0, 0.5, 0.95, 0.99, 1]),
            strict=True,
        ):
            data[f"{name}_{p}"] = round(float(x), 3)
    return data


if __name__ == "__main__":
    if not sys.argv[1:]:
        raise SystemExit("workloads.py FOLD=CPP_RESULT_IN_Q_OUT ...")
    rows = [summarize(arg) for arg in sys.argv[1:]]
    with pathlib.Path("reports/phase2/workloads.csv").open("w") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    for row in rows:
        print(row["fold"], row["documents"], row["words_mean"], row["sentences_mean"])
