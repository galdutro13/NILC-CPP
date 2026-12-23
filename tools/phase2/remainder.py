"""Partition / rejoin original runs by ID after a change in the time budget.

Preserve complete original lines byte-for-byte. Record only digests and totals
in the public manifest. The partial file and the corpus stay in scratch.
"""

import argparse
import json
import pathlib
import re

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from trial import D, digest


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("fold")
    cli.add_argument("partial", help="label with .ref.tmp from the stopped oracle")
    cli.add_argument("remaining")
    cli.add_argument("subset")
    cli.add_argument("--merge", metavar="ORACLE_LABEL")
    args = cli.parse_args()
    if not all(re.fullmatch(r"[a-zA-Z0-9_-]+", x) for x in vars(args).values() if x):
        raise ValueError("invalid label")
    root = D / "data"
    source = root / (args.fold + ".parquet")
    original = root / (args.partial + ".ref.tmp")
    part = root / (args.subset + ".ref")
    rest = root / (args.remaining + ".parquet")
    kept = root / (args.subset + ".parquet")
    report = pathlib.Path("reports/phase2", args.subset + ".json")
    cols = sorted(pathlib.Path("tools/core").read_text().strip().split(","))
    table = pq.read_table(source, use_threads=False)
    keys = table["document_id"]
    if keys.null_count or len(keys) != pc.count_distinct(keys).as_py():
        raise ValueError("source IDs must be unique")
    seen = set()

    def checked_lines(path, partial=False):
        with path.open("rb") as handle:
            for line in handle:
                if not line.endswith(b"\n") and partial:
                    break
                item = json.loads(line)
                if (
                    not line.endswith(b"\n")
                    or item["id"] in seen
                    or sorted(item.get("values", {})) != cols
                ):
                    raise ValueError("incomplete, duplicate or invalid oracle entry")
                seen.add(item["id"])
                yield line

    if not args.merge:
        if any(p.exists() for p in [part, kept, rest, report]):
            raise FileExistsError("use a fresh label")
        with part.open("xb") as dest:
            dest.writelines(checked_lines(original, True))
        matches = pc.is_in(keys, value_set=pa.array(list(seen)))
        if not seen or pc.sum(matches).as_py() != len(seen):
            raise ValueError("unknown or missing ID")
        pq.write_table(table.filter(matches), kept)
        pq.write_table(table.filter(pc.invert(matches)), rest)
        data = {
            "fold": args.fold,
            "original": digest(source),
            "rows": len(keys),
            "partial": args.partial,
            "retained": len(seen),
            "retained_source": digest(kept),
            "retained_oracle": digest(part),
            "remaining": args.remaining,
            "pending": len(keys) - len(seen),
            "pending_source": digest(rest),
        }
    else:
        data = json.loads(report.read_text())
        if (
            data["original"],
            data["retained_source"],
            data["retained_oracle"],
            data["pending_source"],
        ) != tuple(map(digest, (source, kept, part, rest))):
            raise ValueError("partition changed")
        tail = root / (args.merge + ".ref")
        complete = root / (args.partial + ".ref")
        if complete.exists():
            raise FileExistsError(complete)
        tmp = complete.with_suffix(".merged.tmp")
        with tmp.open("xb") as dest:
            dest.writelines(checked_lines(part))
            if seen != set(pq.read_table(kept, columns=["document_id"])[0].to_pylist()):
                raise ValueError("mismatched retained IDs")
            dest.writelines(checked_lines(tail))
        if seen != set(keys.to_pylist()):
            raise ValueError("incomplete merged set")
        tmp.rename(complete)
        data.update(
            tail=args.merge, pending_oracle=digest(tail), joined=digest(complete)
        )
    report.write_text(json.dumps(data, indent=2) + "\n")
    print(data)


if __name__ == "__main__":
    main()
