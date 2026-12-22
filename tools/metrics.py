"""Compare per key, never equating a missing key with zero or an exception."""

import csv, json, math, os, sys, collections, pathlib
import pyarrow.parquet as pq

root = pathlib.Path(os.environ["D"]) / "data"
ref, output, label = sys.argv[1:]
cols = next(pq.ParquetFile(root / output).iter_batches(batch_size=1)).schema.names[1:]
rows = {}
for line in (root / ref).open():
    if not line.endswith("\n"):
        continue
    r = json.loads(line)
    assert r["id"] not in rows
    rows[r["id"]] = r
counts = {k: collections.Counter() for k in cols}
failed = collections.Counter()
diag = open(root / (label + ".diff"), "w")
docs = ok = errors = unmatched = 0
for batch in pq.ParquetFile(root / output).iter_batches(64, use_threads=False):
    for a in batch.to_pylist():
        doc = a.pop("document_id")
        if doc not in rows:
            unmatched += 1
            continue
        r = rows.pop(doc)
        docs += 1
        if "values" not in r:
            errors += 1
            continue
        diff = {}
        for k, v in a.items():
            c = counts[k]
            b = r["values"].get(k, "Missing")
            if isinstance(b, str) or b is None:
                c["missing_or_exception"] += 1
                if b == "ValueError" and v is None:
                    continue
            elif isinstance(b, float) and math.isnan(b):
                if isinstance(v, float) and math.isnan(v):
                    c["nan"] += 1
                    continue
            elif v == b:
                c["equal"] += 1
                continue
            elif v is not None and math.isfinite(v) and math.isfinite(b):
                c["max_abs"] = max(c["max_abs"], abs(v - b))
            c["divergent"] += 1
            failed[k] += 1
            diff[k] = [b, v]
        if diff:
            print(json.dumps([doc, diff]), file=diag)
        else:
            ok += 1
diag.close()
fields = [
    "metric",
    "equal",
    "nan",
    "missing_or_exception",
    "divergent",
    "max_abs",
    "reference_failed",
    "unmatched_output",
    "unmatched_reference",
]
with open("reports/" + label + ".csv", "w") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(fields)
    for k, c in counts.items():
        w.writerow([k, *(c[t] for t in fields[1:6]), errors, unmatched, len(rows)])
print(label, len(cols), docs, ok, errors, unmatched, len(rows), failed)
sys.exit(1 if failed or unmatched or rows or errors else 0)
