"""Compare nilc-text against the Parquet CLI, including the non-numeric states.

This separate test starts one engine per document. Run it after building the
optional nilc-text target. The normal CTest loop uses the in-process API tests.
"""

import argparse
import math
import os
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from portability import inputs

ALL = set(Path("tools/profile").read_text().strip().split(","))
LX = ALL - set(Path("tools/core").read_text().strip().split(",")) - {"dep_distance"}
MORPH = {
    f"{name}_{suffix}"
    for name in ("adjectives", "verbs", "adverbs", "nouns", "pronouns", "content_word")
    for suffix in ("min", "max", "standard_deviation")
}


def compare(k, text, expected, label, raw):
    if expected is None:
        if k in MORPH:
            kind = "missing"
        elif label == "lx-limit" and k in LX:
            kind = "syntax_error"
        elif k in {"sentence_length_min", "sentence_length_max"}:
            # The existing Parquet convention masks these arithmetic NaNs.
            if math.isnan(float(raw)):
                return "null_from_nan"
            raise AssertionError((label, k, raw))
        elif "\0" in text:
            kind = "query_error"
        else:
            raise AssertionError(("unexpected null", label, k, raw))
        if raw != kind:
            raise AssertionError((label, k, kind, raw))
        return kind
    observed = float(raw)
    if math.isnan(expected) and math.isnan(observed):
        return "nan"
    if (
        not re.fullmatch(r"-?[0-9]+[.][0-9]{5}", raw)
        or not math.isfinite(observed)
        or expected != observed
    ):
        raise AssertionError((label, k, expected, raw))
    return "number"


def run(args):
    root = Path(os.environ["D"])
    models = root / "models"
    env = {k: v for k, v in os.environ.items() if not k.startswith("NILC_")}
    env.update(
        OMP_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1", OPENBLAS_NUM_THREADS="1"
    )
    examples = [
        (group + "-" + row["document_id"], row["text"])
        for group, table in [
            ("official", pq.read_table(root / "data/official.parquet")),
            ("synthetic", inputs()),
        ]
        for row in table.to_pylist()
    ]
    examples.extend(
        [("punctuation", "..."), ("lx-limit", "O gato dorme.\n" + "casa " * 700 + ".")]
    )
    labels, documents = zip(*examples, strict=True)
    if len(set(labels)) != len(labels) or len(ALL) != 152:
        raise AssertionError("unexpected controls")
    with tempfile.TemporaryDirectory(dir=root / "state") as temp:
        src = Path(temp) / "in"
        dest = Path(temp) / "out"
        pq.write_table(pa.table({"document_id": labels, "text": documents}), src)
        subprocess.run(
            [
                os.environ["NILC_CLI"],
                "extract",
                "--models",
                models,
                "--input",
                src,
                "--output",
                dest,
                "--profile",
                "full",
                "--threads",
                "2",
                "--batch-size",
                "8",
            ],
            env=env,
            check=True,
        )
        table = pq.read_table(dest).to_pylist()
    totals = Counter()
    for i, ((label, text), row) in enumerate(zip(examples, table, strict=True), 1):
        if row.pop("document_id") != label or set(row) != ALL:
            raise AssertionError((i, "wrong order or columns"))
        result = subprocess.run(
            [args.exe, models],
            input=text.encode(),
            stdout=subprocess.PIPE,
            check=True,
            env=env,
        )
        lines = result.stdout.decode().splitlines()
        fields = dict(line.split("\t") for line in lines)
        if len(lines) != len(ALL) or set(fields) != ALL:
            raise AssertionError((i, "missing or repeated keys"))
        events = Counter(compare(k, text, x, label, fields[k]) for k, x in row.items())
        if label in ("punctuation", "synthetic-0") and events["missing"] != 18:
            raise AssertionError((label, "missing observations"))
        if label == "lx-limit" and (
            events["syntax_error"] != 6 or row["dep_distance"] is None
        ):
            raise AssertionError((label, "syntax failure"))
        totals.update(events)
        if i % 10 == 0:
            print("checked", i, flush=True)
    if not all(totals[k] for k in ("nan", "missing", "syntax_error", "query_error")):
        raise AssertionError("unexercised state")
    print(len(table), sum(totals.values()), dict(totals), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    run(parser.parse_args())
