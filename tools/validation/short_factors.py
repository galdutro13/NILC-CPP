"""Check the three paired fixes in both orders on the shortest Carolina band."""

import argparse
import hashlib
import json
import os
import re
from collections import Counter
from itertools import product
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from boundaries import cleanup, recount
from collect import model_hashes
from language import proportions
from lx_census import save
from panel import CORE, MORPH, REV, inventory, require, sha
from perf.signature import Outputs, parquet
from porttinari import read_trace
from short_stages import SEQUENCE
from short_stages import verify as verify_series
from short_texts import (
    EXPECTED,
    FINAL,
    chunks,
    evaluate,
    profiles,
    published_report,
    verified,
)
from snapshots import COMBINED, ISOLATE
from trajectory import PUNCT


def binaries(a):
    result = {}
    for label, override in ISOLATE.items():
        receipt = json.loads((a.bin / (label + ".json")).read_text())
        digest = sha(a.bin / label)
        require(
            receipt
            == {
                "source": {"rev": REV["A"], "override": override, "combined": COMBINED},
                "artifacts": {label: digest},
            },
            "wrong isolated build",
        )
        result[label] = digest
    return result


def inputs(a, check):
    original = json.loads(a.report.read_text())
    published_report(original)
    require(sha(a.short / "inputs.json") == original["inputs"], "different inputs")
    prepared = verified(a.short, a.frame)
    digests = binaries(a)
    final = original["binaries"][FINAL]

    def resources():
        require(
            model_hashes(a.old) == inventory("A")
            and model_hashes(a.new) == inventory("B")
            and sha(a.final) == final
            and binaries(a) == digests,
            "changed model or executable",
        )

    resources()
    for band, src, ids in prepared:
        if band:
            continue
        dest = a.out / src.stem
        if not check:
            dest.mkdir(mode=0o700, parents=True, exist_ok=True)
        records = []
        isolates = []
        for label, digest in digests.items():
            out, sig = evaluate(
                src,
                ids,
                dest,
                label,
                a.bin / label,
                "core",
                a.old,
                digest,
                check,
                snapshot=(label, inventory("A")),
            )
            isolates.append(out)
            records.append(sig)
        result, sig = evaluate(
            src,
            ids,
            dest,
            "tags",
            a.final,
            "core",
            a.new,
            final,
            check,
            threads=1,
            batch_size=256,
            snapshot=(FINAL, inventory("B")),
            trace=True,
        )
        records.append(sig)
        require(result.names == sorted(CORE), "profile")
        yield src, ids, records, isolates, result, dest / "tags-core.log"
    resources()


N = 145690
PAIRS = {"25+26": set(CORE), "27+28": PUNCT, "5+6": MORPH}
# Values for no change, first fix only, second fix only, both fixes.
EDGES = ((0, 1), (1, 3), (0, 2), (2, 3), (0, 3))
FLAGS = ("first", "second_after_first", "second", "first_after_second", "joint")


def exposure(before, left, right, after, totals):
    values = (before, left, right, after)
    codes = np.zeros(before.values.shape, np.uint8)
    for j, (i, k) in enumerate(EDGES):
        codes |= values[i].delta(values[k]).astype(np.uint8) << j
    update(totals["documents"], np.bitwise_or.reduce(codes, axis=1))
    for name, row in zip(before.names, codes.T, strict=True):
        if row.any():
            update(totals["columns"].setdefault(name, Counter()), row)


def update(counter, values):
    counter.update(
        {str(i): int(n) for i, n in enumerate(np.bincount(values)) if i and n}
    )


def counts(dist):
    return [
        sum(n for mask, n in dist.items() if int(mask) & (1 << j))
        for j in range(len(EDGES))
    ]


def recorded(folder, tag, ids):
    entry = folder / f"{tag}-core.json"
    receipt = json.loads(entry.read_text())
    source = entry.with_suffix(".parquet")
    require(sha(source) == receipt["output"], "historical file changed")
    return parquet(source, "core", ids)


def verify_sources(a, series):
    # Compare the hashes of the receipts in their original order. All scores
    # used below are checked separately against these same receipts.
    short = json.loads(a.report.read_text())
    original = hashlib.sha256()
    historical = hashlib.sha256()
    for k, n in enumerate(EXPECTED):
        for _, _, src in chunks(a.short, k, n):
            for side in ("A", "B"):
                for profile in profiles(k):
                    entry = a.short / src.stem / f"{side}-{profile}.json"
                    original.update(bytes.fromhex(sha(entry)))
            if k == 0:
                for label in SEQUENCE:
                    entry = a.historical / src.stem / (label + "-core.json")
                    historical.update(bytes.fromhex(sha(entry)))
    require(
        original.hexdigest() == short["receipts"]
        and historical.hexdigest() == series["receipts"],
        "different historical receipts",
    )


