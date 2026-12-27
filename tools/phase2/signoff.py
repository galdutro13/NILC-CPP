"""Build an aggregate per-metric audit from complete pinned Python runs.

The C++ Parquet files must have the input order. Python output may arrive
in any order. Reject duplicate IDs, including overlap across folds. Never
publish individual values, document identifiers, or document text.
"""

import argparse
import csv
import json
import pathlib
import re
import subprocess
import sys

import pyarrow as pa
import pyarrow.parquet as pq
from provenance import verify
from trial import CORE, D, Q, digest


def checked_name(value):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("invalid file label")
    return value


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label", type=checked_name, help="report prefix")
    cli.add_argument(
        "prefix", type=checked_name, help="C++ outputs in Q/out/<prefix>-<fold>"
    )
    cli.add_argument("folds", nargs="+", help="input fold or fold=reference label")
    cli.add_argument(
        "--query-errors",
        type=checked_name,
        help="independent original database error replay in D/data",
    )
    args = cli.parse_args()
    data = D / "data"
    (data / "phase2").mkdir(exist_ok=True)
    dest = pathlib.Path("reports/phase2")
    dest.mkdir(parents=True, exist_ok=True)
    seen = set()
    totals = {
        name: {
            "metric": name,
            "rows": 0,
            "equal": 0,
            "nan": 0,
            "missing_or_exception": 0,
            "divergent": 0,
            "max_abs": 0.0,
        }
        for name in CORE
    }
    runs = []
    for pair in args.folds:
        fold, _, label = pair.partition("=")
        fold, label = checked_name(fold), checked_name(label or fold)
        inp = data / f"{fold}.parquet"
        out = Q / "out" / f"{args.prefix}-{fold}"
        ref = data / f"{label}.ref"
        if not ref.is_file():
            raise FileNotFoundError(f"complete .ref required for {label}")
        originals = verify(ref, inp, "python", "core")
        native = verify(out, inp, "cpp", "core")
        ids = pq.read_table(inp, columns=["document_id"], use_threads=False)[0]
        keys = set(ids.to_pylist())
        if (
            not len(ids)
            or len(keys) != len(ids)
            or ids.null_count
            or seen.intersection(keys)
        ):
            raise ValueError(f"invalid or duplicate input ID in {fold}")
        seen.update(keys)
        schema = pq.ParquetFile(out).schema_arrow
        if (
            schema.names != ["document_id", *CORE]
            or any(schema.field(k).type != pa.float64() for k in CORE)
            or not ids.equals(
                pq.read_table(out, columns=["document_id"], use_threads=False)[0]
            )
        ):
            raise ValueError(f"schema or order mismatch in {fold}")
        with ref.open("rb") as f:
            for line in f:
                if not line.endswith(b"\n"):
                    raise ValueError(f"truncated oracle output in {label}")
                row = json.loads(line)
                if row.get("id") not in keys or sorted(row.get("values", {})) != CORE:
                    raise ValueError(
                        f"duplicate, missing or invalid Python result in {label}"
                    )
                keys.remove(row["id"])
        if keys:
            raise ValueError(f"incomplete Python output in {label}")
        run = f"{args.label}-{fold}"
        report = dest / f"{run}.csv"
        result = subprocess.run(
            [
                sys.executable,
                "tools/metrics.py",
                ref.name,
                out.resolve(),
                "phase2/" + run,
                *(
                    [inp.resolve(), (data / f"{args.query_errors}.queries").resolve()]
                    if args.query_errors
                    else []
                ),
            ],
            check=False,
        )
        if result.returncode not in (0, 1) or not report.is_file():
            raise RuntimeError("comparison failed")
        with report.open() as f:
            metrics = list(csv.DictReader(f))
        if [r["metric"] for r in metrics] != CORE:
            raise ValueError("missing metric")
        discrepant = 0
        for row in metrics:
            if any(
                int(row[k])
                for k in ("reference_failed", "unmatched_output", "unmatched_reference")
            ):
                raise ValueError("missing reference or result")
            c = totals[row["metric"]]
            c["rows"] += len(ids)
            for key in ("equal", "nan", "missing_or_exception", "divergent"):
                c[key] += int(row[key])
            c["max_abs"] = max(c["max_abs"], float(row["max_abs"]))
            discrepant += int(row["divergent"])
        # Do not publish a report if inputs changed during the comparison.
        if originals != verify(ref, inp, "python", "core") or native != verify(
            out, inp, "cpp", "core"
        ):
            raise ValueError("inputs changed during signoff")
        with (data / "phase2" / f"{run}.diff").open() as diff:
            changed = sum(1 for _ in diff)
        if bool(discrepant) != bool(result.returncode) or bool(discrepant) != bool(
            changed
        ):
            raise RuntimeError("inconsistent audit")
        runs.append(
            {
                "fold": fold,
                "oracle": label,
                "documents": len(ids),
                "cells": len(ids) * len(CORE),
                "different_docs": changed,
                "different_cells": discrepant,
                "input_sha256": digest(inp),
                "original_sha256": digest(ref),
                "original_manifest": originals,
                "result_manifest": native,
                "result_sha256": digest(out),
            }
        )
    for row in totals.values():
        if (
            not row["divergent"]
            and sum(row[k] for k in ("equal", "nan", "missing_or_exception"))
            != row["rows"]
        ):
            raise ValueError("inconsistent count")
    with (dest / f"{args.label}.csv").open("w") as f:
        writer = csv.DictWriter(
            f, list(next(iter(totals.values()))), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(totals.values())
    result = {
        "rows": len(seen),
        "metrics": len(CORE),
        "cells": len(CORE) * len(seen),
        "different_docs": sum(r["different_docs"] for r in runs),
        "different_cells": sum(r["different_cells"] for r in runs),
    }
    print(json.dumps(result))
    result["folds"] = runs
    if args.query_errors:
        result["query_evidence_sha256"] = digest(data / f"{args.query_errors}.queries")
    (dest / f"{args.label}.json").write_text(json.dumps(result, indent=2) + "\n")
    if result["different_cells"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
