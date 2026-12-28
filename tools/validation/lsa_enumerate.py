"""Supplementary ordered enumeration in the pinned NILC-Metrix image.

Read [local ID, text] lines. Emit private controls, never reference records.
Use the original sentence vectors and norms. Each cosine is computed once,
in a batch of independent 1 x 300 by 300 x 1 products. Do not use a matrix
of Gram products, rank identities, or deduplication. Retain one row of
similarities at a time. Verify a deterministic sample against scalar calls.
"""

import contextlib
import hashlib
import itertools
import json
import math
import os
import sys
import time

import numpy as np
import text_metrics as tm
from text_metrics.resource_pool import rp
from text_metrics.tools.lsa import LsaSpace


def check(ok, name):
    if not ok:
        raise ValueError(name)


def sentences(space, text):
    records = rp.tokens(tm.Text(text))
    n = len(records)
    dense = np.empty((n, 300))
    singles = np.empty(n, dtype=bool)
    sizes = np.empty(n)
    digest = hashlib.sha256()
    for i, record in enumerate(records):
        v = space.get_vector([token.lower() for token in record])
        check(v.dtype in (np.float32, np.float64) and v.shape == (300,), "type")
        singles[i] = v.dtype == np.float32
        dense[i] = v
        sizes[i] = np.linalg.norm(v)
        digest.update(
            bytes([v.itemsize]) + dense[i].astype("<f8", copy=False).tobytes()
        )
        if len(space._vector_cache) > 4096:
            space._vector_cache.clear()
    space._vector_cache.clear()
    rp._unpinned_cache.clear()
    return dense, singles, sizes, digest.hexdigest()


def enumerate_pairs(dense, single, norm, exhaustive=False):
    n = len(dense)
    check(dense.shape == (n, 300) and single.shape == norm.shape == (n,), "shape")
    counts = [0, 0, 0, 0]
    inspected = [0, 0, 0, 0]
    # Order the right operands by precision only. Scatter the resulting
    # scalars back into the original order before the Python sum.
    columns = []
    for flag, dtype in ((False, np.float64), (True, np.float32)):
        pos = np.flatnonzero(single == flag)
        values = dense[pos]
        columns.append((pos, values, values.astype(dtype, copy=False), norm[pos]))

    def rows():
        for i in range(n - 1):
            row = np.empty(n - 1 - i)
            a = int(single[i])
            left = dense[i]
            for b, (pos, xy, original, lengths) in enumerate(columns):
                start = int(pos.searchsorted(i, side="right"))
                if start == len(pos):
                    continue
                kind = 2 * a + b
                right_indices = pos[start:]
                use_single = a and b
                dtype = np.float32 if use_single else np.float64
                right = (original if use_single else xy)[start:]
                lhs = left.astype(dtype, copy=False).reshape(1, 300)
                dots = (lhs @ right[:, :, None])[:, 0, 0]
                scale = np.multiply(norm[i], lengths[start:], dtype=dtype)
                cos = np.divide(dots, scale, out=np.zeros_like(dots), where=scale != 0)
                check(cos.dtype == dtype, "wrong cosine dtype")
                row[right_indices - i - 1] = cos
                counts[kind] += len(cos)
                if exhaustive or n <= 32 or i % max(1, n // 97) == 0:
                    indices = (
                        range(len(cos))
                        if exhaustive or n <= 32
                        else {0, (17 * i + 2026) % len(cos), len(cos) - 1}
                    )
                    v = left.astype(np.float32) if a else left
                    for k in indices:
                        scalar = LsaSpace.compute_similarity(v, original[start + k])
                        check(float(cos[k]) == scalar, "scalar cosine mismatch")
                        inspected[kind] += 1
            check(np.isfinite(row).all(), "nonfinite cosine")
            yield row

    # The global mean uses the original CPython sum over Python floats.
    # For the population deviation, split the centered sum of squares
    # into within-row sums and the distances between row and grand means.
    blocks = []

    def observe():
        for x in rows():
            mu = float(x.mean())
            blocks.append((len(x), mu, float(np.square(x - mu).sum())))
            yield x.tolist()

    pairs = n * (n - 1) // 2
    total = sum(itertools.chain.from_iterable(observe()))
    check(sum(counts) == pairs == sum(size for size, _, _ in blocks), "pair count")
    check(sum(c for c in counts[:2]) == sum(n - 1 - np.flatnonzero(~single)), "left")
    singles = int(single.sum())
    doubles = n - singles
    check(counts[0] == doubles * (doubles - 1) // 2, "double count")
    check(counts[3] == singles * (singles - 1) // 2, "single count")
    check(counts[1] + counts[2] == singles * doubles, "mixed count")
    mean = total / pairs if pairs else 0.0
    m2 = math.fsum(ss + size * (mu - mean) ** 2 for size, mu, ss in blocks)
    std = np.sqrt(m2 / pairs) if pairs else np.float64(0)
    return {
        "sentences": n,
        "pairs": pairs,
        "counts": counts,
        "inspected": inspected,
        "mean": mean,
        "std": float(std),
        "published": [round(mean, 5), float(round(std, 5))],
    }


def self_test():
    gen = np.random.default_rng(2026)
    seen = 0
    for n in (0, 1, 2, 17, 93, 257):
        vectors = [
            gen.normal(size=300).astype(np.float32 if i % 3 else np.float64)
            for i in range(n)
        ]
        if n >= 17:
            vectors[0] *= 0
            vectors[1] *= 0
            vectors[4] = vectors[2].copy()
            vectors[13] = -vectors[4]
        dense = np.array(vectors, dtype=np.float64).reshape(n, 300)
        single = np.array([v.dtype == np.float32 for v in vectors], dtype=bool)
        norm = np.array([np.linalg.norm(v) for v in vectors], dtype=np.float64)
        item = enumerate_pairs(dense, single, norm, True)
        expected = [
            LsaSpace.compute_similarity(x, y)
            for x, y in itertools.combinations(vectors, 2)
        ]
        check(len(expected) == sum(item["inspected"]), "self-test coverage")
        if expected:
            check(item["mean"] == sum(expected) / len(expected), "mean")
            std = np.array(expected).std()
            check(item["published"][1] == round(std, 5), "published std")
            check(abs(item["std"] - std) < 2e-15, "internal std")
        seen += len(expected)
    return seen


def main():
    out = sys.stdout
    with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
        checked = self_test()
        print("self-test", checked, "cosines", file=sys.stderr, flush=True)
        if sys.argv[1:] == ["--self-test"]:
            return
        space = rp.lsa_space()
        for line in sys.stdin:
            key, text = json.loads(line)
            start = time.monotonic()
            x, precision, norm, digest = sentences(space, text)
            row = enumerate_pairs(x, precision, norm)
            del x, precision, norm
            row.update(
                id=key,
                digest=digest,
                test="enumeration",
                control=checked,
                seconds=time.monotonic() - start,
            )
            print(json.dumps(row, allow_nan=False), file=out, flush=True)


if __name__ == "__main__":
    main()
