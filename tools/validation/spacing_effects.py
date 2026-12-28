"""Follow U+180E through all columns before and after the correction.

The paired synthetic control uses U+2060 in the same positions. Only direct
reference calls may contribute to the separate R comparison.
"""

import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from collect import command, model_hashes
from panel import FULL, LX, inventory, published, require, sha
from perf.signature import PROFILES, api, parquet, source
from reference import events
from run_python import verify
from spacing_cases import cases, reference


def save(path, data):
    with path.open("x") as f:
        json.dump(data, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


def examples():
    docs = cases()
    pairs = {k: k.replace("180e-", "2060-") for k in docs if k.startswith("180e-")}
    require(
        len(pairs) == 10
        and all(
            docs[k].replace("\u180e", "\u2060") == docs[v] for k, v in pairs.items()
        ),
        "unexpected controls",
    )
    return docs, pairs


def lx_cases(docs):
    marks = "\u180e\u200b\u2060"
    keys = {k for k, text in docs.items() if any(c in text for c in marks)}
    require(len(keys) == 30, "LX panel size")
    return keys


def native(a):
    docs, pairs = examples()
    output = a.output
    output.mkdir(mode=0o700)

    def freeze():
        require(inventory("B") == model_hashes(a.models), "model package")
        return {k: sha(getattr(a, k)) for k in ("prior", "current", "api", "index")}

    proof = freeze()
    src = output / "cases.parquet"
    stream = output / "input.bin"
    pq.write_table(
        pa.table({"document_id": list(docs), "text": list(docs.values())}), src
    )
    ids, meta = source(src, stream)
    data = {}
    reports = {}
    for profile in ("core", "full"):
        sides = {}
        for side in ("prior", "current"):
            path = output / f"{side}-{profile}.parquet"
            subprocess.run(
                command(getattr(a, side), a.models, src, path, profile, True),
                check=True,
            )
            sides[side] = parquet(path, profile, ids, profile == "full")
            if profile == "full":
                require(
                    not sides[side]
                    .subset(PROFILES["core"])
                    .delta(data["core"][side])
                    .any(),
                    "profile disagreement",
                )
        data[profile] = sides
        out = output / (profile + ".bin")
        with out.open("xb") as stdout:
            subprocess.run(
                [a.api, stream, a.models, profile, a.index, "2", "-", "1"],
                check=True,
                stdout=stdout,
            )
        library, _ = api(out, profile, ids, 1)
        expected = sides["current"]
        require(
            not expected.delta(library).any()
            and expected.fingerprint() == library.fingerprint(),
            "API differs from CLI",
        )
        delta = sides["prior"].delta(expected)
        if a.lx:
            affected = lx_cases(docs) if profile == "full" else set()
            columns = set(sides["prior"].cross(expected)["columns"])
            require(columns <= LX, "other metrics changed")
        else:
            affected = set(pairs)
        require(
            {k for k, row in zip(ids, delta, strict=True) if row.any()} == affected,
            "unexpected changed texts",
        )
        # Compare the bit mask and numbers (including pairs of NaNs) separately.
        for left, right in pairs.items():
            i, j = ids.index(left), ids.index(right)
            require(
                np.array_equal(expected.missing[i], expected.missing[j])
                and np.array_equal(
                    expected.values[i], expected.values[j], equal_nan=True
                ),
                f"paired negative control {left}",
            )
        reports[profile] = {
            "cells": int(delta.size),
            "changed": int(delta.sum()),
            "documents": int(delta.any(1).sum()),
            "paired": len(pairs) * len(expected.names),
            "columns": sides["prior"].cross(expected)["columns"],
            "current": expected.fingerprint(),
            "prior": sides["prior"].fingerprint(),
        }
    require(
        freeze() == proof
        and sha(src) == meta["sha256"]
        and sha(stream) == meta["content"],
        "changed inputs",
    )
    save(
        output / "native.json",
        {"artifacts": proof, "input": meta["sha256"], "profiles": reports},
    )
    print(
        {p: (r["cells"], r["changed"], len(r["columns"])) for p, r in reports.items()}
    )


def direct(a):
    docs, pairs = examples()
    keys = lx_cases(docs) if a.lx else set(pairs)
    inputs = {k: text for k, text in docs.items() if k in keys}
    positions = len(inputs) * len(FULL)
    p = a.output
    src = p / "cases.parquet"
    state = json.loads((p / "native.json").read_text())
    ids = list(docs)
    require(
        pq.read_table(src).to_pydict()
        == {"document_id": ids, "text": list(docs.values())}
        and sha(src) == state["input"],
        "input changed",
    )
    path = p / "reference.log"
    record = p / "reference.json"
    if record.exists():
        proof = verify(a.reference)
        require(
            json.loads(record.read_text()) == {"identity": proof, "digest": sha(path)},
            "reference changed",
        )
        rows = events(path, set(FULL), set(inputs))
    else:
        rows, proof = reference(a.reference, a.network, inputs, path, FULL, a.memory)
        save(record, {"identity": proof, "digest": sha(path)})
    require(
        list(rows) == list(inputs)
        and all(r["done"] and set(r["values"]) == set(FULL) for r in rows.values()),
        "incomplete R",
    )
    summary = {}
    for side in ("prior", "current"):
        results = parquet(p / f"{side}-full.parquet", "full", ids, True)
        require(
            results.fingerprint() == state["profiles"]["full"][side],
            "native output changed",
        )
        same = 0
        mismatch = Counter()
        failed = Counter()
        for k, r in rows.items():
            i = ids.index(k)
            for j, name in enumerate(results.names):
                v = r["values"][name]
                if not published(v):
                    failed[(name, str(v))] += 1
                elif not results.missing[i, j] and results.values[i, j] == v:
                    same += 1
                else:
                    mismatch[name] += 1
        summary[side] = {
            "equal": same,
            "different": dict(mismatch),
            "unavailable": [[k, v, n] for (k, v), n in sorted(failed.items())],
        }
        print(side, same, sum(mismatch.values()), sum(failed.values()))
        require(
            same + sum(mismatch.values()) + sum(failed.values()) == positions, "total"
        )
    save(
        p / "direct.json",
        {"reference": proof, "results": summary, "positions": positions},
    )
    if a.lx:
        require(summary["current"]["equal"] == positions, "different LX results")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_subparsers(dest="mode", required=True)
    host = group.add_parser("native")
    for key in ("prior", "current", "api", "models", "index", "output"):
        host.add_argument(key, type=Path)
    ref = group.add_parser("direct")
    ref.add_argument("output", type=Path)
    ref.add_argument("reference", type=Path)
    ref.add_argument("network")
    ref.add_argument("--memory", default="2800m")
    for sub in (host, ref):
        sub.add_argument("--lx", action="store_true", help="audit the LX-only split")
    args = parser.parse_args()
    if args.mode == "native":
        native(args)
    else:
        direct(args)
