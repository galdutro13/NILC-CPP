"""Select the same diagnostic subset from a reference snapshot and native output."""

import pathlib, os, pyarrow.parquet as pq, json, sys

d = pathlib.Path(os.environ["D"]) / "data"
src, tag, label = sys.argv[1:]
t = pq.read_table(d / (src + ".parquet"))
cols = t["document_id"].to_pylist()
pq.write_table(t, d / (label + "-bad.parquet"))
s = pq.read_table(d / (tag + ".out"))
pq.write_table(
    s.filter([k in cols for k in s["document_id"].to_pylist()]), d / (label + ".out")
)
with (d / (label + ".diff")).open("w") as f:
    for k in cols:
        print(json.dumps([k, {}]), file=f)
