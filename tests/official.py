"""Audited changes to the twelve official documents, without overwriting either oracle."""

import csv
import hashlib
import json
from pathlib import Path

INPUT = "48aeaa065ab4aa6c87325da9e16a88a9ab5e3cf68a3da285f03ce7ee4e336582"
# Canonical numerical rows indexed by document ID. JSONL order is immaterial.
CONTROLS = {
    "original": "4a9e3d6828598910cf34fa3b4b049303f57c0f4ff5d72c85272b100c84ec4a70",
    "nilc_metrix": "270493f57d77269a9a63be061be5a403d2a6b8294206feef17f08cb6a84f9846",
    "corrected": "4a5de7e1002c2e08957a08878e70997fb648d8c1a6da98b694333e7527249272",
}


def digest(data):
    encoded = json.dumps(
        data, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")
    )
    return hashlib.sha256(encoded.encode()).hexdigest()


def expected(samples, source):
    texts = {r["document_id"]: r["text"] for r in samples.to_pylist()}
    if len(samples) != 12 or digest(texts) != INPUT:
        raise ValueError("unexpected official texts or IDs")
    tables = {key: {} for key in CONTROLS}
    with source.open(encoding="utf8") as lines:
        for line in lines:
            row = json.loads(line)
            doc = row["id"]
            if doc not in texts or doc in tables["original"]:
                raise ValueError("unexpected or repeated official ID")
            for table in tables.values():
                table[doc] = {k: float(v) for k, v in row["values"].items()}

    # A historical reference and a corrected Python reference are both
    # supported, but a mixed file must never become a new baseline.
    identity = digest(tables["original"])
    origins = [k for k in ("original", "nilc_metrix") if identity == CONTROLS[k]]
    if not origins:
        raise ValueError("unrecognized official reference")
    origin = origins[0]
    seen = set()
    with Path(__file__).with_name("official_changes.csv").open(encoding="utf8") as f:
        for edit in csv.DictReader(f):
            doc, name = edit["document_id"], edit["metric"]
            if (doc, name) in seen or not (edit["issues"] or edit["policies"]):
                raise ValueError("repeated or unexplained change")
            seen.add((doc, name))
            if tables[origin][doc][name] != float(edit[origin]):
                raise ValueError(f"wrong source value at {doc}/{name}")
            for key, table in tables.items():
                table[doc][name] = float(edit[key])
    for key, table in tables.items():
        if digest(table) != CONTROLS[key]:
            raise ValueError(f"inconsistent {key} control")
    return tables["corrected"]
