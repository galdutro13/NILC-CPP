"""Check a clean export against the frozen resources and both output profiles.

The input directory contains official.parquet. Create the reference once
with tests/portability.py --freeze using the original candidate (22a1704).
Run this check in a fresh directory outside either model tree.
"""

import argparse
import json
import math
import subprocess
from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from boundaries import sha
from collect import model_hashes
from panel import CORE, FULL, inventory, require, same


def equivalent(base, new):
    original, exported = model_hashes(base), model_hashes(new)
    require(original == inventory("B"), "wrong baseline")
    require(original.keys() == exported.keys(), "resources changed")
    diff = sorted(k for k in original if original[k] != exported[k])
    require(set(diff) <= {"psy.tsv", "tep.tsv"}, "unverified resources " + str(diff))
    tables = [sorted((p / "tep.tsv").read_bytes().splitlines()) for p in (base, new)]
    require(tables[0] == tables[1], "different TeP entries or multiplicities")
    results = Counter(tep=len(tables[0]))
    with (base / "psy.tsv").open() as old, (new / "psy.tsv").open() as other:
        for x, y in zip(old, other, strict=True):
            key, *scores = x.rstrip("\n").split("\t")
            found, *actual = y.rstrip("\n").split("\t")
            require(key == found and len(scores) == len(actual) == 4, "psy row")
            results["words"] += 1
            for a, b in zip(map(float, scores), map(float, actual), strict=True):
                require(math.isfinite(a) and b in (a, min(7, max(1, a))), "psy value")
                results["scores"] += 1
                results["below"] += a < 1
                results["above"] += a > 7
                results["adjusted"] += a != b
    return {
        "original": original,
        "exported": exported,
        "changed": diff,
        "counts": results,
    }


def compare(source, ref, out, names):
    ids = pq.read_table(source, columns=["document_id"])[0]
    require(not ids.null_count and len(ids), "missing document ID")
    a, b = pq.read_table(ref), pq.read_table(out)
    require(
        a.schema == b.schema and a.column_names == ["document_id", *sorted(names)],
        "schema",
    )
    require(a[0].equals(ids) and b[0].equals(ids), "document order")
    for name in names:
        require(a.schema.field(name).type == pa.float64(), name)
        pairs = zip(a[name].to_pylist(), b[name].to_pylist(), strict=True)
        require(all(same(x, y) for x, y in pairs), f"difference in {out.name} {name}")
    return len(ids) * len(names)


def run(a):
    check = equivalent(a.base, a.models)
    sources = {"official": a.official, "synthetic": a.ref / "synthetic.parquet"}
    frozen = dict(check["original"], **{"official.parquet": sha(a.official)})
    require(
        frozen == json.loads((a.ref / "hashes.json").read_text()), "wrong reference"
    )
    paths = [a.exe, *sources.values(), *a.ref.glob("*-*.parquet")]
    hashes = [sha(p) for p in paths]
    a.output.mkdir()
    indices = [a.output / f"pack-{i}.idx" for i in range(2)]
    packs = [a.base, a.models]
    for pack, idx in zip(packs, indices, strict=True):
        subprocess.run([a.exe, "index", "--models", pack, "--output", idx], check=True)
    index_sha = [sha(p) for p in indices]
    different = index_sha[0] != index_sha[1]
    require(different == bool(check["changed"]), "index identity")
    common = [a.exe, "extract", "--models"]
    if different:
        for i, pack in enumerate(packs):
            out = a.output / f"rejected-{i}.parquet"
            result = subprocess.run(
                [
                    *common,
                    pack,
                    "--index",
                    indices[1 - i],
                    "--profile",
                    "core",
                    "--input",
                    a.official,
                    "--output",
                    out,
                    "--threads",
                    "1",
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            require(
                result.returncode
                and "stale lexical index" in result.stderr
                and not out.exists(),
                "mixed index should fail before publication",
            )
    values = {}
    for profile, names in [("core", CORE), ("full", FULL)]:
        for label, source in sources.items():
            ref = a.ref / f"{label}-{profile}.parquet"
            for indexed in (False, True):
                out = a.output / f"{label}-{profile}-{int(indexed)}.parquet"
                cmd = [
                    *common,
                    a.models,
                    "--input",
                    source,
                    "--output",
                    out,
                    "--profile",
                    profile,
                    "--threads",
                    "2" if indexed else "1",
                    "--batch-size",
                    "5" if indexed else "9",
                    "--prefetch",
                    "1" if indexed else "0",
                ]
                if indexed:
                    cmd += ["--index", indices[1]]
                subprocess.run(cmd, check=True)
                values[out.name] = compare(source, ref, out, names)
    require(
        [sha(p) for p in paths] == hashes and [sha(p) for p in indices] == index_sha,
        "inputs changed",
    )
    require(equivalent(a.base, a.models) == check, "resources changed")
    check.update(
        binary=hashes[0],
        indices=index_sha,
        rejected=2 if different else 0,
        values=values,
    )
    with (a.output / "receipt.json").open("x") as stream:
        json.dump(check, stream, sort_keys=True, indent=2)
        stream.write("\n")
    print(
        "matched", sum(values.values()), "rejected", check["rejected"], check["counts"]
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("exe", "base", "models", "official", "ref", "output"):
        cli.add_argument(key, type=Path)
    run(cli.parse_args())
