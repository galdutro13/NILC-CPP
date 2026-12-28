"""Check both sign reversals at Jornal da USP against the unmodified reference.

Selection is retrospective. The reference must receive the same document
texts as the two historical binaries. No document leaves the private study.
"""

import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq
from census_recovery import endpoint
from extend_census import STRATA, USP, batches, population
from group_means import SCALE
from lx_census import save
from panel import require, sha
from run_python import verify
from short_reference import compare, reference_batch
from spacing_cases import METRICS

FIELDS = [*METRICS, "negative_words", "oblique_pronouns_ratio"]
GROUPS = {g: n for (g, s), n in STRATA.items() if s == USP}


def stream(a, recorded):
    require(sha(a.work / "inputs.json") == recorded["inputs"], "invalid inputs")
    frame = population(a.frame)
    groups = {r["uid"]: r["genre"] for r in frame if r["source"] == USP}
    digest = hashlib.sha256()
    for label in ("third", "extra"):
        profile = "core" if label == "third" else "full"
        for src, ids in batches(a.work, frame, label):
            rows = []
            idx = (
                [i for i, k in enumerate(ids) if k in groups]
                if label == "extra"
                else []
            )
            for side in "AB":
                path = endpoint(src.with_suffix(""), side, profile)
                receipt = path.with_suffix(".json")
                digest.update(bytes.fromhex(sha(receipt)))
                if not idx:
                    continue
                data = json.loads(receipt.read_text())
                require(
                    data["source"] == sha(src) and data["output"] == sha(path),
                    "input or scores changed",
                )
                t = pq.read_table(path, columns=["document_id", *FIELDS])
                require(t[0].to_pylist() == ids, "wrong order")
                rows.append(t.take(idx).to_pylist())
            if not idx:
                continue
            chosen = pq.read_table(src).take(idx)
            for offset in range(0, len(idx), 1024):
                file = a.run / f"usp-{src.stem}-{offset:04d}.parquet"
                chunk = chosen.slice(offset, 1024)
                if not file.exists() and not a.check:
                    pq.write_table(chunk, file)
                require(pq.read_table(file).equals(chunk), "different reference inputs")
                uids = chunk[0].to_pylist()
                yield (
                    file,
                    uids,
                    [groups[k] for k in uids],
                    [x[offset : offset + len(uids)] for x in rows],
                )
    require(digest.hexdigest() == recorded["receipts"], "changed native data")


def study(a):
    a.run.mkdir(mode=0o700, exist_ok=True)
    report = json.loads(a.support.read_text())
    identity = verify(a.reference)
    expected = {r["key"][0]: r for r in report["strata"] if r["key"][1:] == [USP, 1]}
    require({k: r["N"] for k, r in expected.items()} == GROUPS, "wrong groups")
    data = {g: {k: Counter() for k in FIELDS} for g in GROUPS}
    counts = Counter()
    receipts = hashlib.sha256()
    for f, ids, groups, (before, after) in stream(a, report):
        rows, stamp = reference_batch(a, identity, f, ids, FIELDS)
        receipts.update(bytes.fromhex(stamp))
        for uid, g, x, y in zip(ids, groups, before, after, strict=True):
            counts[g] += 1
            obs = rows[uid]["values"]
            compare(obs, x, y, data[g], FIELDS)
            for k in FIELDS:
                for tag, num in zip(("A", "B", "R"), (x[k], y[k], obs[k]), strict=True):
                    q = round(num * SCALE)
                    require(q / SCALE == num, "outside publication grid")
                    data[g][k]["sum_" + tag] += q
        print(f.stem, sum(counts.values()), flush=True)
        if a.stop and sum(counts.values()) >= a.stop:
            return
    require(
        verify(a.reference) == identity and counts == GROUPS,
        "changed reference or incomplete groups",
    )
    for g, row in data.items():
        for k, t in row.items():
            old, _, l, new, _, r = expected[g]["totals"][k]
            require(
                (t["sum_A"], t["sum_B"], l, r) == (old, new, 0, 0),
                "inconsistent totals",
            )
            require(
                sum(
                    t[s]
                    for s in (
                        "gain",
                        "loss",
                        "neither",
                        "unchanged_equal",
                        "unchanged_different",
                    )
                )
                == counts[g],
                "missing score",
            )
    result = {
        "reference": identity,
        "receipts": receipts.hexdigest(),
        "support": sha(a.support),
        "sizes": counts,
        "metrics": data,
    }
    if a.check:
        if a.summary.exists():
            require(json.loads(a.summary.read_text()) == result, "different summary")
        else:
            save(a.summary, result)
    print("verified", sum(counts.values()) * len(FIELDS))


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("frame", "work", "support", "reference", "run", "summary"):
        p.add_argument(key, type=Path)
    p.add_argument("network")
    p.add_argument("--memory", default="950m")
    flags = p.add_mutually_exclusive_group()
    flags.add_argument("--stop", type=int)
    flags.add_argument("--check", action="store_true")
    study(p.parse_args())
