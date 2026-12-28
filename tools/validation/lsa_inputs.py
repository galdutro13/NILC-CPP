"""Extract private LSA inputs in the pinned reference container.

Do not publish the integer sequences. They encode the original document.
This script reads resources and sentence vectors, never scores a metric.
"""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import text_metrics as tm
from text_metrics.resource_pool import rp


def signature(v):
    if v.dtype not in (np.float32, np.float64) or v.shape != (300,):
        raise ValueError("unexpected vector format")
    return bytes([v.itemsize]) + v.astype("<f8", copy=False).tobytes()


def dictionary(space):
    ids = {}
    words = hashlib.sha256()
    vectors = hashlib.sha256()
    for word, v in space._lsa_model.items():
        if v.dtype != np.float32 or v.shape != (300,):
            raise ValueError("unexpected vocabulary dtype")
        ids[word] = len(ids)
        words.update((word + "\n").encode())
        vectors.update(v.astype("<f8").tobytes())
    if not np.array_equal(space._UNKNOWN_WORD_VECTOR, np.full(300, 0.001)):
        raise ValueError("unknown word embedding changed")
    return ids, {"words": words.hexdigest(), "vec": vectors.hexdigest()}


def export(folder, ids, hashes, space, label, raw):
    rp._unpinned_cache.clear()
    space._vector_cache.clear()
    positions = []
    ends = []
    prefixes = {}
    first = []
    digest = hashlib.sha256()
    for i, tokens in enumerate(rp.tokens(tm.Text(raw)), 1):
        sentence = [w.lower() for w in tokens]
        digest.update(signature(space.get_vector(sentence)))
        positions.extend(ids.get(w.lower(), -1) for w in sentence if len(w) > 2)
        ends.append(len(positions))
        if len(positions) <= 12000:
            first.extend(sentence)
            if i in (1, 2, 3, 7, 29, 100, 299, 300, 301, 302, 600, 1000):
                prefixes[i] = hashlib.sha256(
                    signature(space.get_vector(first))
                ).hexdigest()
        if len(space._vector_cache) > 4096:
            space._vector_cache.clear()
    metadata = {
        "input": hashlib.sha256(raw.encode()).hexdigest(),
        "dictionary": hashes,
        "sentences": digest.hexdigest(),
        "prefixes": prefixes,
    }
    out = folder / (hashlib.sha256(label.encode()).hexdigest() + ".npz")
    with out.with_suffix(".tmp").open("xb") as f:
        np.savez(
            f,
            metadata=json.dumps(metadata),
            positions=np.asarray(positions, dtype="<i4"),
            ends=np.asarray(ends, dtype="<i8"),
        )
    out.with_suffix(".tmp").rename(out)
    print(len(ends), len(positions), len(prefixes), flush=True)


if __name__ == "__main__":
    space = rp.lsa_space()
    ids, hashes = dictionary(space)
    for line in sys.stdin:
        export(Path(sys.argv[1]), ids, hashes, space, *json.loads(line))
