"""Verify all native output columns against a previous CPU trial, including null positions."""

import sys, pathlib, csv, os
import pyarrow.parquet as pq
import pyarrow.compute as pc

file, trial = sys.argv[1:]
base = next(csv.DictReader(open("reports/" + trial + ".csv")))["run"]
a = pq.read_table(file, use_threads=False)
b = pq.read_table(
    pathlib.Path(os.environ["D"]) / "data" / (base + ".out"), use_threads=False
)
assert a.schema == b.schema and a.num_rows == b.num_rows == 5000
for k in a.column_names:
    x, y = a[k], b[k]
    if x.equals(y):
        continue
    assert pc.is_null(x).equals(pc.is_null(y)), k
    assert pc.all(
        pc.or_(pc.equal(x, y), pc.and_(pc.is_nan(x), pc.is_nan(y)))
    ).as_py(), k
print("CPU parity", base, a.num_rows, a.num_columns - 1)
