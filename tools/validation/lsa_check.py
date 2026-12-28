"""Independent double-precision LSA checks. Never a substitute for an R call.

Start with R's lowercased sentences, selected word IDs, vocabulary and
embedding checksum. Check individual sentence means and sampled prefix means
byte for byte. Rebuild cosines using normalized binary64 vectors, all pairs
via the first two raw moments, and subspaces via left singular vectors.
"""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from lsa_export import IMAGE, SOURCE, key
from panel import REV, require, sha


def signature(v):
    return bytes([v.itemsize]) + v.astype("<f8", copy=False).tobytes()


def vectors(positions, ends, model, meta):
    """Match the vocabulary precision and promote the whole prefix on OOV."""
    d = model.shape[1]
    sentences = np.empty((len(ends), d))
    history = np.empty_like(sentences)
    digest = hashlib.sha256()
    sums = np.zeros(d)
    single = np.zeros(d, dtype=np.float32)
    seen_unknown = False
    start = checks = 0
    require(
        len(positions) == 0 or (positions.min() >= -1 and positions.max() < len(model)),
        "token index",
    )
    for i, stop in enumerate(ends):
        stop = int(stop)
        require(start <= stop <= len(positions), "token offsets")
        ids = positions[start:stop]
        rows = model[ids]
        unknown = ids == -1
        if np.any(unknown):
            rows[unknown] = 0.001
            seen_unknown = True
        else:
            rows = rows.astype(np.float32)
        v = rows.mean(axis=0) if len(ids) else np.zeros(d)
        sentences[i] = v
        digest.update(signature(v))
        if len(ids):
            # Accumulate in token order, not by weighting rounded sentence means.
            sums = np.add.accumulate(np.vstack((sums, rows)), axis=0)[-1].copy()
            if not seen_unknown:
                single = np.add.accumulate(np.vstack((single, rows)), axis=0)[-1].copy()
        avg = (
            sums / stop
            if seen_unknown
            else single / np.float32(stop)
            if stop
            else np.zeros(d)
        )
        history[i] = avg
        expected = meta["prefixes"].get(str(i + 1))
        if expected:
            require(
                hashlib.sha256(signature(avg)).hexdigest() == expected, "prefix sum"
            )
            checks += 1
        start = stop
    require(
        checks == len(meta["prefixes"]) and start == len(positions),
        "incomplete prefix check",
    )
    require(digest.hexdigest() == meta["sentences"], "sentence mean")
    return sentences, history


def normalize(rows):
    sizes = np.linalg.norm(rows, axis=1, keepdims=True)
    return np.divide(rows, sizes, out=np.zeros_like(rows), where=sizes != 0)


def moments(x):
    """All ordered pairs off the diagonal duplicate the unordered pairs."""
    n = len(x)
    if n < 2:
        return 0.0, 0.0
    total = x.sum(axis=0)
    gram = x.T @ x
    diag = np.einsum("ij,ij->i", x, x)
    den = n * (n - 1)
    mean = (total @ total - diag.sum()) / den
    second = ((gram * gram).sum() - diag @ diag) / den
    return mean, np.sqrt(max(0.0, second - mean**2))


def projection(rows, history):
    """Evaluate projections via U, independently of the production QR solver."""
    n, d = rows.shape
    scores = np.zeros(max(0, n - 1))
    norms = np.linalg.norm(rows, axis=1)
    if n < 2:
        return scores, 0
    eps = np.finfo(float).eps
    # Upper bound on sigma_max of any prefix (including its replacement).
    upper = np.hypot(np.linalg.norm(norms), np.linalg.norm(history, axis=1).max())
    limit = 32 * eps * max(n, d) * upper
    for i in range(1, n):
        # All later prefixes retain columns 1..i-1. Adding more columns
        # increases A A^T in the positive semidefinite order. Certify rank
        # using a strict margin above the largest possible rcond cutoff.
        if (
            i > d
            and (i - d - 1) % 32 == 0
            and np.linalg.svd(rows[1:i], compute_uv=False)[-1] > limit
        ):
            scores[i - 1 :] = norms[i:] > 0
            return scores, i
        if not norms[i]:
            continue
        past = rows[:i]
        if i > d:
            past = np.vstack((history[i - d - 1], past[1:]))
        u, s, _ = np.linalg.svd(past.T, full_matrices=False)
        active = s > s[0] * max(i, d) * eps
        # For the orthogonal projection P, cos(v,Pv)=||U_r^T v||/||v||.
        scores[i - 1] = np.linalg.norm(u[:, active].T @ rows[i]) / norms[i]
    return scores, 0


