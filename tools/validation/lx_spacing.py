"""Compare the shared tokenizer and the six LX columns on format characters.

Use only synthetic examples and direct calls to the frozen reference.
A complete analysis failure in the reference is kept distinct from a score.
"""

import argparse
import hashlib
import json
import subprocess
from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from collect import command, model_hashes
from panel import LX, inventory, published, require, sha, syntax
from reference import events
from run_python import verify
from spacing_cases import METRICS, cases, reference

EXTRA = ("\u180e", "\u200b", "\u2060")
FIELDS = [*METRICS, *sorted(LX)]


def inputs():
    selected = {
        key: raw for key, raw in cases().items() if any(c in raw for c in EXTRA)
    }
    require(len(selected) == 30, "unexpected controls")
    for c in EXTRA:
        for i, s in enumerate(
            (
                f"Casa {c} escola.",
                f"{c}Casa{c} escola{c}.",
                f"Casa{c}({c}escola{c}).",
                f"Casa{c}a/b{c}escola.",
                c,
                f"Casa.\n{c}\nA escola.",
            ),
            10,
        ):
            selected[f"{ord(c):x}-{i}"] = s
    selected["mixed"] = "Casa\u180e\u200b\u2060escola."
    selected["untouched"] = "Casa\u200c\u200d\u00adescola."
    return selected


def oracle(a):
    p = a.output
    docs = inputs()
    log = p / "reference.log"
    record = p / "reference.json"
    payload = json.dumps(docs, sort_keys=True).encode()
    proof = {
        "identity": verify(a.reference),
        "input": hashlib.sha256(payload).hexdigest(),
        "metrics": FIELDS,
    }
    if not record.exists():
        p.mkdir(exist_ok=False, parents=True)
        data, identity = reference(a.reference, a.network, docs, log, FIELDS, a.memory)
        require(identity == proof["identity"], "reference changed")
        with record.open("x") as f:
            json.dump({**proof, "output": sha(log)}, f, indent=2)
    require(json.loads(record.read_text()) == {**proof, "output": sha(log)}, "receipt")
    data = events(log, set(FIELDS), set(docs))
    require(
        list(data) == list(docs)
        and all(r["done"] and r["values"].keys() == set(FIELDS) for r in data.values()),
        "incomplete panel",
    )
    return docs, data, proof


def compare(a):
    docs, data, proof = oracle(a)
    print(len(docs), "reference inputs")
    if not a.native:
        return
    exe, models, out = a.native
    out.mkdir(exist_ok=False)
    src, dst = out / "cases.parquet", out / "results.parquet"
    pq.write_table(
        pa.table({"document_id": list(docs), "text": list(docs.values())}), src
    )
    binary = sha(exe)
    require(model_hashes(models) == inventory("B"), "incorrect models")
    with (out / "run.log").open("xb") as log:
        subprocess.run(
            command(exe, models, src, dst, "full", True), check=True, stderr=log
        )
    require(
        sha(exe) == binary and model_hashes(models) == inventory("B"), "build changed"
    )
    rows = pq.read_table(dst).to_pylist()
    failures = syntax(rows, out / "run.log")
    require(
        all(flags == dict.fromkeys(LX, "lx_incomplete") for flags in failures.values()),
        "unexpected syntax diagnostics",
    )
    metrics = {}
    by_input = {}
    for key, row in zip(docs, rows, strict=True):
        require(key == row["document_id"], "input order")
        missing = {k for k, v in data[key]["values"].items() if not published(v)}
        require(missing in (set(), LX), "partial reference error")
        diff = []
        for k in FIELDS:
            counts = metrics.setdefault(k, Counter())
            val = data[key]["values"][k]
            if k in missing:
                require(val == "RuntimeError", "unexpected exception")
                field = "both_failed" if row[k] is None else "only_reference_failed"
            elif row[k] is None:
                field = "only_cpp_failed"
            else:
                field = "equal" if row[k] == val else "different"
            counts[field] += 1
            if field not in ("equal", "both_failed"):
                diff.append(k)
        if diff:
            by_input[key] = diff
    result = {
        **proof,
        "binary": binary,
        "results": metrics,
        "disagreements": by_input,
        "incomplete": sorted(failures),
    }
    with (out / "summary.json").open("x") as f:
        json.dump(result, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    print(
        len(by_input), "differing inputs", sum(map(len, by_input.values())), "positions"
    )
    require(not by_input, "different published results")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("reference", type=Path)
    cli.add_argument("network")
    cli.add_argument("output", type=Path)
    cli.add_argument("--memory", default="970m")
    cli.add_argument(
        "--native", nargs=3, type=Path, metavar=("EXE", "MODELS", "OUTPUT")
    )
    compare(cli.parse_args())
