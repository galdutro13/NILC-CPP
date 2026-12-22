"""Compare a complete native run with the completed portion of the full reference."""

import json, os, pathlib, subprocess, sys
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

data = pathlib.Path(os.environ["D"]) / "data"
output, tag = sys.argv[1:]
fold = pathlib.Path(output).name.split(".")[0]
oracle = data / ("validation.ref" if fold == "reserve" else fold + ".ref")
if os.getenv("ORACLE"):
    oracle = data / os.environ["ORACLE"]
if not oracle.exists():
    oracle = oracle.with_suffix(".ref.tmp")
rows = {}
with oracle.open() as f:
    for line in f:
        if not line.endswith("\n"):
            break
        entry = json.loads(line)
        assert entry["id"] not in rows
        rows[entry["id"]] = line


def subset(path, ids):
    t = pq.read_table(path)
    t = t.filter(
        pc.is_in(t["document_id"], value_set=pa.array(list(ids), type=pa.string()))
    )
    assert t.num_rows == len(ids)
    return t


with (data / (tag + ".ref")).open("w") as f:
    f.writelines(rows.values())
pq.write_table(subset(data / output, rows), data / (tag + ".out"))
r = subprocess.run(
    [sys.executable, "tools/metrics.py", tag + ".ref", tag + ".out", tag]
)
bad = {row[0] for row in map(json.loads, (data / (tag + ".diff")).open())}
if bad:
    pq.write_table(
        subset(data / (fold + ".parquet"), bad),
        data / (tag + "-bad.parquet"),
        compression="zstd",
    )
    with (data / (tag + "-bad.ref")).open("w") as f:
        f.writelines(row for key, row in rows.items() if key in bad)
sys.exit(r.returncode)
