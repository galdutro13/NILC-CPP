"""Reproduce the lexical midpoint experiment with real scores (#7).

"cases" uses decimal arithmetic to find pairs without examining either
engine's outputs. Feed it to "reference" in the unmodified Python image.
Run "check" on its JSONL result with each native revision.
"""

import argparse
import json
import subprocess
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

FIELDS = ("concretude", "imageabilidade", "familiaridade", "idade_aquisicao")
COLUMNS = {
    key + "_" + stat
    for key in FIELDS
    for stat in ("mean", "std", "1_25_ratio", "25_4_ratio", "4_55_ratio", "55_7_ratio")
}


def cases(models):
    import numpy as np

    # For two observations, the population mean and SD are (x+y)/2 and
    # |x-y|/2. An exact decimal tie requires an odd multiple of 10^-5
    # before division by two. Index previous items by that residue.
    unit = Decimal("0.00001")
    period = 2 * unit
    groups = defaultdict(list)
    for line in (models / "psy.tsv").read_text().splitlines():
        word, *values = line.split("\t")
        if not word.isalpha():
            continue
        if len(values) != len(FIELDS):
            raise ValueError("invalid lexicon")
        for label, value in zip(FIELDS, values):
            x = min(Decimal(7), max(Decimal(1), Decimal(value)))
            r = x % period
            for kind, target in [("mean", unit - r), ("std", r + unit)]:
                for prev, y in groups.get((label, (target + period) % period), ()):
                    nums = [float(y), float(x)]
                    raw = float(np.mean(nums) if kind == "mean" else np.std(nums))
                    if round(raw, 5) != np.round(raw, 5):
                        yield [prev, word, label + "_" + kind, raw.hex()]
            groups[label, r].append((word, x))


def text(record):
    return record[0] + " e " + record[1] + "."


def reference():
    import text_metrics as tm
    from text_metrics.base import Category
    from text_metrics.resource_pool import rp

    selected = [
        m
        for c in tm.no_palavras_metrics.categories
        for m in c.metrics
        if m.column_name in COLUMNS
    ]
    if len(selected) != 24 or {m.column_name for m in selected} != COLUMNS:
        raise ValueError("reference schema")
    for line in sys.stdin:
        record = json.loads(line)
        rp._unpinned_cache.clear()
        doc = tm.Text(text(record))
        tagged = filter(rp.pos_tagger().tagset.is_content_word, rp.tagged_words(doc))
        lemmas = [rp.stemmer().get_lemma(w, pos) for w, pos in tagged]
        scores = {}
        for metric in selected:
            v = metric.value_for_text(doc)
            scores[metric.column_name] = [
                type(v).__name__,
                float(v).hex(),
                float(Category._result_value(v)),
            ]
        print(
            json.dumps([record, lemmas, scores], allow_nan=False, sort_keys=True),
            flush=True,
        )


def check(ref, cli, models):
    import pyarrow as pa
    import pyarrow.parquet as pq
    from collect import command
    from panel import require

    original = list(cases(models))
    rows = [json.loads(s) for s in ref.read_text().splitlines()]
    require(original and original == [r[0] for r in rows], "missing or changed pairs")
    names = [str(i) for i in range(len(rows))]
    with TemporaryDirectory() as tmp:
        a, b = (Path(tmp) / s for s in ("input.parquet", "result.parquet"))
        pq.write_table(
            pa.table({"document_id": names, "text": list(map(text, original))}), a
        )
        subprocess.run(
            command(cli, models, a, b, "core", True), stdout=subprocess.PIPE, check=True
        )
        native = pq.read_table(b).to_pylist()
    require([r["document_id"] for r in native] == names, "wrong order")
    exercised = Counter()
    different = []
    for (case, lemmas, fields), cpp in zip(rows, native, strict=True):
        require(set(fields) == COLUMNS, "different fields")
        if case[:2] == lemmas:
            key = case[2]
            require(fields[key][:2] == ["float64", case[3]], "unexpected scalar")
            exercised[key] += 1
        for k, (_, _, y) in fields.items():
            if cpp[k] != y:
                different.append([cpp["document_id"], k, cpp[k], y])
    print(
        json.dumps(
            {
                "texts": len(rows),
                "columns": len(COLUMNS),
                "matched_lemmas": exercised,
                "compared": len(rows) * len(COLUMNS),
                "differences": different,
            },
            allow_nan=False,
        )
    )
    if different:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="action")
    cmd.add_parser("cases").add_argument("models", type=Path)
    cmd.add_parser("reference")
    native = cmd.add_parser("check")
    for arg in ("ref", "cli", "models"):
        native.add_argument(arg, type=Path)
    args = parser.parse_args()
    if args.action == "cases":
        for row in cases(args.models):
            print(json.dumps(row, ensure_ascii=False))
    elif args.action == "reference":
        reference()
    elif args.action == "check":
        check(args.ref, args.cli, args.models)
    else:
        parser.error("choose an action")
