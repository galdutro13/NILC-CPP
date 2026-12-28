"""Validate a NEW export against the inspected NILC-Metrix resource package.

This is distinct from validating the exact models-B.sha256 used in the study.
The database can reorder TeP rows. Compare the full multiset and record the
local file hash, since the index and any new receipts must use the local bytes.
"""

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path

REPORTS = Path(__file__).resolve().parents[2] / "reports/validation"
TEP_SORTED = "c70f292a1163c13486181d327c112781cf546e98f7eb5a38b7cff3f1b707a3a9"


def known():
    pack = json.loads((REPORTS / "reexport.json").read_text())
    base = {}
    for line in (REPORTS / "models-B.sha256").read_text().splitlines():
        digest, name = line.split("  ", 1)
        base[name] = digest
    actual = pack["exported"]
    if (
        len(base) != 21
        or base != pack["original"]
        or base.keys() != actual.keys()
        or {k for k in base if actual[k] != base[k]} != {"tep.tsv", "psy.tsv"}
    ):
        raise ValueError("inconsistent export evidence")
    return actual


def verify(models, expected, canonical):
    local = {}
    for name in sorted(expected):
        path = models / name
        if not path.is_file():
            raise ValueError(f"missing {name}")
        with path.open("rb") as stream:
            if name == "tep.tsv":
                data = stream.read()
                rows = data.split(b"\n")
                if rows.pop() != b"":
                    raise ValueError("truncated TeP row")
                ordered = b"\n".join(sorted(rows)) + b"\n"
                if hashlib.sha256(ordered).hexdigest() != canonical:
                    raise ValueError("different TeP rows or multiplicities")
                local[name] = hashlib.sha256(data).hexdigest()
            else:
                local[name] = hashlib.file_digest(stream, "sha256").hexdigest()
                if local[name] != expected[name]:
                    raise ValueError(f"unexpected {name}")
    return local


def save(destination, hashes):
    # Publish a complete manifest, without replacing any existing file.
    with tempfile.NamedTemporaryFile(dir=destination.parent, mode="w") as f:
        for name, digest in sorted(hashes.items()):
            print(digest, name, sep="  ", file=f)
        f.flush()
        os.link(f.name, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("models", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    if args.destination.resolve().is_relative_to(args.models.resolve()):
        parser.error("save the manifest outside the model directory")
    hashes = verify(args.models, known(), TEP_SORTED)
    save(args.destination, hashes)
    print(f"verified {len(hashes)} reexported files")


if __name__ == "__main__":
    main()
