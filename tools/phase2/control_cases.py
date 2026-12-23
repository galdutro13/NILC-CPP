"""Extract complete real texts with NUL or Python's ASCII information separators.

The generated input is private. Reuse the input order and remove repeated IDs.
"""

import argparse
import pathlib

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from signoff import checked_name
from trial import D


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=pathlib.Path)
    cli.add_argument("folds", nargs="+", type=checked_name)
    args = cli.parse_args()
    unique = {}
    for fold in args.folds:
        count = 0
        for batch in pq.ParquetFile(D / "data" / (fold + ".parquet")).iter_batches(
            4096, columns=["document_id", "text"], use_threads=False
        ):
            match = pc.or_(
                pc.match_substring(batch[1], "\x00"),
                pc.match_substring_regex(batch[1], r"[\x1c-\x1f]"),
            )
            for row in batch.filter(match).to_pylist():
                doc, text = row["document_id"], row["text"]
                if unique.setdefault(doc, text) != text:
                    raise ValueError("an ID refers to different texts")
                count += 1
        print(fold, count)
    if not unique:
        raise ValueError("no control characters found")
    table = pa.table({"document_id": list(unique), "text": list(unique.values())})
    with args.output.open("xb") as f:
        pq.write_table(table, f)
    print(len(table), "distinct documents")


if __name__ == "__main__":
    main()
