"""Direct Python check of eight metrics in all documents of the shortest band.

Checks use all eligible documents in manifest order. The comparison never
feeds reference answers into the main survey. Receipts and logs stay local.
"""

import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq
from lx_census import save
from panel import REV, inventory, published, require, sha
from reference import events
from run_python import DATABASE, IMAGE, ORACLE, verify
from short_texts import EXPECTED, FINAL, published_report, verified
from spacing_cases import METRICS, reference

FIELDS = [
    *METRICS,
    "positive_words",
    "negative_words",
    "hard_conjunctions_ratio",
    "easy_conjunctions_ratio",
]


def verified_core(folder, src, ids, report, seal, k):
    result = {}
    for side, rev in (("A", REV["A"]), ("B", FINAL)):
        for label in ("core", "full") if not k else ("core",):
            file = folder / src.stem / f"{side}-{label}.parquet"
            receipt = file.with_suffix(".json")
            seal.update(bytes.fromhex(sha(receipt)))
            if label != "core" or k:
                continue
            meta = json.loads(receipt.read_text())
            require(
                meta["binary"] == report["binaries"][rev]
                and meta["revision"] == rev
                and meta["source"] == sha(src)
                and meta["models"] == inventory(side)
                and meta["output"] == sha(file)
                and meta["log"] == sha(file.with_suffix(".log"))
                and meta["rows"] == len(ids),
                "receipt mismatch",
            )
            data = pq.read_table(file, columns=["document_id", *FIELDS])
            require(data["document_id"].to_pylist() == ids, "wrong order")
            result[side] = data.to_pylist()
    return result


def reference_batch(a, identity, src, ids, fields=FIELDS):
    log = a.run / (src.stem + ".log")
    receipt = log.with_suffix(".json")
    config = {
        "source": sha(src),
        "reference": identity,
        "columns": fields,
        "memory": a.memory,
    }
    if not receipt.exists():
        require(not a.check and not log.exists(), "incomplete batch")
        texts = pq.read_table(src, columns=["text"])["text"].to_pylist()
        docs = dict(zip(ids, texts, strict=True))
        _, proof = reference(a.reference, a.network, docs, log, fields, a.memory)
        require(identity == proof, "different reference")
        save(receipt, {**config, "output": sha(log)})
    require(
        json.loads(receipt.read_text()) == {**config, "output": sha(log)},
        "changed reference input or output",
    )
    rows = events(log, set(fields), set(ids))
    require(
        list(rows) == ids
        and all(
            r["done"] and r["wait"] is None and "error" not in r for r in rows.values()
        ),
        "unfinished",
    )
    return rows, sha(receipt)


def compare(row, x, y, report, fields=FIELDS):
    for key in fields:
        values = x[key], y[key], row[key]
        require(all(map(published, values)), "unpaired comparison")
        before, after, r = values
        label = (
            ("unchanged_equal" if before == r else "unchanged_different")
            if before == after
            else ("gain" if after == r else "loss" if before == r else "neither")
        )
        report[key][label] += 1


def check_summary(table, rows):
    require(set(table) == set(FIELDS), "wrong fields")
    for key, t in table.items():
        require(
            set(t)
            <= {"gain", "loss", "neither", "unchanged_equal", "unchanged_different"}
            and all(type(n) is int and n > 0 for n in t.values())
            and sum(t.values()) == EXPECTED[0],
            "wrong counts",
        )
        require(
            sum(t.get(k, 0) for k in ("gain", "loss", "neither"))
            == rows["columns"][key]["changes"],
            "wrong change count",
        )


def run(a):
    if a.check:
        require(a.run.is_dir(), "missing logs")
    else:
        a.run.mkdir(exist_ok=True, mode=0o700)
    identity = verify(a.reference)
    digest = sha(a.report)
    prior = json.loads(a.report.read_text())
    published_report(prior)
    require(sha(a.work / "inputs.json") == prior["inputs"], "wrong inputs")
    batches = verified(a.work, a.population)
    seal = hashlib.sha256()
    checks = hashlib.sha256()
    table = {key: Counter() for key in FIELDS}
    for k, src, ids in batches:
        pair = verified_core(a.work, src, ids, prior, seal, k)
        if k:
            continue
        rows, receipt = reference_batch(a, identity, src, ids)
        checks.update(bytes.fromhex(receipt))
        for uid, x, y in zip(ids, pair["A"], pair["B"], strict=True):
            compare(rows[uid]["values"], x, y, table)
        print(src.stem, len(ids), {k: t["gain"] for k, t in table.items()}, flush=True)
    require(
        seal.hexdigest() == prior["receipts"]
        and verify(a.reference) == identity
        and sha(a.report) == digest,
        "inputs changed",
    )
    check_summary(table, prior["bands"][0])
    print(table)
    if a.check:
        save(
            a.check,
            {
                "report": digest,
                "reference": identity,
                "receipts": checks.hexdigest(),
                "counts": table,
            },
        )


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    collect = sub.add_parser("run")
    for name in ("work", "population", "report", "reference", "run"):
        collect.add_argument(name, type=Path)
    collect.add_argument("network")
    collect.add_argument("--memory", default="450m")
    collect.add_argument("--check", type=Path, metavar="OUTPUT")
    public = sub.add_parser("published")
    public.add_argument("report", type=Path)
    public.add_argument("summary", type=Path)
    a = p.parse_args()
    if a.action == "run":
        run(a)
    else:
        previous = json.loads(a.report.read_text())
        published_report(previous)
        item = json.loads(a.summary.read_text())
        require(
            item["report"] == sha(a.report)
            and len(item["receipts"]) == 64
            and len(bytes.fromhex(item["receipts"])) == 32
            and item["reference"]
            == {"db": DATABASE, "image": IMAGE, "oracle": sha(ORACLE), "ref": REV["R"]},
            "wrong identities",
        )
        check_summary(item["counts"], previous["bands"][0])
        print(
            len(FIELDS),
            "metrics",
            EXPECTED[0],
            "documents",
            len(FIELDS) * EXPECTED[0],
            "values",
        )
