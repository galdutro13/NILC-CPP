"""Contrast the two native versions against R on synthetic separator cases."""

import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from collect import command, model_hashes
from panel import inventory, published, require, sha
from reference import events
from run_python import IMAGE, ORACLE, verify
from spacing import WATCH

METRICS = ["words", "sentences", "punctuation_ratio", "punctuation_diversity"]


def cases():
    docs = {
        f"{ord(c):x}-{i}": text
        for c in sorted(WATCH)
        for i, text in enumerate(
            (
                f"Casa{c}-escola.",
                f"Casa-{c}escola.",
                f"Casa{c}-{c}-{c}escola.",
                f"Casa{c}-escola{c}casa.",
                f"Casa{c}escola.",
                f"Saí de casa.{c}Cheguei à escola.",
                f"Casa!{c}Escola?",
                f"De casa.{c}até a escola.",
                f"Saí de casa.{c}{c}Cheguei à escola.",
                f"Dois casos{c}100,00.",
            )
        )
    }
    for c in "0٠۰०０":
        docs[f"{ord(c):x}-d"] = f"Valor {c}1.000,2{c}."
    require(len(docs) == 365, "unexpected character set")
    return docs


def reference(repo, network, docs, log, metrics=METRICS, memory="600m"):
    proof = verify(repo)
    params = [
        "docker",
        "run",
        "--rm",
        "--platform",
        "linux/amd64",
        "--network",
        network,
        "--memory",
        memory,
        "--memory-swap",
        memory,
        "-i",
        "-e",
        "NILC_REFERENCE_EAGER=0",
        "-e",
        "OPENBLAS_NUM_THREADS=1",
        "-e",
        "OMP_NUM_THREADS=1",
        "-e",
        "PYTHONHASHSEED=42",
        "-e",
        "PYTHONPATH=/opt/text_metrics",
        "-e",
        "PYTHONDONTWRITEBYTECODE=1",
        "-e",
        "PYTHONWARNINGS=ignore",
        "-v",
        f"{repo.resolve()}/text_metrics:/opt/text_metrics/text_metrics:ro",
        "-v",
        f"{ORACLE}:/audit.py:ro",
        "--entrypoint",
        "python3",
        IMAGE,
        "/audit.py",
        ",".join(metrics),
    ]
    payload = "".join(json.dumps([k, v]) + "\n" for k, v in docs.items())
    with log.open("xb") as out:
        subprocess.run(params, input=payload.encode(), stdout=out, check=True)
    values = events(log, set(metrics), set(docs))
    require(verify(repo) == proof and list(values) == list(docs), "wrong reference run")
    require(
        all(
            r["done"]
            and set(r["values"]) == set(metrics)
            and all(published(r["values"][k]) for k in METRICS)
            for r in values.values()
        ),
        "missing result",
    )
    return values, proof


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("reference", "old", "old_models", "current", "models", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("network")
    a = p.parse_args()
    a.output.mkdir(mode=0o700)
    docs = cases()
    source = a.output / "cases.parquet"
    pq.write_table(
        pa.table({"document_id": list(docs), "text": list(docs.values())}), source
    )
    content = sha(source)
    expected, proof = reference(a.reference, a.network, docs, a.output / "R.log")
    result = {
        "reference": proof,
        "documents": len(docs),
        "columns": METRICS,
        "input": content,
    }
    for side, exe, models in (("A", a.old, a.old_models), ("B", a.current, a.models)):
        dst = a.output / f"{side}.parquet"
        binary = sha(exe)
        require(model_hashes(models) == inventory(side), "model package")
        subprocess.run(command(exe, models, source, dst, "core", True), check=True)
        require(
            sha(exe) == binary
            and sha(source) == content
            and model_hashes(models) == inventory(side),
            "changed inputs",
        )
        rows = pq.read_table(dst, columns=["document_id", *METRICS]).to_pylist()
        at = {}
        counts = Counter()
        for uid, row in zip(docs, rows, strict=True):
            require(row["document_id"] == uid, "order")
            for name in METRICS:
                x, y = expected[uid]["values"][name], row[name]
                if x != y:
                    at.setdefault(uid, {})[name] = [x, y]
                    counts[name] += 1
        result[side] = {"binary": binary, "counts": counts, "cases": at}
        print(side, len(at), counts)
    with (a.output / "contrast.json").open("x") as f:
        json.dump(result, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


if __name__ == "__main__":
    main()
