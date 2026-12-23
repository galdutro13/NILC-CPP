"""Select a costly Text regex case and propose independent work boundaries.

These offsets are scheduling hints only. The pinned Python expression must
subsequently establish every match, over the complete unchanged input.
"""

import argparse
import json
import re
from bisect import bisect_left
from collections import defaultdict

import numpy as np
import pyarrow.compute as pc
import pyarrow.parquet as pq
from trial import D, Q, digest


def proposed(text):
    first = defaultdict(list)
    extra = defaultdict(list)
    for m in re.finditer("</", text):
        a = m.start()
        b = text.find(">", a + 2)
        if b < 0:
            break
        first[text[a + 2 : b + 1]].append(a)
        c = text.find(">", b + 1)
        if c >= 0:
            extra[text[a + 2 : c + 1]].append(a)
    starter = re.compile(r"(?s)\[...\]|\(\)|•|<")
    i = 0
    while (m := starter.search(text, i)) is not None:
        a = m.start()
        i = m.end()
        if text[a] == "<":
            b = text.find(">", a + 1)
            if b < 0:
                continue
            i = b + 1
            key = text[a + 1 : i]
            p = first.get(key, ())
            slot = bisect_left(p, i)
            if slot < len(p):
                best = len(key)
                i = p[slot] + 2 + best
                c = text.find(">", b + 1)
                if c >= 0:
                    key = text[a + 1 : c + 1]
                    p = extra.get(key, ())
                    for j in p[bisect_left(p, c + 1) :]:
                        n = c - a
                        while n <= j - a - 1 and n <= len(text) - j - 2:
                            if n > best and text[a + n] == ">":
                                best = n
                                i = j + 2 + n
                            if (
                                a + n + 1 >= j
                                or j + 2 + n >= len(text)
                                or text[a + n + 1] != text[j + 2 + n]
                            ):
                                break
                            n += 1
        yield a, i


def candidate(text, width):
    hits = list(proposed(text))
    # Estimate the amount of suffix searching if every candidate '>'
    # fails the backreference. A scheduling proxy, not elapsed time.
    end = len(text)
    trials = work = 0
    for a, b in reversed(hits):
        if text[a] == "<":
            for point in re.finditer(">", text[a:end]):
                trials += len(text) - a - point.start()
            work += trials
            end = a
    edges = (
        [0] + [b for _, b in hits[width - 1 :: width] if b < len(text)] + [len(text)]
    )
    return work, edges


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("fold")
    parser.add_argument("label")
    parser.add_argument("--width", type=int, default=6)
    parser.add_argument("--max-work", type=int)
    parser.add_argument("--rank", type=int, default=0)
    args = parser.parse_args()
    if (
        not all(re.fullmatch(r"[a-zA-Z0-9_-]+", k) for k in (args.fold, args.label))
        or args.width <= 0
    ):
        raise ValueError("invalid label or partition size")
    source = D / "data" / (args.fold + ".parquet")
    t = pq.read_table(source, columns=["document_id", "text"], use_threads=False)
    scores = pc.binary_length(t[1]).to_numpy().astype(np.int64)
    for symbol in "<>":
        scores *= pc.count_substring(t[1], pattern=symbol).to_numpy()
    if args.max_work:
        scores[scores > args.max_work] = 0
    choices = []
    for k in np.argsort(-scores)[:32]:
        if scores[k]:
            weight, cuts = candidate(t[1][int(k)].as_py(), args.width)
            choices.append((weight, int(k), cuts))
    value, j, edges = sorted(choices, reverse=True)[args.rank]
    target = D / "data" / (args.label + ".parquet")
    dest = Q / "state" / (args.label + ".partition")
    if target.exists() or dest.exists():
        raise FileExistsError(args.label)
    case = t.slice(j, 1)
    obj = {
        "fold": args.fold,
        "source": digest(source),
        "edges": edges,
        "case": case.to_pylist()[0],
    }
    dest.write_text(json.dumps(obj, ensure_ascii=False))
    pq.write_table(case, target)
    print(
        args.label,
        len(edges) - 1,
        "intervals",
        len(obj["case"]["text"]),
        "characters",
        value,
        "proxy",
    )


if __name__ == "__main__":
    main()
