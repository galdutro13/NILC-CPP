"""Verify disjoint primary folds and the exact origin of the replay subsets.

Re-read UTF-8 bytes directly from the sampled Parquet files. Publish only
fold-level counts and file digests. The main samples are frozen in sample.py.
"""

import csv
import hashlib
import pathlib

import pyarrow.parquet as pq
from trial import D, digest

ROOT = pathlib.Path("reports/phase2")
SUBSETS = {
    "p2test": ["p2first", "p2remain"],
    "p2scale": ["p2extreme", "p2allscale"],
    "p2million": ["p2allmillion"],
}


def records(path):
    for chunk in pq.ParquetFile(path).iter_batches(
        4096, columns=["document_id", "text"], use_threads=False
    ):
        ids, text = chunk.columns
        if ids.null_count or text.null_count:
            raise ValueError(f"null input in {path.name}")
        for key, value in zip(ids.to_pylist(), text, strict=True):
            yield key, hashlib.sha256(value.as_buffer()).digest()


def main():
    all_ids, all_texts = set(), set()
    reports = []
    for file in ["folds.txt", "scale.txt", "million.txt"]:
        for line in (ROOT / file).read_text().splitlines():
            fold, size, expected = line.split()
            src = D / "data" / (fold + ".parquet")
            if digest(src) != expected:
                raise ValueError(f"unexpected digest of {fold}")
            docs = {}
            for key, text in records(src):
                if key in all_ids or text in all_texts:
                    raise ValueError(f"duplicate ID or text in {fold}")
                all_ids.add(key)
                all_texts.add(text)
                docs[key] = text
            if len(docs) != int(size):
                raise ValueError(f"unexpected size of {fold}")
            reports.append([fold, len(docs), expected, "", 0])
            for part in SUBSETS.get(fold, []):
                source = D / "data" / (part + ".parquet")
                count = 0
                for key, text in records(source):
                    if docs.pop(key, None) != text:
                        raise ValueError(f"unexpected row in {part}")
                    count += 1
                if not count:
                    raise ValueError(f"empty subset {part}")
                reports.append([part, count, digest(source), fold, count])
            if fold == "p2test" and docs:
                raise ValueError("incomplete split of p2test")
            print(fold, len(all_ids), len(all_texts), flush=True)
    with (ROOT / "fold-audit.csv").open("w") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            ["fold", "documents", "input_sha256", "subset_of", "rows_reused"]
        )
        writer.writerows(reports)


if __name__ == "__main__":
    main()
