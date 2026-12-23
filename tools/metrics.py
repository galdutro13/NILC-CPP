"""Compare per key, never equating a missing key with zero or an exception."""

import csv, json, math, os, sys, collections, pathlib
import pyarrow.parquet as pq

root = pathlib.Path(os.environ["D"]) / "data"
ref, output, label, *evidence = sys.argv[1:]
query_errors = {}
if evidence:
    from phase2.query_errors import load_evidence

    source, proof = evidence
    query_errors = load_evidence(source, proof)
schema = pq.ParquetFile(root / output).schema_arrow
cols = schema.names[1:]
if cols[-3:] == ["lx_max_tokens", "lx_omitted", "lx_trees"]:
    cols = cols[:-3]
assert schema.names[0] == "document_id"
profiles = [
    sorted(pathlib.Path("tools", name).read_text().strip().split(","))
    for name in ("profile", "core")
]
assert cols in profiles, "unexpected metric schema"
assert all(str(schema.field(k).type) == "double" for k in cols)
rows = {}
for line in (root / ref).open():
    if not line.endswith("\n"):
        continue
    r = json.loads(line)
    assert r["id"] not in rows
    if "values" in r:
        assert sorted(r["values"]) == cols, (
            "reference and output have different metric sets"
        )
    rows[r["id"]] = r
assert rows
counts = {k: collections.Counter() for k in cols}
failed = collections.Counter()
diag = open(root / (label + ".diff"), "w")
docs = ok = errors = unmatched = 0
for batch in pq.ParquetFile(root / output).iter_batches(
    64, columns=["document_id", *cols], use_threads=False
):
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
                if v is None and (
                    (b == "ValueError" and k.endswith(("_min", "_max")))
                    or (b == "ValueError" and k in query_errors.get(doc, ()))
                    or (b == "LinAlgError" and k in ("lsa_span_mean", "lsa_span_std"))
                ):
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
