"""Replay an aborted historical full batch without substituting any scores.

Only the exact empty-LX error is recoverable. Bisect failing groups down to a
singleton. For the latter run the historical core profile and mark all seven
full-only metrics and all three LX audit fields unavailable. Keep original
logs, child receipts and a distinct, explicitly assembled Parquet.
"""

import json
import subprocess

import pyarrow as pa
import pyarrow.parquet as pq
from lx_census import save
from panel import AUX, CORE, FULL, REV, require, sha
from perf.signature import parquet
from short_texts import evaluate

ERROR = b"LX tree has no leaves\n"


def aborted(folder):
    log = folder / "A-full.log"
    return (
        log.is_file()
        and log.read_bytes() == ERROR
        and not log.with_suffix(".parquet").exists()
        and not log.with_suffix(".json").exists()
    )


def endpoint(folder, side, profile):
    if side == "A" and profile == "full" and aborted(folder):
        return folder / "A-recovered.parquet"
    return folder / f"{side}-{profile}.parquet"


def split(first, size, attempt):
    if attempt(first, size):
        return [(first, size, "full")]
    if size == 1:
        return [(first, 1, "core")]
    left = size // 2
    return split(first, left, attempt) + split(first + left, size - left, attempt)


def historical(src, ids, folder, exe, models, digest, check):
    def run(file, offset, n, dest, mode):
        try:
            if mode == "full" and aborted(dest):
                return None
            return evaluate(
                file,
                ids[offset : offset + n],
                dest,
                "A",
                exe,
                mode,
                models,
                digest,
                check,
                threads=4,
                batch_size=128,
            )
        except subprocess.CalledProcessError as exc:
            if exc.returncode != 1 or mode != "full" or not aborted(dest):
                raise
            return None

    output = run(src, 0, len(ids), folder, "full")
    if output is not None:
        return output
    work = folder / "replay"
    if not check:
        work.mkdir(exist_ok=True, mode=0o700)
    records = []
    inputs = pq.read_table(src)

    def part(offset, n):
        return work / f"{offset:04d}-{n:04d}"

    def attempt(offset, n):
        dest = part(offset, n)
        file = dest / "input.parquet"
        reference = inputs.slice(offset, n)
        if not check:
            dest.mkdir(mode=0o700, exist_ok=True)
            if not file.exists():
                pq.write_table(reference, file)
        require(pq.read_table(file).equals(reference), "different child input")
        result = run(file, offset, n, dest, "full")
        entry = {"start": offset, "count": n, "input": sha(file)}
        if result is None:
            entry["aborted"] = sha(dest / "A-full.log")
            if n == 1:
                entry["core"] = run(file, offset, n, dest, "core")[1]
        else:
            entry["full"] = result[1]
        records.append(entry)
        return result is not None

    plan = []
    for i in range(0, len(ids), 256):
        plan.extend(split(i, min(256, len(ids) - i), attempt))
    failed = [i for i, n, k in plan if k == "core"]
    require(failed, "could not reproduce aborted batch on any individual")
    tables = [pq.read_table(part(i, n) / f"A-{k}.parquet") for i, n, k in plan]
    schema = next(
        t.schema for t, (_, _, k) in zip(tables, plan, strict=True) if k == "full"
    )
    blocks = []
    for t, (_, n, mode) in zip(tables, plan, strict=True):
        if mode == "core":
            require(
                n == 1
                and set(schema.names) - set(t.column_names)
                == set(FULL) - set(CORE) | AUX,
                "unexpected missing columns",
            )
            t = pa.Table.from_arrays(
                [
                    t[f.name] if f.name in t.column_names else pa.nulls(1, type=f.type)
                    for f in schema
                ],
                names=schema.names,
            )
        blocks.append(t)
    result = pa.concat_tables(blocks, promote_options="default")
    path = endpoint(folder, "A", "full")
    receipt = path.with_suffix(".json")
    log = path.with_suffix(".log")
    if not check and not receipt.exists():
        require(not path.exists() and not log.exists(), "partial assembly")
        pq.write_table(result, path)
        with log.open("xb") as f:
            f.write(ERROR)
    combined = pq.read_table(path)
    require(log.read_bytes() == ERROR and combined.equals(result), "altered assembly")
    for name in AUX:
        require(
            [i for i, x in enumerate(combined[name].is_null().to_pylist()) if x]
            == failed,
            "lost failure markers",
        )
    record = {
        "source": sha(src),
        "revision": REV["A"],
        "binary": digest,
        "rows": len(ids),
        "failed": failed,
        "children": records,
        "output": sha(path),
        "log": sha(log),
    }
    if not check and not receipt.exists():
        save(receipt, record)
    require(json.loads(receipt.read_text()) == record, "changed replay")
    return parquet(path, "full", ids, True), sha(receipt)
