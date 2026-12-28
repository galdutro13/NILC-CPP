"""Encode B's lexical records in A's file formats for one cost sensitivity.

No binary or published reference resource is changed. DELAF v1 selects
the first record per key. Also keep every unselected record. The class-
independent fallback is an algorithmic difference that v1 cannot encode.
"""

import argparse
import itertools
import json
import os
import sys
from pathlib import Path

from signature import check, sha

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from panel import inventory
from trajectory import PATTERNS_9


def equivalent_inventory(side, shared=False):
    if not shared or side == "B":
        return inventory(side)
    check(side == "A", "unknown version")
    return {
        **inventory("B"),
        "brwac.tsv": "e6f3a31b03c93cf48a8b00116cb44ef5d023d85ae3e1427647b8aac6de81ef11",
        "delaf.tsv": "93f812a5fa445822eacdde94eaf158eec2ddba2d74b101e104c27e4dccde81bc",
        "hyp.tsv": "c1a9a5dd2fdb3e279b759e6bde06d8d4deb4edeb1dc9e1b934b389f8bc823103",
        "nouns.tsv": "051cccff1bbb30110ba5d6b8ae01640602625016879f6bdca34accd7bda87e0a",
        "patterns.json": PATTERNS_9,
    }


def convert(source, out):
    result = {"delaf_records": 0, "selected": 0, "different_fallback": 0}
    for name in ("brwac", "hyp", "nouns", "delaf"):
        fname = name + ".tsv"
        with (source / fname).open("rb") as stream, (out / fname).open("xb") as writer:
            mode = "2691373903" if name == "brwac" else "preferred"
            check(next(stream).decode() == f"#nilc-{name}-v2\t{mode}\n", "schema")
            if name != "delaf":
                for row in stream:
                    writer.write(row)
                continue

            def key(line):
                return line.split(b"\t", 1)[0]

            for word, group in itertools.groupby(stream, key):
                records = []
                for raw in group:
                    w, pos, lemma, flag = raw.rstrip(b"\n").split(b"\t")
                    check(w == word and flag in (b"0", b"1"), "DELAF v2")
                    records.append((flag, lemma, pos))
                records.sort(key=lambda x: (x[0] != b"1", x[1], x[2]))
                selected = set()
                for flag, lemma, pos in records:
                    check(
                        (flag == b"1") == (pos not in selected), "inconsistent winner"
                    )
                    selected.add(pos)
                    writer.write(b"\t".join((word, pos, lemma)) + b"\n")
                result["delaf_records"] += len(records)
                result["selected"] += len(selected)
                result["different_fallback"] += records[0][1] != min(
                    x[1] for x in records
                )
    return result


def main(args):
    a, b = inventory("A"), inventory("B")
    args.dest.mkdir(mode=0o700, exist_ok=False)
    for name, h in b.items():
        check(sha(args.new / name) == h, "input changed")
        if name not in {
            "delaf.tsv",
            "brwac.tsv",
            "nouns.tsv",
            "hyp.tsv",
            "patterns.json",
        }:
            (args.dest / name).symlink_to((args.new / name).resolve())
    check(sha(args.old / "patterns.json") == a["patterns.json"], "old patterns")
    old = json.loads((args.old / "patterns.json").read_text())
    new = json.loads((args.new / "patterns.json").read_text())
    for field in ("positive", "negative"):
        check(
            [
                v.replace("[A-Za-z]*", r"[^\W\d_]*").replace("-", r"\-")
                for v in old[field]
            ]
            == new[field],
            "unexpected lexical change",
        )
    old["patterns"] = new["patterns"]
    patterns = args.dest / "patterns.json"
    patterns.write_text(json.dumps(old, ensure_ascii=False))
    check(sha(patterns) == PATTERNS_9, "unexpected pattern format")
    result = convert(args.new, args.dest)
    result["hashes"] = {name: sha(args.dest / name) for name in b}
    check(
        result["hashes"] == equivalent_inventory("A", True), "converted record checksum"
    )
    with args.receipt.open("x") as f:
        json.dump(result, f, indent=2)
    print({k: v for k, v in result.items() if k != "hashes"})
    print({k: v for k, v in result["hashes"].items() if v != b[k]})


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    for k in ("old", "new", "dest", "receipt"):
        cli.add_argument(k, type=Path)
    main(cli.parse_args())
