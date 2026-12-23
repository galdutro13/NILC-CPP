"""Preserve the JSON input protocol while adjusting the order of dispatch."""

import json
import os
import pathlib
import sys

import pyarrow.compute as pc
import pyarrow.parquet as pq


def records(path, longest_first):
    columns = ["document_id", "text"]
    if longest_first:
        # The quadratic pairs of the original make a late straggler expensive.
        # This scheduler sees only source text. It never receives metric values.
        source = pq.read_table(path, columns=columns, use_threads=False)
        lengths = pc.cast(pc.binary_length(source[1]), "int64")
        breaks = pc.cast(
            pc.count_substring_regex(source[1], pattern=r"[.!?\n]"), "int64"
        )
        order = pc.sort_indices(
            pc.add(lengths, pc.multiply(breaks, 32)), sort_keys=[("", "descending")]
        )
        keys, texts = source.columns
        for j in order.to_numpy():
            yield keys[int(j)].as_py(), texts[int(j)].as_py()
    else:
        for batch in pq.ParquetFile(path).iter_batches(
            128, columns=columns, use_threads=False
        ):
            yield from zip(
                *(column.to_pylist() for column in batch.columns), strict=True
            )


def main():
    done = set()
    if saved := os.getenv("NILC_REF_DONE"):
        with pathlib.Path(saved).open() as handle:
            for line in handle:
                done.add(json.loads(line))
    for key, text in records(sys.argv[1], bool(os.getenv("NILC_REF_LONG"))):
        if key not in done:
            print(json.dumps([key, text]))


if __name__ == "__main__":
    main()
