"""Separate LSA control in the pinned NILC-Metrix image.

Input is JSONL with [local key, text]. Never import this stream into the
ledger of direct reference calls. Pass 'given' or 'span' and optionally
'--compare' to also call the original with the ordinary dictionary.
"""

import argparse
import contextlib
import json
import os
import sys
import time

import text_metrics as tm
from text_metrics.resource_pool import rp

LIMIT = 256


class ShortKeys(dict):
    """Only reuse short word sequences. Do not alter any vector or key."""

    def __init__(self):
        super().__init__()
        self.skipped = 0
        self.slots = 0
        self.longest = 0

    def __setitem__(self, key, value):
        if len(key) <= LIMIT:
            super().__setitem__(key, value)
            return
        self.skipped += 1
        self.slots += len(key)
        self.longest = max(self.longest, len(key))


def measure(raw, metrics, cache):
    rp._unpinned_cache.clear()
    space = rp.lsa_space()
    original = space._vector_cache
    try:
        space._vector_cache = cache
        doc = tm.Text(raw)
        result = {}
        for metric in metrics:
            result[metric.column_name] = float(round(metric.value_for_text(doc), 5))
        if rp.lsa_space()._vector_cache is not cache:
            raise RuntimeError("resource cache replaced during test")
        return result
    finally:
        space._vector_cache = original
        rp._unpinned_cache.clear()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=["given", "span"])
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    prefix = "lsa_givenness_" if args.part == "given" else "lsa_span_"
    names = [prefix + field for field in ("mean", "std")]
    metrics = [
        m
        for category in tm.no_palavras_metrics.categories
        for m in category.metrics
        if m.column_name in names
    ]
    if sorted(m.column_name for m in metrics) != names:
        raise RuntimeError("unexpected LSA metrics")
    out = sys.stdout
    with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
        for line in sys.stdin:
            key, raw = json.loads(line)
            start = time.monotonic()
            if args.compare:
                reference = measure(raw, metrics, {})
            cache = ShortKeys()
            values = measure(raw, metrics, cache)
            if args.compare and values != reference:
                raise RuntimeError("different published values with bounded keys")
            info = {
                "test": "short_keys",
                "id": key,
                "values": values,
                "checked": args.compare,
                "skipped": cache.skipped,
                "slots": cache.slots,
                "longest": cache.longest,
                "limit": LIMIT,
                "seconds": time.monotonic() - start,
            }
            print(json.dumps(info, allow_nan=False), file=out, flush=True)


if __name__ == "__main__":
    main()
