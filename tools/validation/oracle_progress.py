"""Exact per-metric calls from tools/oracle.py with a durable per-metric log."""

import contextlib
import json
import os
import sys
import time

import text_metrics as tm
from text_metrics.resource_pool import rp

subset = set(sys.argv[1].split(","))
warm = os.environ.get("NILC_REFERENCE_EAGER", "1") == "1"
if warm:
    rp.lsa_space()
    rp.pos_tagger().load_tagger()
    rp.brwac_frequencies()
    rp.brasileiro_frequencies()
uses_lsa = warm or any(name.startswith("lsa_") for name in subset)
metrics = [
    m
    for c in tm.no_palavras_metrics.categories
    for m in c.metrics
    if m.column_name in subset
]
# Preserve order inside each group. Give non-quadratic metrics a chance to finish.
costly = [
    "arg_ovl",
    "stem_ovl",
    "lsa_adj_mean",
    "lsa_adj_std",
    "lsa_paragraph_mean",
    "lsa_paragraph_std",
    "lsa_all_mean",
    "lsa_all_std",
    "lsa_givenness_mean",
    "lsa_givenness_std",
    "lsa_span_mean",
    "lsa_span_std",
]
ordering = {k: i + 1 for i, k in enumerate(costly)}
metrics.sort(key=lambda m: ordering.get(m.column_name, 0))
if {m.column_name for m in metrics} != subset or len(metrics) != len(subset):
    raise ValueError("expected exactly one reference implementation per field")
output = sys.stdout


def log(*args):
    print(json.dumps(args, default=float), file=output, flush=True)


with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
    for line in sys.stdin:
        key, raw = json.loads(line)
        t0 = time.monotonic()
        rp._unpinned_cache.clear()
        if uses_lsa:
            rp.lsa_space()._vector_cache.clear()
        log(key, "start", 0)
        try:
            doc = tm.Text(raw)
        except Exception as e:  # noqa: BLE001 - record the original exception class
            log(key, "error", time.monotonic() - t0, type(e).__name__)
            continue
        for m in metrics:
            name = m.column_name
            log(key, "begin", time.monotonic() - t0, name)
            try:
                value = round(m.value_for_text(doc), 5)
            except ZeroDivisionError:
                value = 0
            except Exception as exc:  # noqa: BLE001 - isolate the failed reference call
                value = type(exc).__name__
            log(key, "value", time.monotonic() - t0, name, value)
        log(key, "end", time.monotonic() - t0)
