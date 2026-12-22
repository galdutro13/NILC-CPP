"""Compare frozen larger-heap controls with the current native run by document ID."""

import json, sys, pathlib, os, pyarrow.parquet as pq

d = pathlib.Path(os.environ["D"]) / "data"
native, label, *tags = sys.argv[1:]
cases = {k for k, v in map(json.loads, (d / (label + ".diff")).open())}
rows = {
    r["document_id"]: r
    for r in pq.read_table(d / native).to_pylist()
    if r["document_id"] in cases
}
for tag in tags:
    for i, r in enumerate(map(json.loads, (d / (tag + ".large")).open())):
        if r["id"] not in cases:
            continue
        row = rows.pop(r["id"])
        diff = [k for k, v in r["values"].items() if row[k] != v]
        print(tag, i, r["sentences"], r["trees"], row["lx_trees"], len(diff), *diff)
assert not rows, len(rows)
