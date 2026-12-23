"""Diagnostic only. Intercept the actual NumPy least-squares calls.
Run inside the pinned image. The output is private per-projection data.
"""

import json
import sys

import numpy as np
import text_metrics as tm
from text_metrics.resource_pool import rp

solve = np.linalg.lstsq
rows = []


def instrument(matrix, current, *args, **kwargs):
    n = matrix.shape[1]
    try:
        result = solve(matrix, current, *args, **kwargs)
    except np.linalg.LinAlgError as exc:
        rows.append([n, str(matrix.dtype), str(current.dtype), str(exc)])
        raise
    coef, _, rank, s = result
    rank = int(rank)
    rows.append(
        [
            n,
            str(matrix.dtype),
            str(current.dtype),
            rank,
            float(s[0]),
            float(s[rank - 1]) if rank else 0.0,
            float(s[rank]) if rank < len(s) else 0.0,
            float(np.max(np.abs(coef))),
        ]
    )
    return result


np.linalg.lstsq = instrument
for line in sys.stdin:
    rp._unpinned_cache.clear()
    rp.lsa_space()._vector_cache.clear()
    rows.clear()
    doc = tm.Text(json.loads(line)[1])
    scores = []
    try:
        scores = list(rp.lsa_spans(doc))
    except np.linalg.LinAlgError:
        pass
    print(json.dumps([rows, scores]), flush=True)
