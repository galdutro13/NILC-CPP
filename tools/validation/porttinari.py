"""Private UD Porttinari-base panels, fixed splits and original token boundaries."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

REV = "36e089fdf03ee8c2b4b6f643347b675b5d0f9d3f"
HASHES = {
    "dev": "208483e5f5a29a0f6b6e0fc1f6e6499a10a5f5cbde53fdad20b30bf146a9e316",
    "test": "6c8b36352bbee481448d5d354b38de1f80ddcde2ce2ffe9d1f0064c136d3d07d",
    "train": "b685d552f23dd0155072b11b1282d6e52dc7f4b57f335cc3486be23ef68c4ead",
}
UPOS = {"NOUN": "N", "PROPN": "N+Pr", "ADJ": "A", "VERB": "V", "AUX": "V", "ADV": "ADV"}
NLP = {
    "N": "N",
    "NPROP": "N+Pr",
    "ADJ": "A",
    "V": "V",
    "VAUX": "V",
    "PCP": "V",
    "ADV": "ADV",
    "PREP+ADV": "ADV",
}


def corpus(path):
    for split, digest in HASHES.items():
        file = path / f"pt_porttinari-ud-{split}.conllu"
        data = file.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"expected UD_Portuguese-Porttinari {REV} in {file}")
        for block in data.decode().strip().split("\n\n"):
            text = sid = None
            tokens = []
            last = 0
            for line in block.splitlines():
                if line.startswith("# sent_id = "):
                    sid = line.split(" = ", 1)[1]
                if line.startswith("# text = "):
                    text = line.split(" = ", 1)[1]
                if line.startswith("#"):
                    continue
                fields = line.split("\t")
                i, word = fields[:2]
                if "." in i:
                    continue
                if "-" in i:
                    last = int(i.split("-")[1])
                    tokens.append([word, []])
                else:
                    if int(i) > last:
                        tokens.append([word, []])
                    tokens[-1][1].append(fields)
            assert text and sid and re.fullmatch(r"FOLHA_DOC\d+_SENT\d+", sid)
            yield {
                "split": split,
                "doc": sid.split("_SENT")[0],
                "sid": sid,
                "text": text,
                "tokens": tokens,
            }


def partitions(sentences):
    docs = defaultdict(set)
    texts = defaultdict(set)

    def key(s):
        return " ".join(s["text"].lower().split())

    for s in sentences:
        docs[s["split"]].add(s["doc"])
        texts[s["split"]].add(key(s))
    # Retain the complete test partition. Filter earlier splits by both
    # document identity and normalized text, never by downstream scores.
    partitions = {}
    for part, prior in (("test", []), ("dev", ["test"]), ("train", ["test", "dev"])):
        partitions[part] = [
            s
            for s in sentences
            if s["split"] == part
            and all(s["doc"] not in docs[p] and key(s) not in texts[p] for p in prior)
        ]
    stats = {
        p: {
            "documents": len(docs[p]),
            "sentences": sum(s["split"] == p for s in sentences),
            "retained": len(v),
            "retained_docs": len({s["doc"] for s in v}),
        }
        for p, v in partitions.items()
    }
    stats["overlap"] = {
        a + "-" + b: {
            "documents": len(docs[a] & docs[b]),
            "texts": len(texts[a] & texts[b]),
        }
        for a, b in (("train", "test"), ("train", "dev"), ("dev", "test"))
    }
    return partitions, stats


def trace(exe, models, source, target):
    with tempfile.TemporaryDirectory() as root, target.open("xb") as output:
        subprocess.run(
            [
                str(exe),
                "extract",
                "--models",
                str(models),
                "--threads",
                "1",
                "--input",
                str(source),
                "--output",
                str(Path(root) / "output"),
                "--profile",
                "core",
                "--batch-size",
                "32",
                "--prefetch",
                "0",
            ],
            stderr=output,
            check=True,
            env=dict(os.environ, NILC_TRACE="1"),
        )


def read_trace(tracefile):
    doc = None
    with tracefile.open(encoding="utf8") as stream:
        for raw in stream:
            line = raw.rstrip("\n")
            if line == "DOC":
                if doc is not None:
                    yield doc
                doc = []
            elif line == "S":
                doc.append([])
            else:
                token, tag = line.rsplit(" ", 1)
                doc[-1].append((token, tag))
    if doc is not None:
        yield doc


def align(s, tagged):
    """Use only identical surface tokens, in order, including punctuation."""
    reference = [w for w, _ in s["tokens"]]
    actual = [
        (j, i, w, t) for j, sent in enumerate(tagged) for i, (w, t) in enumerate(sent)
    ]
    tokens = [r[2] for r in actual]
    if reference == tokens:
        return {i: row for i, row in enumerate(actual)}
    matched = {}
    for a, b, n in SequenceMatcher(
        None, reference, tokens, autojunk=False
    ).get_matching_blocks():
        for k in range(n):
            # A repeated spelling near a segmentation change can match more
            # than one position. Exclude it unless both neighbors also agree.
            if (
                reference.count(reference[a + k]) > 1
                or tokens.count(reference[a + k]) > 1
            ):
                if not (k > 0 and k + 1 < n):
                    continue
            matched[a + k] = actual[b + k]
    return matched


if __name__ == "__main__":
    import pyarrow as pa
    import pyarrow.parquet as pq

    parser = argparse.ArgumentParser()
    for name in ("ud", "exe", "models", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    sentences = list(corpus(args.ud))
    _, counts = partitions(sentences)
    print(json.dumps(counts))
    source = args.output / "porttinari.parquet"
    pq.write_table(
        pa.table(
            {
                "document_id": [s["sid"] for s in sentences],
                "text": [s["text"] for s in sentences],
            }
        ),
        source,
    )
    trace(args.exe, args.models, source, args.output / "ud.trace")
    print("tagged", sum(1 for _ in read_trace(args.output / "ud.trace")))
