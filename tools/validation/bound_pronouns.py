"""Reproduce the bound-pronoun case in NILC-Metrix #110 without changing #17.

The optional panel recount consumes only local traces. No text or document
identifier goes into the report. The one-token adjustment is diagnostic.
"""

import argparse
import json
import os
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from boundaries import sha
from porttinari import read_trace
from pronouns import BOUND, oblique, pronoun, ratio, resources

COLUMN = "oblique_pronouns_ratio"
SENTENCES = (
    "Ana considera-a boa.",
    "Ela deixou-lhes ontem um bilhete.",
    "Ela considera-a capaz.",
    "A menina canta.",
    "Ana viu-o.",
)
EXPECTED = (1.0, 0.5, 0.5, 0.0, 1.0)


def examples(exe, models):
    examples_by_profile = {}
    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder)
        src = base / "in.parquet"
        ids = list(map(str, range(len(SENTENCES))))
        pq.write_table(pa.table({"document_id": ids, "text": SENTENCES}), src)
        for profile in ("core", "full"):
            out = base / f"{profile}.parquet"
            trace = out.with_suffix(".trace")
            with trace.open("x") as stream:
                subprocess.run(
                    [
                        exe,
                        "extract",
                        "--profile",
                        profile,
                        "--models",
                        models,
                        "--threads",
                        "1",
                        "--input",
                        src,
                        "--output",
                        out,
                    ],
                    env=dict(os.environ, NILC_TRACE="1"),
                    stderr=stream,
                    stdout=subprocess.DEVNULL,
                    check=True,
                )
            batch = pq.read_table(out, columns=["document_id", COLUMN])
            if batch.column(0).to_pylist() != ids:
                raise ValueError("input order")
            rows = []
            for doc, actual, expected in zip(
                read_trace(trace), batch.column(1).to_pylist(), EXPECTED, strict=True
            ):
                rows.append(
                    {"tag": doc[0][1][1], "actual": actual, "expected": expected}
                )
            examples_by_profile[profile] = rows
    if examples_by_profile["core"] != examples_by_profile["full"]:
        raise ValueError("profile drift")
    return examples_by_profile


def panel(root, models):
    """Identify overlaps of pronoun tags and hyphenated DELAF candidates."""
    analysis = root / "analysis"
    receipt = json.loads((analysis / "language/receipt.json").read_text())
    if sha(models / "delaf.tsv") != receipt["lexicons"]["approved"]["delaf.tsv"]:
        raise ValueError("wrong lexicon")
    verbs = resources(models)[0]
    totals = Counter()
    tags = Counter()
    for name in ("main-standard", "main-large", "main-extreme"):
        trace = analysis / "counters" / f"{name}.trace"
        scores = root / "results" / f"{name}-B-core.parquet"
        if (
            sha(trace) != receipt[name]["trace"]
            or sha(scores) != receipt[name]["candidate"]
        ):
            raise ValueError("changed trace or scores")
        values = pq.read_table(scores, columns=[COLUMN]).column(0).to_pylist()
        for doc, value in zip(read_trace(trace), values, strict=True):
            num, den = oblique(doc, verbs, "reference")
            p, q = sum(num.values()), sum(den.values())
            if round(ratio(p, q), 5) != value:
                raise ValueError("baseline mismatch")
            totals["documents"] += 1
            eligible = 0
            for j, sentence in enumerate(doc):
                for i, (word, tag) in enumerate(sentence):
                    if "-" not in word:
                        continue
                    verb, _, suffix = word.lower().rpartition("-")
                    if suffix not in BOUND or not verb or verb not in verbs:
                        continue
                    totals["verbal_candidates"] += 1
                    if pronoun(tag):
                        if den[j, i] != 1 or num[j, i] != 0:
                            raise ValueError(
                                "token is not a denominator-only candidate"
                            )
                        eligible += 1
                        tags[tag] += 1
            if eligible:
                totals["exposed_documents"] += 1
                totals["affected_ratios"] += int(
                    round(ratio(p + eligible, q), 5) != value
                )
    if totals["documents"] != 1200:
        raise ValueError("incomplete panel")
    return {"counts": dict(totals), "tags": dict(tags)}


def external(folder, models):
    """Count surface candidates in the nine panels, without scoring unaligned tokens."""
    manifest = json.loads((folder / "seal.json").read_text())["files"]
    trace = folder / "panel.trace"
    src = folder / "panel.parquet"
    for f in (trace, src):
        if sha(f) != manifest[f.name]:
            raise ValueError("external panel changed")
    verbs = resources(models)[0]
    tags = Counter()
    total = 0
    candidates = 0
    for doc in read_trace(trace):
        total += 1
        for sentence in doc:
            for word, tag in sentence:
                verb, _, suffix = word.lower().rpartition("-")
                if verb and suffix in BOUND and verb in verbs:
                    candidates += 1
                    if pronoun(tag):
                        tags[tag] += 1
    if total != pq.ParquetFile(src).metadata.num_rows:
        raise ValueError("incomplete trace")
    return {"rows": total, "verbal_candidates": candidates, "tags": dict(tags)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("models", type=Path)
    parser.add_argument("--panel", type=Path, help="private campaign directory")
    parser.add_argument(
        "--ud-panel", type=Path, help="output directory of oblique_bounds.py"
    )
    parser.add_argument(
        "--require-recognition",
        action="store_true",
        help="fail on the outstanding linguistic counterexample",
    )
    args = parser.parse_args()
    outputs = examples(args.exe.resolve(), args.models)
    result = {"examples": outputs}
    if args.panel:
        result["panel"] = panel(args.panel, args.models)
    if args.ud_panel:
        result["external"] = external(args.ud_panel, args.models)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.require_recognition and any(
        r["actual"] != r["expected"] for r in outputs["core"]
    ):
        raise SystemExit("at least one manually expected ratio differs")


if __name__ == "__main__":
    main()