def variants(src, ids, log, repls):
    punct = ["digit0_dash0", "digit1_dash0", "digit0_dash1", "digit1_dash1"]
    morph = ["old", "divisor", "eligibility", "current"]
    specifications = [(punct, sorted(PUNCT)), (morph, sorted(MORPH))]
    results = [
        [
            Outputs(
                ids,
                cols,
                np.empty((len(ids), len(cols))),
                np.zeros((len(ids), len(cols)), bool),
            )
            for _ in names
        ]
        for names, cols in specifications
    ]
    texts = pq.read_table(src, columns=["text"])["text"].to_pylist()
    for j, (_, body, doc) in enumerate(zip(ids, texts, read_trace(log), strict=True)):
        text = cleanup(body)
        for old, new in repls:
            text = text.replace(old, new)
        markings = recount(re.sub(r"\n{2,}", "\n", text), sum(map(len, doc)))
        sentences = proportions(doc)
        for (names, cols), data, arrays in zip(
            specifications, [markings, sentences], results, strict=True
        ):
            for key, result in zip(names, arrays, strict=True):
                row = [data[key][col] for col in cols]
                result.values[j] = row
                result.missing[j] = [v is None for v in row]
    return results


def check_recount(ref, expected, label):
    mismatch = ref.subset(expected.names).delta(expected)
    if mismatch.any():
        differences = {
            k: int(v) for k, v in zip(expected.names, mismatch.sum(0), strict=True) if v
        }
        raise ValueError(f"different {label} recount: {differences}")


def analyze(a):
    series = json.loads(a.series.read_text())
    verify_series(series, a.report)
    verify_sources(a, series)
    aggregate = {k: {"documents": Counter(), "columns": {}} for k in PAIRS}
    receipts = hashlib.sha256()
    replacements = json.loads((a.new / "config.json").read_text())["repls"]
    n = 0
    for src, ids, records, isolates, tags, log in inputs(a, True):
        for d in records:
            receipts.update(bytes.fromhex(d))
        before = recorded(a.short / src.stem, "A", ids)
        final = recorded(a.short / src.stem, "B", ids)
        require(not final.delta(tags).any(), "trace changed score")
        folder = a.historical / src.stem
        joined = recorded(folder, "25+26", ids)
        exposure(before, *isolates, joined, aggregate["25+26"])
        punct, morph = variants(src, ids, log, replacements)
        for group, values, old, new in [
            ("27+28", punct, joined, recorded(folder, "27+28", ids)),
            ("5+6", morph, recorded(folder, "4", ids), recorded(folder, "5+6", ids)),
        ]:
            check_recount(old, values[0], group + " before")
            check_recount(new, values[-1], group + " after")
            exposure(*values, aggregate[group])
        n += len(ids)
        print("verified", n, flush=True)
    require(n == N, "sample size")
    verify_sources(a, series)
    result = {
        "n": n,
        "series": sha(a.series),
        "flags": list(FLAGS),
        "receipts": receipts.hexdigest(),
        "isolates": binaries(a),
        "pairs": aggregate,
    }
    published(result, a.series, a.report)
    save(a.summary, result)


def published(data, path, report):
    series = json.loads(path.read_text())
    verify_series(series, report)
    require(
        data["series"] == sha(path)
        and data["n"] == N
        and data["flags"] == list(FLAGS)
        and set(data["pairs"]) == set(PAIRS)
        and set(data["isolates"]) == set(ISOLATE),
        "wrong coverage",
    )
    require(
        all(
            len(k) == 64 and len(bytes.fromhex(k)) == 32
            for k in [data["receipts"], *data["isolates"].values()]
        ),
        "digest",
    )
    possible = {
        sum(1 << j for j, (s, t) in enumerate(EDGES) if values[s] != values[t])
        for values in product(range(4), repeat=4)
    } - {0}
    for group, metrics in PAIRS.items():
        ref = series["steps"][group]
        x = data["pairs"][group]
        docs = x["documents"]
        cols = x["columns"]
        require(set(cols) <= metrics, "unexpected column")
        for row in [docs, *cols.values()]:
            require(
                all(
                    str(int(m)) == m and int(m) in possible and type(v) is int and v > 0
                    for m, v in row.items()
                )
                and sum(row.values()) <= N,
                "invalid multiplicities",
            )
        totals = counts(docs)
        margin = {col: counts(dist) for col, dist in cols.items()}
        require(
            totals[-1] == ref["affected"]
            and {m: c[-1] for m, c in margin.items() if c[-1]} == ref["changes"],
            "changed joint effect",
        )
        events = []
        for j, n in enumerate(totals):
            c = [r[j] for r in margin.values()]
            require(max(c, default=0) <= n <= sum(c), "wrong document count")
            events.append(sum(c))
        print(group, "docs", totals, "events", events)


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    for action in ("run", "check"):
        parser = sub.add_parser(action)
        for key in ("short", "frame", "old", "new", "final", "bin", "out", "report"):
            parser.add_argument(key, type=Path)
        if action == "check":
            for key in ("historical", "series", "summary"):
                parser.add_argument(key, type=Path)
    public = sub.add_parser("published")
    for key in ("report", "series", "summary"):
        public.add_argument(key, type=Path)
    a = p.parse_args()
    if a.action == "run":
        total = sum(len(ids) for _, ids, *_ in inputs(a, False))
        require(total == 145690, "coverage")
        print("verified", total)
    elif a.action == "check":
        analyze(a)
    else:
        published(json.loads(a.summary.read_text()), a.series, a.report)


if __name__ == "__main__":
    main()
