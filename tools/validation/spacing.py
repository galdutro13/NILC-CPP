"""Count possible separator differences in the full pt-BR sampling frame.

Read only the bodies used for the experiment. Never export the documents.
"""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import carolina

EXTRAS = "\u00ad\u180e\u200b\u200c\u200d\u2060\ufeff"
WATCH = {chr(i) for i in range(0x110000) if chr(i).isspace()} | set(EXTRAS)


def scan(root, visit=None):
    manifest = Path(carolina.__file__).with_suffix(".sha256")
    counts = Counter()
    records = []
    languages = Counter()
    files = manifest.read_text().splitlines()
    if len(files) != 554:
        raise ValueError("unexpected number of files")
    for i, line in enumerate(files, 1):
        digest, relative = line.split("  ", 1)
        src = root / relative
        with src.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError("changed file")
        for uid, header, body in carolina.documents(src):
            labels = [
                x.get("ident", "?")
                for x in header.findall(".//{*}langUsage/{*}language")
            ]
            languages[",".join(labels)] += 1
            if labels != ["pt-BR"]:
                continue
            text, _ = carolina.content(body)
            counts.update(c for c in WATCH if c in text)
            categories = [
                x.get("target", "").lstrip("#")
                for x in header.iter("{*}catRef")
                if x.get("scheme") == "#Source_typology"
            ]
            records.append(
                {
                    "uid": uid,
                    "genre": ",".join(categories) or "?",
                    "source": carolina.source_name(header)[1],
                    "length": len(text),
                    "text_sha": hashlib.sha256(text.encode()).hexdigest(),
                }
            )
            if visit is not None:
                visit(records[-1].copy(), text)
        if i % 40 == 0:
            print(i, len(records), counts["\u180e"], flush=True)
    if languages != {"pt": 1672007, "pt-BR": 436992}:
        raise ValueError("eligibility")
    carolina.validate("frame", records)
    return {
        "version": carolina.REVISION,
        "frame": carolina.EXPECTED["frame"],
        "files": len(files),
        "eligible": len(records),
        "characters": sum(r["length"] for r in records),
        "documents": {f"U+{ord(c):04X}": counts[c] for c in sorted(WATCH)},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = scan(args.root)
    with args.output.open("x") as out:
        json.dump(result, out, indent=2)
        out.write("\n")
    print(result["eligible"], result["characters"], result["documents"]["U+180E"])
