"""Select unmodified original JSONL records for a subset of completed runs.

Reject repeated keys, partial results or changed texts. This saves expensive
repeat calls for documents already scored with the same pinned resources.
"""

import argparse
import json

import pyarrow.parquet as pq

from signoff import checked_name
from trial import CORE, D


def originals(path):
    for line in path.open("rb"):
        item = json.loads(line)
        if not line.endswith(b"\n") or sorted(item.get("values", {})) != CORE:
            raise ValueError("incomplete reference")
        yield item["id"], line


def documents(path):
    result = {}
    for batch in pq.ParquetFile(path).iter_batches(
        4096, columns=["document_id", "text"], use_threads=False
    ):
        for key, text in zip(batch[0].to_pylist(), batch[1].to_pylist(), strict=True):
            if key is None or text is None or key in result:
                raise ValueError("missing or duplicate replay input")
            result[key] = text
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("subset", type=checked_name)
    parser.add_argument("runs", nargs="+", help="fold=reference")
    args = parser.parse_args()
    root = D / "data"
    subset = documents(root / f"{args.subset}.parquet")
    selected = {}
    for run in args.runs:
        fold, label = map(checked_name, run.split("="))
        sample = documents(root / f"{fold}.parquet")
        for key, line in originals(root / f"{label}.ref"):
            original = sample.pop(key)
            if key in subset:
                if key in selected or original != subset[key]:
                    raise ValueError("duplicate result or different input text")
                selected[key] = line
        if sample:
            raise ValueError("incomplete source run")
    if not subset or selected.keys() != subset.keys():
        raise ValueError(f"reference coverage {len(selected)}/{len(subset)}")
    with (root / f"{args.subset}.ref").open("xb") as output:
        for key in subset:
            output.write(selected[key])
    print(len(subset), "original JSONL records")


if __name__ == "__main__":
    main()
