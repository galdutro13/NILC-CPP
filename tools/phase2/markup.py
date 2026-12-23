"""Compare the C++ markup removal to the exact pattern shipped by Text.__init__.

No text or per-document keys are written. A budget excludes very expensive
*microbenchmark* requests to Python only. The CLI processes all input as usual.
"""

import argparse
import ast
import json
import os
import pathlib
import random
import re
import struct
import subprocess
import time

import pyarrow.parquet as pq

D = pathlib.Path(os.environ["D"])
Q = pathlib.Path(os.getenv("Q", D / "phase2"))


def pattern():
    base = pathlib.Path(os.environ["N"]) / "text_metrics/base.py"
    matches = [
        node.value
        for node in ast.walk(ast.parse(base.read_text()))
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and "(?P<name>.*)" in node.value
    ]
    if len(matches) != 1:
        raise ValueError("unrecognized markup rule")
    return re.compile(matches[0], re.VERBOSE | re.DOTALL)


def samples(fold):
    if fold != "random":
        for batch in pq.ParquetFile(D / f"data/{fold}.parquet").iter_batches(
            batch_size=512, columns=["text"], use_threads=False
        ):
            yield from batch[0].to_pylist()
        return
    rng = random.Random(787012)
    units = [
        "<a>",
        "</a>",
        "<x>",
        "</x>",
        "<",
        "</",
        ">",
        ">",
        "<a>b>",
        "</a>b>",
        "a",
        "b",
        ".",
        "*",
        "[",
        "]",
        "(",
        ")",
        "•",
        "é",
        "🍀",
        "\n",
        "\0",
        "𐍈",
        "á",
        ">",
        "<",
        "ß",
        "/",
    ]
    for _ in range(100000):
        yield "".join(rng.choices(units, k=rng.randrange(52)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folds", nargs="+")
    parser.add_argument("--exe", type=pathlib.Path, default=Q / "build/test-markup")
    parser.add_argument("--budget", type=int, default=100000000)
    args = parser.parse_args()
    rule = pattern()
    frame = struct.Struct("=I")
    for fold in args.folds:
        start = time.monotonic()
        count = skipped = changed = total = 0
        cpp_s = re_s = 0.0
        pending = []

        def check(pending=pending, fold=fold):
            nonlocal count, changed, cpp_s, re_s, total
            data = bytearray()
            for text in pending:
                raw = text.encode()
                total += len(raw)
                data += frame.pack(len(raw))
                data += raw
            t = time.monotonic()
            out = subprocess.run(
                [args.exe, "--pipe"], input=data, stdout=subprocess.PIPE, check=True
            ).stdout
            cpp_s += time.monotonic() - t
            i = 0
            for text in pending:
                (n,) = frame.unpack_from(out, i)
                i += frame.size
                t = time.monotonic()
                expected = rule.sub("", text)
                re_s += time.monotonic() - t
                if expected != out[i : i + n].decode():
                    raise ValueError(f"difference in {fold}, case {count}")
                changed += text != expected
                count += 1
                i += n
            if i != len(out):
                raise ValueError("incorrect framing")
            pending.clear()

        for text in samples(fold):
            if text.count("<") * text.count(">") * len(text) > args.budget:
                skipped += 1
                continue
            pending.append(text)
            if len(pending) == 4096:
                check()
        if pending:
            check()
        print(
            json.dumps(
                {
                    "fold": fold,
                    "compared": count,
                    "removed": changed,
                    "outside_microbench": skipped,
                    "bytes": total,
                    "cpp_pipe_s": cpp_s,
                    "python_re_s": re_s,
                    "wall": time.monotonic() - start,
                }
            ),
            flush=True,
        )


if __name__ == "__main__":
    main()
