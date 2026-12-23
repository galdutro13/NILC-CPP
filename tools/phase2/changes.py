"""Gather all changed documents between two frozen builds for independent replay."""

import sys
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from trial import D, Q, CORE, compare

name, old, new, *folds = sys.argv[1:]
changed = []
candidates = []
seen = set()
for fold in folds:
    left, right = [Q / "out" / f"{prefix}-{fold}" for prefix in (old, new)]
    src = D / "data" / (fold + ".parquet")
    _, diff = compare(src, left, right)
    print(fold, diff, flush=True)
    if not diff:
        continue
    orig = pq.read_table(left)
    cand = pq.read_table(right)
    keep = np.zeros(len(cand), dtype=bool)
    for key in diff:
        a = orig[key].to_numpy()
        b = cand[key].to_numpy()
        keep |= ~((a == b) | (np.isnan(a) & np.isnan(b)))
        keep |= orig[key].is_null().to_numpy() != cand[key].is_null().to_numpy()
    raw = pq.read_table(src, columns=["document_id", "text"])
    for j in np.flatnonzero(keep):
        key = raw[0][int(j)].as_py()
        if key in seen:
            continue
        seen.add(key)
        changed.append(raw.slice(int(j), 1))
        candidates.append(cand.slice(int(j), 1))
if changed:
    pq.write_table(pa.concat_tables(changed), D / "data" / (name + ".parquet"))
    pq.write_table(pa.concat_tables(candidates), Q / "out" / (name + ".candidate"))
print("documents", len(seen))
