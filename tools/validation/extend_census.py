"""Extend the checks to all prespecified contrasts without altering their support.

Add core in the third band. In the second band, add full for the three
strata needed to complete the comparisons with band 0 or within band 1.
Keep the remaining positions out of scope, with explicit coverage.
"""

import argparse
import json
import os
from collections import Counter
from pathlib import Path

import carolina
import pyarrow as pa
import pyarrow.parquet as pq
from census_recovery import historical
from collect import model_hashes
from lx_census import save
from panel import REPORTS, check_inputs, inventory, require, sha
from short_texts import evaluate
from spacing import scan

SOURCE = "github.com/b2wdigital/b2w-reviews01"
USP = "jornal.usp.br"
STRATA = {
    ("PRODUCT_REVIEW_COM_W", SOURCE): 19959,
    ("SECTION_JOU_W", USP): 13507,
    ("USP_RADIO_JOU_W", USP): 2441,
}
COUNTS = {"extra": sum(STRATA.values()), "third": 141255}
STEP = 4096


def selected(row):
    length = row["length"]
    if 2888 < length <= 90896:
        return "third"
    if 213 < length <= 2888 and (row["genre"], row["source"]) in STRATA:
        return "extra"
    return None


def file(work, k, pos):
    return work / f"{k}-{pos:06d}.parquet"


def extract(corpus, work):
    work.mkdir(mode=0o700)
    pending = {k: [] for k in COUNTS}
    total, tally, files = Counter(), Counter(), {}

    def flush(k):
        if not pending[k]:
            return
        src = file(work, k, total[k])
        ids, texts = zip(*pending[k], strict=True)
        pq.write_table(pa.table({"document_id": ids, "text": texts}), src)
        files[src.name] = sha(src)
        total[k] += len(ids)
        pending[k].clear()
        print(src.name, total[k], flush=True)

    def keep(row, text):
        k = selected(row)
        if k is not None:
            pending[k].append((row["uid"], text))
            if k == "extra":
                tally[row["genre"], row["source"]] += 1
            if len(pending[k]) == STEP:
                flush(k)

    frame = scan(corpus, keep)
    for k in COUNTS:
        flush(k)
    require(frame == json.loads((REPORTS / "spacing.json").read_text()), "frame")
    require(tally == STRATA and total == COUNTS, "incomplete strata")
    save(work / "inputs.json", {"frame": frame["frame"], "parts": files})


def population(path):
    meta = pq.read_table(
        path, columns=["uid", "genre", "source", "length", "text_sha"]
    ).to_pylist()
    carolina.validate("frame", meta)
    require(len(meta) == len({row["uid"] for row in meta}) == 436992, "invalid IDs")
    return meta


def batches(work, meta, target):
    index = json.loads((work / "inputs.json").read_text())
    require(index["frame"] == carolina.EXPECTED["frame"], "wrong frame")
    require(
        set(index["parts"])
        == {
            file(work, k, pos).name
            for k, n in COUNTS.items()
            for pos in range(0, n, STEP)
        },
        "unexpected files",
    )
    group = [r for r in meta if selected(r) == target]
    require(len(group) == COUNTS[target], "short input")
    for pos in range(0, len(group), STEP):
        src = file(work, target, pos)
        rows = group[pos : pos + STEP]
        require(sha(src) == index["parts"][src.name], "changed input")
        ids = check_inputs(src, rows)
        yield src, ids


def instances(a, meta, target, check=True):
    builds = {
        "A": (a.exe_a, a.models_a, a.digest_a),
        "B": (a.exe_b, a.models_b, a.digest_b),
    }
    profile = "core" if target == "third" else "full"

    def verify():
        for side, (exe, models, expected) in builds.items():
            require(model_hashes(models) == inventory(side), "models")
            require(sha(exe) == expected, "wrong executable")

    verify()
    for src, ids in batches(a.work, meta, target):
        dest = a.work / src.stem
        if not check:
            dest.mkdir(exist_ok=True, mode=0o700)
        output = {}
        receipts = []
        for side, (exe, models, expected) in builds.items():
            if side == "A" and profile == "full":
                output[side], digest = historical(
                    src, ids, dest, exe, models, expected, check
                )
                receipts.append(digest)
                continue
            output[side], digest = evaluate(
                src,
                ids,
                dest,
                side,
                exe,
                profile,
                models,
                expected,
                check,
                threads=4,
                batch_size=128,
            )
            receipts.append(digest)
        yield src, output, receipts
    verify()


def options(parser):
    for name in ("work", "population", "exe_a", "models_a", "exe_b", "models_b"):
        parser.add_argument(name, type=Path)
    parser.add_argument("digest_a")
    parser.add_argument("digest_b")


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    make = sub.add_parser("extract")
    make.add_argument("corpus", type=Path)
    make.add_argument("work", type=Path)
    run = sub.add_parser("run")
    options(run)
    run.add_argument("part", choices=COUNTS)
    run.add_argument("--check", action="store_true")
    a = cli.parse_args()
    if a.action == "extract":
        extract(a.corpus, a.work)
    else:
        meta = population(a.population)
        for _ in instances(a, meta, a.part, a.check):
            pass
        print("verified", a.part, COUNTS[a.part])


if __name__ == "__main__":
    main()
