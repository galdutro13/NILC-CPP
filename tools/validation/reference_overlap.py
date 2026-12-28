"""Independent counting on NILC-Metrix sentence lists, inside the pinned image.

Private input and output. This does not call or replace the reference's
value_for_text methods. Never merge these counts into the Python ledger.
"""

import hashlib
import json
import sys
from collections import Counter


def count(sentences):
    past = Counter()
    last = Counter()
    total = adjacent = products = seen = n = 0
    for sentence in sentences:
        n += 1
        # Preserve repeated terms. Insert the current sentence only after
        # matching so that a word cannot match inside its own sentence.
        current = Counter()
        for token in sentence:
            word = token.lower()
            total += past[word]
            adjacent += last[word]
            current[word] += 1
            products += seen
        seen += len(sentence)
        past.update(current)
        last = current
    return [n, total, adjacent, products]


def extract():
    import text_metrics as tm
    from text_metrics.metrics.coref import ArgumentOverlap, StemOverlap
    from text_metrics.resource_pool import rp

    metrics = [ArgumentOverlap(), StemOverlap()]
    for line in sys.stdin:
        uid, raw = json.loads(line)
        rp._unpinned_cache.clear()
        t = tm.Text(raw)
        r = {m.column_name: count(m.get_sentences(t, rp)) for m in metrics}
        print(
            json.dumps([uid, hashlib.sha256(raw.encode()).hexdigest(), r]), flush=True
        )


if __name__ == "__main__":
    extract()