def stats(values):
    return (values.mean(), values.std()) if len(values) else (0.0, 0.0)


def evaluate(rows, history):
    x = normalize(rows)
    result = {"all": moments(x), "adj": stats(np.einsum("ij,ij->i", x[:-1], x[1:]))}
    del x
    given = np.zeros(max(0, len(rows) - 1))
    for i in range(0, len(given), 4096):
        past = normalize(history[i : i + 4096][: len(given) - i])
        current = normalize(rows[i + 1 : i + 4097])
        given[i : i + 4096] = np.einsum("ij,ij->i", current, past)
    result["givenness"] = stats(given)
    scores, bound = projection(rows, history)
    result["span"] = stats(scores)
    return {
        f"lsa_{family}_{kind}": float(x)
        for family, pair in result.items()
        for kind, x in zip(("mean", "std"), pair, strict=True)
    }, bound


def run(root, models, folder, label, target):
    from panel import inventory

    source = root / "data" / (label + ".parquet")
    f = root / "results" / f"{label}-B-core.parquet"
    cfg = json.loads((root / "state" / (f.name + ".json")).read_text())
    receipt = json.loads((folder / "inputs.json").read_text())
    ref = receipt["inputs"]
    require(
        ref["ref"] == REV["R"]
        and ref["image"] == IMAGE
        and ref["extractor"] == sha(SOURCE),
        "extraction method",
    )
    require(
        cfg["rev"] == REV["B"]
        and cfg["models"] == inventory("B")
        and cfg["profile"] == "core"
        and cfg["output"] == sha(f)
        and cfg["input_sha256"] == ref["source"] == sha(source),
        "results receipt",
    )
    hashes = {ext: sha(models / ("lsa." + ext)) for ext in ("words", "vec")}
    require(
        all(cfg["models"]["lsa." + ext] == value for ext, value in hashes.items()),
        "wrong models",
    )
    model = np.memmap(models / "lsa.vec", dtype="<f8", mode="r").reshape(-1, 300)
    inputs = pq.read_table(source, columns=["document_id", "text"]).to_pylist()
    outputs = pq.read_table(f).to_pylist()
    require(
        len(inputs)
        == cfg["n"]
        == len(receipt["arrays"])
        == len({key(x["document_id"]) for x in inputs}),
        "input count",
    )
    counts = Counter()
    total = Counter()
    with target.open("x") as stream:
        for j, (r, out) in enumerate(zip(inputs, outputs, strict=True)):
            name = key(r["document_id"])
            path = folder / name
            require(
                out["document_id"] == r["document_id"]
                and sha(path) == receipt["arrays"][name],
                "wrong document",
            )
            with np.load(path, allow_pickle=False) as doc:
                meta = json.loads(str(doc["metadata"]))
                require(
                    meta["dictionary"] == hashes
                    and meta["input"] == hashlib.sha256(r["text"].encode()).hexdigest(),
                    "wrong vectors",
                )
                rows, history = vectors(doc["positions"], doc["ends"], model, meta)
            require(len(rows) == out["sentences"], "sentence count")
            actual, rank = evaluate(rows, history)
            require(
                all(np.isfinite(value) for value in actual.values()),
                "undefined control",
            )
            differences = {
                k: out[k] for k, v in actual.items() if round(v, 5) != out[k]
            }
            counts.update(differences.keys())
            row = {
                "index": j,
                "size": len(rows),
                "bound": rank,
                "checked_prefixes": len(meta["prefixes"]),
                "values": actual,
                "other": differences,
            }
            print(json.dumps(row), file=stream, flush=True)
            total.update(
                documents=1,
                observations=len(actual),
                sentences=len(rows),
                prefixes=len(meta["prefixes"]),
                rank=int(bool(rank)),
            )
            if differences or len(rows) > 200 or j % 100 == 0:
                print(j, len(rows), rank, differences, flush=True)
            del rows, history
    print("total", dict(total), "differences", dict(counts), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("models", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("label")
    p.add_argument("target", type=Path)
    a = p.parse_args()
    run(a.root, a.models, a.folder, a.label, a.target)
