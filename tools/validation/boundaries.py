"""Factorial checks of markup, punctuation and token boundaries on complete texts."""

import argparse
import hashlib
import json
import re
import struct
import subprocess
import unicodedata
from collections import Counter
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from porttinari import read_trace

CLEAN = re.compile(
    r"<(?P<name>title|subtitle|url)>.*?</(?P=name)>|\[\.\.\.\]|\(\)|•", re.DOTALL
)
DASHES = (r"\s+-|-\s+", r"(?<=\s)-|-(?=\s)")
DIGITS = (r"[.,]", r"(?<!\d)[.,]|[.,](?!\d)")
PATTERNS = {
    f"digit{i}_dash{j}": re.compile(rf"\.{{2,}}|{dash}|{digit}|[!():;?—–]")
    for i, digit in enumerate(DIGITS)
    for j, dash in enumerate(DASHES)
}


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def cleanup(text):
    end = 0
    result = []

    def add(fragment):
        if not fragment:
            return
        if result and (fragment[0].isalpha() or fragment[0].isdecimal()):
            prev = next(
                (
                    c
                    for c in reversed(result[-1])
                    if not unicodedata.category(c).startswith("M")
                ),
                "",
            )
            if prev.isalpha() or prev.isdecimal():
                result.append(" ")
        result.append(fragment)

    for m in CLEAN.finditer(text):
        add(text[end : m.start()])
        end = m.end()
    add(text[end:])
    return "".join(result)


def pipe(exe, texts):
    buffer = bytearray()
    for text in texts:
        data = text.encode()
        buffer.extend(struct.pack("=I", len(data)))
        buffer.extend(data)
    result = subprocess.run(
        [exe, "--pipe"], input=buffer, stdout=subprocess.PIPE, check=True
    ).stdout
    i = 0
    for _ in texts:
        (n,) = struct.unpack_from("=I", result, i)
        i += 4
        yield result[i : i + n].decode()
        i += n
    if i != len(result):
        raise ValueError("invalid frame length")


def moving_ttr(items):
    width = min(len(items), 100)
    if width == 0:
        return 0.0
    counts = Counter(items[:width])
    result = [len(counts)]
    for i in range(width, len(items)):
        old = items[i - width]
        counts[old] -= 1
        if not counts[old]:
            del counts[old]
        counts[items[i]] += 1
        result.append(len(counts))
    return float(np.mean(np.asarray(result, dtype=float) / width))


def recount(raw, n):
    values = {}
    for variant, pattern in PATTERNS.items():
        marks = pattern.findall(raw)
        values[variant] = {
            "marks": len(marks),
            "punctuation_diversity": round(moving_ttr(marks), 5),
            "punctuation_ratio": round(len(marks) / n, 5) if n else 0.0,
        }
    return values


def analyze(args):
    config = json.loads((args.models / "config.json").read_text())
    args.output.mkdir(mode=0o700, exist_ok=False)
    inventory = {}
    for label in ("main-standard", "main-large", "main-extreme"):
        source = args.data / (label + ".parquet")
        selected = pq.read_table(source)
        ids = selected["document_id"].to_pylist()
        texts = selected["text"].to_pylist()
        old, new = (pipe(exe, texts) for exe in (args.old, args.new))
        trace = args.trace / (label + ".trace")
        result = []
        delta = []
        for i, (uid, text, x, y, doc) in enumerate(
            zip(ids, texts, old, new, read_trace(trace), strict=True)
        ):
            if cleanup(text) != y:
                raise ValueError("different marker classification")
            if x != y:
                delta.append(i)
            t = y
            for before, after in config["repls"]:
                t = t.replace(before, after)
            t = re.sub(r"\n{2,}", "\n", t)
            n = sum(map(len, doc))
            result.append(
                {"id": uid, "cleanup_changed": x != y, "tokens": n, **recount(t, n)}
            )
        dst = args.output / (label + ".json")
        dst.write_text(json.dumps(result))
        subset = args.output / (label + ".parquet")
        pq.write_table(selected.take(delta), subset, compression="zstd")
        inventory[label] = {
            "input": sha(source),
            "trace": sha(trace),
            "output": sha(dst),
            "subset": sha(subset),
        }
        print(
            label,
            len(result),
            "markup differences",
            len(delta),
            "characters",
            sum(len(texts[i]) for i in delta),
            flush=True,
        )
    inventory.update(
        old=sha(args.old), new=sha(args.new), config=sha(args.models / "config.json")
    )
    (args.output / "receipt.json").write_text(json.dumps(inventory, indent=2))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("old", "new", "data", "models", "trace", "output"):
        cli.add_argument("--" + arg, type=Path, required=True)
    analyze(cli.parse_args())
