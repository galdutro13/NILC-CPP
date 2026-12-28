"""Isolate the LX error caused by removing an entire soft-hyphen line.

Use only the historical and final binaries and their own resource inventories.
Keep all texts, individual results, logs and child receipts in private storage.
"""

import argparse
import hashlib
import json
import os
import subprocess
from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from census_recovery import ERROR
from collect import command, execute, model_hashes
from extend_census import batches, population
from lx_census import save
from panel import LX, REV, inventory, published, require, same, sha, table
from reference import events
from run_python import run, verify
from short_texts import FINAL

FIELDS = LX | {"words", "sentences", "dep_distance"}
MARK = "\u00ad"


def examples(work, frame):
    found = []
    for src, _ in batches(work, population(frame), "extra"):
        for t in pq.read_table(src, columns=["text"])[0].to_pylist():
            if MARK * 4 in t and any(
                line.strip() == MARK * 4 for line in t.splitlines()
            ):
                found.append(t)
    require(len(found) == 1 and found[0].count(MARK) == 4, "ambiguous selection")
    return {
        "plain": MARK,
        "four": MARK * 4,
        "mixed": "Casa.\n" + MARK * 4 + "\nA escola.",
        "natural": found[0],
        "removed": found[0].replace(MARK, ""),
    }


def native(folder, docs, exe, models, side, check):
    require(inventory(side) == model_hashes(models), "wrong resources")
    digest = sha(exe)
    data = pa.table({"document_id": list(docs), "text": list(docs.values())})
    src = folder / "synthetic-and-natural.parquet"
    if not src.exists() and not check:
        pq.write_table(data, src)
    require(pq.read_table(src).equals(data), "wrong examples")
    path = folder / (side + ".parquet")
    log = path.with_suffix(".log")
    receipt = path.with_suffix(".json")
    options = command(exe, models, src, path, "full", True)
    if not receipt.exists() and not check:
        require(not path.exists() and not log.exists(), "unexpected earlier output")
        try:
            execute(options, log, False)
            rc = 0
        except subprocess.CalledProcessError as exc:
            rc = exc.returncode
        require(rc == int(side == "A"), "wrong return code")
    expected = {
        "command": options,
        "status": int(side == "A"),
        "source": sha(src),
        "binary": digest,
        "output": sha(path) if path.exists() else None,
        "log": sha(log),
    }
    if not receipt.exists() and not check:
        save(receipt, expected)
    record = json.loads(receipt.read_text())
    require(record == expected and sha(exe) == digest, "different run")
    if side == "A":
        require(not path.exists() and log.read_bytes() == ERROR, "wrong failure")
        return digest, sha(receipt), None
    rows = table(path, list(docs), "full")
    require(
        all(not r["lx_omitted"] and r["sentences"] == r["lx_trees"] for r in rows),
        "incomplete LX analysis",
    )
    return digest, sha(receipt), rows


def study(a):
    docs = examples(a.work, a.frame)
    a.run.mkdir(exist_ok=True, mode=0o700)
    identity = verify(a.reference)
    a.lazy = True
    old, first, _ = native(a.run, docs, a.exe_a, a.models_a, "A", a.check)
    new, last, rows = native(a.run, docs, a.exe_b, a.models_b, "B", a.check)
    receipts = [first, last]
    counts = Counter()
    for i, ((name, t), row) in enumerate(zip(docs.items(), rows, strict=True)):
        path = a.run / f"doc-{i:04d}.json"
        require(path.exists() or not a.check, "unobserved reference")
        run(a, identity, name, t, hashlib.sha256(t.encode()).hexdigest(), FIELDS, i)
        receipts.append(sha(path))
        values = events(path.with_suffix(".log"), FIELDS, {name})[name]
        record = json.loads(path.read_text())
        require(
            record["status"] == 0 and record["n"] == len(FIELDS) and values["done"],
            "incomplete reference",
        )
        for k in FIELDS:
            expected = values["values"][k]
            require(published(expected) and same(row[k], expected), "different " + k)
            counts[k] += 1
    require(identity == verify(a.reference), "changed reference")
    result = {
        "reference": identity,
        "binaries": {REV["A"]: old, FINAL: new},
        "cases": len(docs),
        "equal": counts,
        "historical": "LX tree has no leaves",
        "receipts": hashlib.sha256("".join(receipts).encode()).hexdigest(),
    }
    if a.check:
        if a.summary.exists():
            require(json.loads(a.summary.read_text()) == result, "changed summary")
        else:
            save(a.summary, result)
    print("equal", sum(counts.values()))


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    for k in (
        "frame",
        "work",
        "reference",
        "run",
        "exe_a",
        "models_a",
        "exe_b",
        "models_b",
        "summary",
    ):
        p.add_argument(k, type=Path)
    p.add_argument("network")
    p.add_argument("--memory", default="1800m")
    p.add_argument("--timeout", type=int, default=120)
    p.add_argument("--check", action="store_true")
    study(p.parse_args())
