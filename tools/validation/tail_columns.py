"""Measure exposure in long texts with only the 135 non-LSA core outputs.

Use private Git exports. This is a scientific check, not a product build or
a benchmark. No LSA statistic is emitted, imputed or used to infer a change.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from collect import command, execute, model_hashes
from extend_census import population
from lx_census import save
from panel import (
    CORE,
    REPORTS,
    REV,
    check_inputs,
    draw,
    inventory,
    native,
    published,
    require,
    same,
    sha,
)
from short_texts import FINAL
from snapshots import export
from spacing import scan

REVISIONS = {"A": REV["A"], "B": FINAL}
COLUMNS = sorted(m for m in CORE if not m.startswith("lsa_"))
DELETIONS = {
    "src/extra.hpp": ["    lsa.add(l, w);", "    lsa.publish(m, l);"],
    "src/engine.cpp": [
        "        extra.lsa.close();",
        "    extra.lsa.originalLengths(lex, group);",
    ],
}
UPPER = 90896
N = 4370
UNIT = 65000000


def without_lsa(source):
    """Delete only calls that feed or publish the ten LSA outputs, on CPU."""
    for name, lines in DELETIONS.items():
        path = source / name
        code = path.read_text()
        for line in lines:
            require(code.count(line + "\n") == 1, "unexpected call site")
            code = code.replace(line + "\n", "")
        path.write_text(code)


def build(root, kenlm, jobs):
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    for side, revision in REVISIONS.items():
        exe, receipt = root / side, root / (side + ".json")
        if not receipt.exists():
            with tempfile.TemporaryDirectory(dir=root) as tmp:
                tree = Path(tmp)
                export("non-lsa-" + side, revision, tree)
                without_lsa(tree)
                hashes = {path: sha(tree / path) for path in DELETIONS}
                build_dir = tree / "build"
                env = dict(
                    os.environ,
                    D=str(tree / "work"),
                    BUILD_DIR=str(build_dir),
                    KENLM=str(kenlm.resolve()),
                    PY=os.sys.executable,
                    JOBS=str(jobs),
                )
                with (root / (side + ".log")).open("xb") as out:
                    subprocess.run(
                        ["bash", "tools/build_macos.sh", "-DBUILD_TESTING=OFF"],
                        cwd=tree,
                        env=env,
                        stdout=out,
                        stderr=subprocess.STDOUT,
                        check=True,
                    )
                require(not exe.exists(), "binary already exists")
                shutil.copy2(build_dir / "nilc-cpp", exe)
                save(
                    receipt,
                    {
                        "revision": revision,
                        "files": hashes,
                        "binary": sha(exe),
                        "deletions": DELETIONS,
                    },
                )
        data = json.loads(receipt.read_text())
        require(
            data["revision"] == revision
            and data["binary"] == sha(exe)
            and data["deletions"] == DELETIONS,
            "stale executable",
        )
        print(side, data["binary"], flush=True)


def name(work, pos):
    return work / f"long-{pos:04d}.parquet"


def extract(corpus, work):
    work.mkdir(mode=0o700, parents=True)
    files, group = {}, []
    size = number = 0

    def flush():
        nonlocal size, number
        if not group:
            return
        filename = name(work, number)
        ids, bodies = zip(*group, strict=True)
        pq.write_table(pa.table({"document_id": ids, "text": bodies}), filename)
        files[filename.name] = (sha(filename), len(ids), size)
        number += len(ids)
        print(filename.name, len(ids), size, flush=True)
        group.clear()
        size = 0

    def keep(row, text):
        nonlocal size
        if len(text) > UPPER:
            if size + len(text) > UNIT:
                flush()
            group.append((row["uid"], text))
            size += len(text)

    frame = scan(corpus, keep)
    flush()
    require(frame == json.loads((REPORTS / "spacing.json").read_text()), "wrong frame")
    require(number == N, "incomplete selection")
    save(work / "inputs.json", {"frame": frame["frame"], "parts": files})


def measured(root, source, ids, exe, models, side, check, threads):
    key = root / (source.stem + "-" + side)
    output = key.with_suffix(".parquet")
    log = key.with_suffix(".log")
    receipt = key.with_suffix(".json")
    settings = json.loads(exe.with_suffix(".json").read_text())
    require(
        settings["binary"] == sha(exe)
        and settings["revision"] == REVISIONS[side]
        and settings["deletions"] == DELETIONS,
        "wrong executable",
    )
    opts = command(exe, models, source, output, "core", False)
    opts[opts.index("--threads") + 1] = str(threads)
    opts[opts.index("--batch-size") + 1] = "8"
    planned = {
        "binary": settings["binary"],
        "revision": REVISIONS[side],
        "models": inventory(side),
        "command": opts,
        "source": sha(source),
    }
    if not receipt.exists():
        require(
            not check and not output.exists() and not log.exists(),
            "missing receipt or partial batch",
        )
        elapsed = execute(opts, log, False)
        print(source.name, side, len(ids), round(elapsed, 2), flush=True)
        require(
            sha(source) == planned["source"] and sha(exe) == planned["binary"],
            "input drift",
        )
        save(receipt, {**planned, "output": sha(output), "log": sha(log)})
    require(
        json.loads(receipt.read_text())
        == {**planned, "output": sha(output), "log": sha(log)},
        "changed output",
    )
    table = pq.read_table(output)
    require(
        table.column_names == ["document_id", *COLUMNS]
        and table["document_id"].to_pylist() == ids,
        "columns or IDs",
    )
    return table.to_pylist(), sha(receipt)


def batches(work, frame):
    earlier = json.loads((work / "inputs.json").read_text())
    require(
        earlier["frame"] == json.loads((REPORTS / "spacing.json").read_text())["frame"],
        "wrong frame",
    )
    docs = [r for r in population(frame) if r["length"] > UPPER]
    require(len(docs) == N, "wrong tail population")
    pos = 0
    for file, (digest, count, size) in sorted(earlier["parts"].items()):
        src = name(work, pos)
        require(count > 0 and file == src.name and sha(src) == digest, "changed input")
        records = docs[pos : pos + count]
        require(
            len(records) == count and sum(r["length"] for r in records) == size,
            "wrong membership",
        )
        yield src, check_inputs(src, records)
        pos += count
    require(pos == N, "missing documents")


def verify_models(a):
    for side, models in [("A", a.models_a), ("B", a.models_b)]:
        require(model_hashes(models) == inventory(side), "changed models")


def compare(a, src, ids, sample, check):
    actual = {}
    receipts = []
    for side, models in [("A", a.models_a), ("B", a.models_b)]:
        records, digest = measured(
            a.out, src, ids, a.bin / side, models, side, check, a.threads
        )
        receipts.append(digest)
        actual[side] = records
        for key, row in zip(ids, records, strict=True):
            if key in sample[side]:
                require(
                    all(same(row[k], sample[side][key][k]) for k in COLUMNS),
                    "reduced output differs from full run",
                )
    return actual, receipts


def study(a):
    require(len(COLUMNS) == 135 and len(CORE) == 145, "profile")
    a.out.mkdir(exist_ok=True, mode=0o700, parents=True)
    verify_models(a)
    panel = draw(a.study / "data")
    sample, _, _ = native(a.study, panel)
    src = a.study / "data/main.parquet"
    ids = check_inputs(src, panel)
    _, control = compare(a, src, ids, sample, a.action != "pilot")
    print("pilot", len(ids), len(COLUMNS), 2 * len(ids) * len(COLUMNS), flush=True)
    if a.action == "pilot":
        verify_models(a)
        return
    full = {x["uid"]: x for x in panel}
    hist = Counter()
    columns = {k: Counter() for k in COLUMNS}
    receipts = hashlib.sha256()
    sampled = 0
    total = 0
    for src, ids in batches(a.work, a.frame):
        runs, digests = compare(a, src, ids, sample, a.action == "check")
        for digest in digests:
            receipts.update(bytes.fromhex(digest))
        for key, x, y in zip(ids, runs["A"], runs["B"], strict=True):
            chosen = key in full
            if chosen:
                require(full[key]["band"] == 3, "wrong sample stratum")
                sampled += 1
            changes = 0
            for m in COLUMNS:
                u, v = x[m], y[m]
                c = columns[m]
                if not same(u, v):
                    c["changes"] += 1
                    changes += 1
                    if chosen:
                        c["sample"] += 1
                if published(u) and published(v):
                    c["numeric"] += 1
                    if u > v:
                        c["decreases"] += 1
                    if u < v:
                        c["increases"] += 1
            hist[changes] += 1
            total += 1
        print("observed", total, "unchanged", hist[0], flush=True)
        if a.action == "run" and a.stop and total >= a.stop:
            return
    verify_models(a)
    summary = {
        "control": control,
        "sample": sampled,
        "receipts": receipts.hexdigest(),
        "n": total,
        "inputs": sha(a.work / "inputs.json"),
        "histogram": {str(k): v for k, v in hist.items()},
        "builds": {
            side: json.loads((a.bin / (side + ".json")).read_text())
            for side in REVISIONS
        },
        "columns": {
            m: {
                field: r[field]
                for field in ("changes", "numeric", "increases", "decreases", "sample")
            }
            for m, r in columns.items()
        },
    }
    verify(summary)
    if a.action == "check":
        save(a.summary, summary)


def verify(data):
    from short_texts import tables

    rows = {r["metric"]: r for r in tables("group-metrics.csv") if r["band"] == "3"}
    require(
        len(rows) == len(CORE) + 7
        and set(COLUMNS) == set(data["columns"])
        and len(COLUMNS) == 135,
        "incomplete profile",
    )
    require(
        data["n"] == N
        and len(data["control"]) == 2
        and set(data["builds"]) == set(REVISIONS),
        "incomplete census",
    )
    digests = [*data["control"], data["receipts"], data["inputs"]]
    for side, release in data["builds"].items():
        require(
            release["revision"] == REVISIONS[side]
            and release["deletions"] == DELETIONS
            and set(release["files"]) == set(DELETIONS),
            "unexpected build",
        )
        digests.extend([release["binary"], *release["files"].values()])
    require(all(len(k) == 64 and len(bytes.fromhex(k)) == 32 for k in digests), "hash")
    for metric, x in data["columns"].items():
        ref = rows[metric]
        require(
            int(ref["n"]) == data["sample"]
            and int(ref["N"]) == N
            and int(ref["n_changed"]) == x["sample"],
            "unreconciled sample",
        )
        require(
            all(type(n) is int and n >= 0 for n in x.values())
            and x["sample"] <= x["changes"] <= N - data["sample"] + x["sample"]
            and x["increases"] + x["decreases"] <= min(x["numeric"], x["changes"])
            and x["numeric"] <= N,
            "invalid counts",
        )
    hist = data["histogram"]
    events = sum(x["changes"] for x in data["columns"].values())
    require(
        all(
            str(int(k)) == k
            and 0 <= int(k) <= len(COLUMNS)
            and type(n) is int
            and n > 0
            for k, n in hist.items()
        )
        and sum(hist.values()) == N
        and sum(int(k) * v for k, v in hist.items()) == events
        and max(x["changes"] for x in data["columns"].values()) <= N - hist.get("0", 0),
        "invalid histogram",
    )
    print(
        "tail",
        N,
        "columns",
        len(COLUMNS),
        "events",
        events,
        "unchanged",
        hist.get("0", 0),
    )


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    ops = p.add_subparsers(dest="action", required=True)
    create = ops.add_parser("build")
    create.add_argument("bin", type=Path)
    create.add_argument("kenlm", type=Path)
    create.add_argument("--jobs", type=int, default=2)
    collect = ops.add_parser("extract")
    collect.add_argument("corpus", type=Path)
    collect.add_argument("work", type=Path)
    for label in ("pilot", "run", "check"):
        cmd = ops.add_parser(label)
        for key in ("study", "bin", "models_a", "models_b", "out"):
            cmd.add_argument(key, type=Path)
        if label != "pilot":
            cmd.add_argument("work", type=Path)
            cmd.add_argument("frame", type=Path)
        if label == "run":
            cmd.add_argument("--stop", type=int)
        if label == "check":
            cmd.add_argument("summary", type=Path)
        cmd.add_argument("--threads", type=int, default=2)
    ops.add_parser("published").add_argument("summary", type=Path)
    a = p.parse_args()
    if a.action == "build":
        build(a.bin, a.kenlm, a.jobs)
    elif a.action == "extract":
        extract(a.corpus, a.work)
    elif a.action == "published":
        verify(json.loads(a.summary.read_text()))
    else:
        study(a)


if __name__ == "__main__":
    main()
