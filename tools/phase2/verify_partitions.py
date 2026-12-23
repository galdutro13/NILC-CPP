"""Supplemental reference run in the pinned Python image.

Every interval searches the *original complete* string, with no endpos.
The first match crossing a proposed edge invalidates the whole proof.
Empty matches of this particular rule remove nothing. A successful piece
finishes at a non-empty match or at end of input. This proves by induction
that concatenating the ordered matches is equivalent to the original sub.
Only the regex call in Text is distributed. Report this separately from
the unmodified end-to-end invocation of the original NILC-Metrix.
"""

import argparse
import ast
import fcntl
import hashlib
import io
import itertools
import json
import multiprocessing as mp
import os
import pathlib
import random
import re
import runpy
import sys
import time

source = pathlib.Path("/opt/text_metrics/text_metrics/base.py")
state = pathlib.Path("/work/phase2/state")
text = ""
edges = []


def compiled():
    expressions = [
        node.value
        for node in ast.walk(ast.parse(source.read_text()))
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and "(?P<name>.*)" in node.value
    ]
    if len(expressions) != 1:
        raise ValueError("expected unique Text markup rule")
    return re.compile(expressions[0], re.VERBOSE | re.DOTALL)


rule = compiled()


def matches(i):
    start = time.monotonic()
    lo, hi = edges[i : i + 2]
    found = []
    for match in rule.finditer(text, lo):
        a, b = match.span()
        if b > hi:
            raise ValueError(f"proposed boundary crossed in piece {i}")
        if a != b:
            found.append([a, b])
        if b == hi:
            break
    if hi != len(text) and (not found or found[-1][1] != hi):
        raise ValueError(f"unconfirmed boundary in piece {i}")
    return {"index": i, "seconds": time.monotonic() - start, "spans": found}


def restore(rows):
    if sorted(rows) != list(range(len(edges) - 1)):
        raise ValueError("incomplete coverage")
    parts = []
    for i, lo in enumerate(edges[:-1]):
        hi = edges[i + 1]
        spans = rows[i]["spans"]
        if hi != len(text) and (not spans or spans[-1][1] != hi):
            raise ValueError("gap in match sequence")
        for a, b in spans:
            if not (lo <= a < b <= hi):
                raise ValueError("invalid match offsets")
            parts.append(text[lo:a])
            lo = b
        parts.append(text[lo:hi])
    return "".join(parts)


def test():
    global text, edges
    rng = random.Random(19217)
    for _ in range(12000):
        text = "".join(
            rng.choices(
                [
                    "<",
                    "</",
                    ">",
                    "<a>",
                    "</x>",
                    "\n",
                    "</a>",
                    "á",
                    "x",
                    "a",
                    "•",
                    "🍀",
                    "(",
                    ")",
                    "[",
                    "]",
                    "\x00",
                ],
                k=rng.randint(1, 65),
            )
        )
        cuts = [
            m.end()
            for m in rule.finditer(text)
            if m.end() != m.start() and m.end() < len(text)
        ]
        edges = [0, *cuts[:: rng.randint(1, 5)], len(text)]
        if restore({i: matches(i) for i in range(len(edges) - 1)}) != rule.sub(
            "", text
        ):
            raise ValueError("partition differential")
    text = "<x>um</x>"
    edges = [0, 3, len(text)]
    try:
        matches(0)
    except ValueError:
        pass
    else:
        raise ValueError("crossing accepted")
    print("12000 tests and invalid boundary passed")


def evaluate(clean, case, keys):
    # Scope the adapter to the private interpreter of this run. Leave
    # the image, source tree and the concurrent original processes intact.
    from text_metrics import base

    class LocalRegex:
        def __getattr__(self, name):
            return getattr(re, name)

        def sub(self, p, replacement, s, *args, **kw):
            if getattr(p, "pattern", None) == rule.pattern:
                if (
                    s != text
                    or p.flags != rule.flags
                    or replacement != ""
                    or args
                    or kw
                ):
                    raise ValueError("different regex operation")
                print("verified Text replacement", file=sys.stderr, flush=True)
                return clean
            return re.sub(p, replacement, s, *args, **kw)

    base.re = LocalRegex()
    sys.argv = ["/code/oracle.py", keys, "1"]
    sys.stdin = io.StringIO(json.dumps([case["document_id"], text]) + "\n")
    runpy.run_path(sys.argv[0], run_name="__main__")


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    global text, edges
    p = argparse.ArgumentParser()
    p.add_argument("label")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--metrics")
    p.add_argument("--also-direct", action="store_true")
    args = p.parse_args()
    if args.label == "selftest":
        return test()
    if not re.fullmatch("[A-Za-z0-9_-]+", args.label) or args.workers < 1:
        raise ValueError("invalid settings")
    job = state / (args.label + ".partition")
    fingerprint = {
        "input": digest(job),
        "reference": digest(source),
        "program": digest(pathlib.Path(__file__)),
        "interpreter": sys.version,
    }
    data = json.loads(job.read_text())
    edges = data["edges"]
    text = data["case"]["text"]
    if (
        edges[0] != 0
        or edges[-1] != len(text)
        or any(a >= b for a, b in itertools.pairwise(edges))
    ):
        raise ValueError("invalid proposed partition")
    log = job.with_suffix(".proof")
    rows = {}
    with log.open("a+b") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        f.seek(0)
        header = f.readline()
        if not header:
            f.write((json.dumps(fingerprint) + "\n").encode())
            f.flush()
        elif json.loads(header) != fingerprint:
            raise ValueError("reference changed")
        while True:
            at = f.tell()
            line = f.readline()
            if not line:
                break
            if not line.endswith(b"\n"):
                job.with_suffix(f".tail-{time.time_ns()}").write_bytes(line)
                f.truncate(at)
                break
            row = json.loads(line)
            i = row["index"]
            if i in rows:
                raise ValueError("duplicate piece")
            rows[i] = row
        if not args.metrics:
            pending = [i for i in range(len(edges) - 1) if i not in rows]
            if pending:
                os.nice(10)
                with mp.get_context("fork").Pool(args.workers) as pool:
                    for row in pool.imap_unordered(matches, pending):
                        rows[row["index"]] = row
                        f.write((json.dumps(row) + "\n").encode())
                        f.flush()
                        if len(rows) % 10 == 0:
                            os.fsync(f.fileno())
                            print(
                                int(time.time()),
                                len(rows),
                                len(edges) - 1,
                                round(sum(r["seconds"] for r in rows.values()), 2),
                                flush=True,
                            )
                os.fsync(f.fileno())
    clean = restore(rows)
    if args.also_direct and clean != rule.sub("", text):
        raise ValueError("direct mismatch")
    if args.metrics:
        evaluate(clean, data["case"], args.metrics)
    else:
        print(
            "verified",
            len(rows),
            "intervals",
            sum(len(r["spans"]) for r in rows.values()),
            "matches",
            flush=True,
        )


if __name__ == "__main__":
    main()
