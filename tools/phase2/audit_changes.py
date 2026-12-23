"""Confront every changed cell of two ordered C++ runs with the original.

Use changes.py on a single fold to prepare a replay, then obtain the .ref by
executing reference.py. Reject missing, duplicate or unrelated replay rows.
No text, offsets or IDs are written to the public report.
"""

import argparse
import csv
import json
import math
import pathlib

import numpy as np
import pyarrow.parquet as pq
from query_errors import load_evidence
from signoff import checked_name
from trial import CORE, D, Q, digest


def equivalent(key, value, expected, errors=()):
    if expected == "ValueError" and (key.endswith(("_min", "_max")) or key in errors):
        return value is None
    if expected == "LinAlgError" and key in ("lsa_span_mean", "lsa_span_std"):
        return value is None
    if not isinstance(expected, (float, int)) or value is None:
        return False
    return value == expected or (math.isnan(value) and math.isnan(expected))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["label", "fold", "base", "candidate", "subset", "reference"]:
        parser.add_argument(name, type=checked_name)
    parser.add_argument("--query-errors", type=checked_name)
    parser.add_argument(
        "--all-replay",
        action="store_true",
        help="also check unchanged cells in every selected row against Python",
    )
    args = parser.parse_args()
    root = D / "data"
    source = root / f"{args.fold}.parquet"
    sub = root / f"{args.subset}.parquet"
    ref = root / f"{args.reference}.ref"
    errors = (
        load_evidence(sub, root / f"{args.query_errors}.queries")
        if args.query_errors
        else {}
    )
    paths = [Q / "out" / (x + "-" + args.fold) for x in (args.base, args.candidate)]
    keys = pq.read_table(source, columns=["document_id"], use_threads=False)[0]
    old, new = [pq.read_table(fn, use_threads=False) for fn in paths]
    for table in (old, new):
        if (
            table.column_names != ["document_id", *CORE]
            or not table[0].equals(keys)
            or keys.null_count
        ):
            raise ValueError("schema or ID order mismatch")
    expected = {}
    with ref.open() as handle:
        for line in handle:
            item = json.loads(line)
            if (
                not line.endswith("\n")
                or item["id"] in expected
                or sorted(item.get("values", {})) != CORE
            ):
                raise ValueError("invalid reference entry")
            expected[item["id"]] = item["values"]
    sample = pq.read_table(sub, columns=["document_id", "text"], use_threads=False)
    text = dict(zip(sample[0].to_pylist(), sample[1].to_pylist(), strict=True))
    if len(text) != len(sample) or set(text) != expected.keys():
        raise ValueError("missing or extra reference IDs")
    changed = np.zeros(len(keys), dtype=bool)
    rows = []
    total = old_correct = new_correct = 0
    for key in CORE:
        before, after = old[key], new[key]
        a, b = before.to_numpy(), after.to_numpy()
        same = (a == b) | (np.isnan(a) & np.isnan(b))
        same &= before.is_null().to_numpy() == after.is_null().to_numpy()
        indices = np.flatnonzero(~same)
        changed[indices] = True
        x = y = 0
        for offset in indices:
            j = int(offset)
            value = expected[keys[j].as_py()][key]
            confirmed = errors.get(keys[j].as_py(), ())
            x += int(equivalent(key, before[j].as_py(), value, confirmed))
            y += int(equivalent(key, after[j].as_py(), value, confirmed))
        total += len(indices)
        old_correct += x
        new_correct += y
        rows.append((key, len(keys), len(indices), x, y))
    if int(changed.sum()) != len(text):
        raise ValueError("the number of changed rows differs from the replay")
    replay_equal = 0
    if args.all_replay:
        # Read the values from the large production file itself. Recomputing
        # the short subset could conceal a dependency on order or batch size.
        for offset in np.flatnonzero(changed):
            idx = int(offset)
            doc = keys[idx].as_py()
            for key in CORE:
                replay_equal += int(
                    equivalent(
                        key,
                        new[key][idx].as_py(),
                        expected[doc][key],
                        errors.get(doc, ()),
                    )
                )
    # Check source bytes as well as IDs, streaming the source in bounded groups.
    offset = 0
    for batch in pq.ParquetFile(source).iter_batches(
        4096, columns=["document_id", "text"], use_threads=False
    ):
        for i in np.flatnonzero(changed[offset : offset + len(batch)]):
            j = int(i)
            if text.pop(batch[0][j].as_py()) != batch[1][j].as_py():
                raise ValueError("changed text in replay")
        offset += len(batch)
    if text:
        raise ValueError("unconsumed replay")
    result = {
        "documents": len(keys),
        "changed_docs": len(sample),
        "changed_cells": total,
        "old_equal_to_python": old_correct,
        "new_equal_to_python": new_correct,
        "input_sha256": digest(source),
        "replay_input_sha256": digest(sub),
        "original_sha256": digest(ref),
        "old_sha256": digest(paths[0]),
        "new_sha256": digest(paths[1]),
    }
    if args.query_errors:
        result["query_evidence_sha256"] = digest(root / f"{args.query_errors}.queries")
    if args.all_replay:
        result["replay_cells"] = len(sample) * len(CORE)
        result["replay_equal"] = replay_equal
    dest = pathlib.Path("reports/phase2", args.label)
    with dest.with_suffix(".csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            ["metric", "rows", "changed", "old_equal_to_python", "new_equal_to_python"]
        )
        w.writerows(rows)
    dest.with_suffix(".json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
    if new_correct != total or (
        args.all_replay and replay_equal != result["replay_cells"]
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
