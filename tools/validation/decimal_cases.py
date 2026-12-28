"""Compare the rounded values and scalar types on synthetic Portuguese texts.

Run "reference" in NILC-Metrix, then "check REF CLI MODELS" on the host.
The JSON document also contains the exact binary64 inputs to rounding.
"""

import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

COLUMNS = {
    "sentences",
    "words",
    "personal_pronouns",
    "ttr",
    "punctuation_diversity",
    "adverbs_diversity_ratio",
    "noun_diversity",
}
COLUMNS.update(
    family + "_" + suffix
    for family in [
        "sentence_length",
        "pronouns",
        "verbs",
        "adverbs",
        "adjectives",
        "nouns",
        "content_word",
    ]
    for suffix in ["min", "max", "standard_deviation"]
)
CASES = {
    "pron1": "Eu " + "casa " * 319 + ".",
    "pron3": "Eu tu ele " + "casa " * 317 + ".",
    "verb": "Comprei " + "casa " * 319 + ".",
    "adv": "Ontem " + "casa " * 319 + ".",
    "noun": "casa " + "de " * 319 + ".",
    "adjective": "bela " + "casa " * 319 + ".",
    "three": "de " * 317 + "casa " * 3 + ".",
    "oldmin": "Eu " + "casa " * 319 + ". Ele chegou.",
    "control64": "Eu " + "casa " * 63 + ".",
    "control63": "Eu " + "casa " * 62 + ".",
    "control65": "Eu " + "casa " * 64 + ".",
    "standev": "Eu " + "casa " * 159 + ". " + "casa " * 160 + ".",
    "five": "Ele viu ontem uma casa bonita " + "de " * 314 + ".",
    "content": "casa " * 3 + "de " * 317 + ".",
}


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
    if len(selected) != len(COLUMNS) or {m.column_name for m in selected} != COLUMNS:
        raise ValueError("unexpected reference schema")
    outputs = {}
    for uid, value in CASES.items():
        rp._unpinned_cache.clear()
        t = tm.Text(value)
        outputs[uid] = {}
        for metric in selected:
            v = metric.value_for_text(t)
            outputs[uid][metric.column_name] = [
                type(v).__name__,
                float(v).hex(),
                float(Category._result_value(v)),
            ]
    print(
        json.dumps({"texts": CASES, "values": outputs}, sort_keys=True, allow_nan=False)
    )


def check(ref, cli, models):
    import pyarrow as pa
    import pyarrow.parquet as pq
    from collect import command
    from panel import require

    data = json.loads(ref.read_text())
    values = data["values"]
    require(data["texts"] == CASES and values.keys() == CASES.keys(), "different texts")
    for row in values.values():
        require(row.keys() == COLUMNS, "different metrics")
    for uid, col, val, expected in [
        ("pron1", "pronouns_min", 1 / 320, 0.00313),
        ("content", "content_word_max", 3 / 320, 0.00937),
        ("standev", "pronouns_standard_deviation", 1 / 320, 0.00312),
        ("control64", "pronouns_max", 1 / 64, 0.01562),
    ]:
        kind = "float64" if col.endswith("_standard_deviation") else "float"
        require(values[uid][col] == [kind, val.hex(), expected], "changed boundary")
    with TemporaryDirectory() as folder:
        src = Path(folder) / "texts.parquet"
        dst = Path(folder) / "core.parquet"
        pq.write_table(
            pa.table({"document_id": list(CASES), "text": list(CASES.values())}), src
        )
        subprocess.run(
            command(cli, models, src, dst, "core", True),
            check=True,
            stdout=subprocess.PIPE,
        )
        rows = pq.read_table(dst).to_pylist()
    require([r["document_id"] for r in rows] == list(CASES), "wrong order")
    different = []
    for row in rows:
        uid = row["document_id"]
        for col, (kind, raw, y) in values[uid].items():
            if row[col] != y:
                different.append([uid, col, kind, raw, row[col], y])
    print(
        json.dumps(
            {"compared": len(rows) * len(COLUMNS), "differences": different},
            allow_nan=False,
        )
    )
    if different:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="cmd")
    modes.add_parser("reference")
    native = modes.add_parser("check")
    for name in ("ref", "cli", "models"):
        native.add_argument(name, type=Path)
    opts = parser.parse_args()
    if opts.cmd == "reference":
        reference()
    elif opts.cmd == "check":
        check(opts.ref, opts.cli, opts.models)
    else:
        parser.error("choose reference or check")
