"""Export only previously unseen mismatches to a private diagnostic fixture."""

import json, os, pathlib, sys
import pyarrow.parquet as pq

d = pathlib.Path(os.environ["D"]) / "data"
run, name, *previous = sys.argv[1:]


def ids(tag):
    return {k for k, v in map(json.loads, (d / (tag + ".diff")).open())}


new = ids(run)
for p in previous:
    new.difference_update(ids(p))
print("Unseen", len(new))
if new:
    t = pq.read_table(d / "reserve.parquet")
    sample = t.filter([key in new for key in t["document_id"].to_pylist()])
    assert len(sample) == len(new)
    pq.write_table(sample, d / (name + ".parquet"), compression="zstd")
    with (d / (name + ".ref")).open("w") as f:
        for line in (d / (run + ".ref")).open():
            if json.loads(line)["id"] in new:
                f.write(line)
