"""Compare CLI and library outputs to independently validated per-version controls.

Hashes include document order, column names and the validity mask. The API
has distinct NaN payloads for lookup, unavailable statistics and syntax.
"""

import hashlib
import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

TOOLS = Path(__file__).resolve().parents[2]
PROFILES = {
    k: sorted((TOOLS / f).read_text().strip().split(","))
    for k, f in (("full", "profile"), ("core", "core"))
}
AUDIT = {"lx_max_tokens", "lx_omitted", "lx_trees"}
SPECIAL = [0x7FF8000000004E55, 0x7FF8000000004E53, 0x7FF8000000004E4D]


def check(test, message):
    if not test:
        raise ValueError(message)


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def field(s):
    b = s.encode()
    return struct.pack("<Q", len(b)) + b


def source(path, destination=None):
    t = pq.read_table(path)
    check(
        t.column_names == ["document_id", "text"]
        and len(t) > 0
        and not any(c.null_count for c in t.columns),
        "invalid benchmark input",
    )
    ids = t["document_id"].to_pylist()
    check(len(set(ids)) == len(ids), "duplicate id")
    encoded = bytearray(field("NILCINPUT1") + struct.pack("<Q", len(ids)))
    size = length = paragraphs = 0
    for uid, text in zip(ids, t["text"].to_pylist(), strict=True):
        encoded.extend(field(uid))
        encoded.extend(field(text))
        size += len(text.encode())
        length += len(text)
        paragraphs += 1 + text.count("\n")
    if destination:
        with destination.open("xb") as out:
            out.write(encoded)
    return ids, {
        "sha256": sha(path),
        "content": hashlib.sha256(encoded).hexdigest(),
        "n": len(ids),
        "bytes": size,
        "characters": length,
        "paragraphs": paragraphs,
    }


@dataclass
class Outputs:
    ids: list[str]
    names: list[str]
    values: np.ndarray
    missing: np.ndarray

    def __post_init__(self):
        check(
            self.values.shape == self.missing.shape == (len(self.ids), len(self.names)),
            "shape",
        )
        check(
            len(set(self.ids)) == len(self.ids)
            and len(set(self.names)) == len(self.names),
            "repeated identifier",
        )

    def fingerprint(self):
        h = hashlib.sha256(
            field("NILCMETRICS1") + struct.pack("<QQ", len(self.ids), len(self.names))
        )
        for key in self.ids + self.names:
            h.update(field(key))
        h.update(np.asarray(self.missing, dtype="u1").tobytes())
        # Missing is carried by its own bit. NaN is never a substitute for
        # zero, and a different finite value is never rounded to match.
        x = np.array(self.values, dtype="<f8", copy=True)
        x[np.isnan(x)] = np.nan
        x[self.missing | (x == 0)] = 0.0
        h.update(x.tobytes())
        return h.hexdigest()

    def subset(self, names):
        idx = [self.names.index(k) for k in names]
        return Outputs(self.ids, names, self.values[:, idx], self.missing[:, idx])

    def delta(self, other):
        check(
            self.ids == other.ids and self.names == other.names,
            "different IDs or metrics",
        )
        equal = (self.values == other.values) | (
            np.isnan(self.values) & np.isnan(other.values)
        )
        return (self.missing != other.missing) | (~self.missing & ~equal)

    def cross(self, other):
        changes = self.delta(other)
        return {
            "n_changed": int(changes.sum()),
            "n_documents": int(changes.any(1).sum()),
            "mask": hashlib.sha256(changes.tobytes()).hexdigest(),
            "A": self.fingerprint(),
            "B": other.fingerprint(),
            "columns": {
                k: int(n) for k, n in zip(self.names, changes.sum(0), strict=True) if n
            },
        }


def parquet(path, profile, ids, audit=False):
    t = pq.read_table(path)
    names = PROFILES[profile]
    expected = ["document_id", *names]
    check(
        t.column_names[: len(expected)] == expected
        and t["document_id"].to_pylist() == ids,
        "wrong names or document order",
    )
    check(
        (len(t.column_names) == len(expected) + 3 and set(t.column_names[-3:]) == AUDIT)
        if audit
        else len(t.column_names) == len(expected),
        "unexpected columns",
    )
    check(all(t[k].type == pa.float64() for k in names), "non-double metric")
    x = np.column_stack([t[k].to_numpy() for k in names])
    missing = np.column_stack([t[k].is_null().to_numpy() for k in names])
    return Outputs(ids, names, x, missing)


def take(f, n):
    data = f.read(n)
    check(len(data) == n, "truncated output")
    return data


def string(f):
    (n,) = struct.unpack("<Q", take(f, 8))
    check(n < 2**20, "invalid field length")
    return take(f, n).decode()


def api(path, profile, ids, calls):
    with path.open("rb") as f:
        check(string(f) == "NILCOUTPUT1", "output format")
        n, m, load, elapsed, cpu, total = struct.unpack("<6Q", take(f, 48))
        check(
            n == len(ids) and m == len(PROFILES[profile]) and total == calls,
            "wrong dimensions",
        )
        check(load and elapsed and cpu, "invalid timer")
        check([string(f) for _ in range(n)] == ids, "API row order")
        names = [string(f) for _ in range(m)]
        check(names == PROFILES[profile], "API names")
        values = np.frombuffer(take(f, 8 * n * m), dtype="<f8").reshape(n, m)
        check(not f.read(1), "trailing output")
    payload = values.view("<u8")
    nullable = np.array(
        [
            k.endswith(("_min", "_max")) or k in {"lsa_span_mean", "lsa_span_std"}
            for k in names
        ]
    )
    null = np.isin(payload, SPECIAL) | (np.isnan(values) & nullable)
    info = {
        "startup": load / 1e9,
        "loaded": elapsed / 1e9,
        "api_cpu": cpu / 1e9,
        "calls": calls,
        "states": {str(k): int((payload == k).sum()) for k in SPECIAL},
        "payload": hashlib.sha256(payload.tobytes()).hexdigest(),
    }
    return Outputs(ids, names, values, null), info
