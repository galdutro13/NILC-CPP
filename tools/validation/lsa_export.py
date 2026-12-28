"""Save the reference token-to-vector assignments for a sealed panel."""

import argparse
import hashlib
import json
import subprocess
import uuid
from pathlib import Path

import pyarrow.parquet as pq
from panel import require, sha
from run_python import IMAGE, verify

SOURCE = Path(__file__).resolve().with_name("lsa_inputs.py")


def key(uid):
    return hashlib.sha256(uid.encode()).hexdigest() + ".npz"


def export(reference, network, source, output, memory):
    cfg = {**verify(reference), "source": sha(source), "extractor": sha(SOURCE)}
    del cfg["oracle"]
    output.mkdir(mode=0o700, exist_ok=True)
    receipt = output / "inputs.json"
    records = pq.read_table(source, columns=["document_id", "text"]).to_pylist()
    names = {key(r["document_id"]) for r in records}
    require(len(names) == len(records) > 0, "missing or duplicate data")
    if receipt.exists():
        meta = json.loads(receipt.read_text())
        require(
            meta["inputs"] == cfg
            and meta["arrays"] == {k: sha(output / k) for k in names},
            "changed inputs",
        )
        return
    command = [
        "docker",
        "run",
        "--rm",
        "--name",
        "nilcfix-embeddings-" + uuid.uuid4().hex,
        "--platform",
        "linux/amd64",
        "--network",
        network,
        "-i",
        "--memory",
        memory,
        "--memory-swap",
        memory,
        "-e",
        "OPENBLAS_NUM_THREADS=1",
        "-e",
        "OMP_NUM_THREADS=1",
        "-e",
        "PYTHONHASHSEED=42",
        "-e",
        "PYTHONWARNINGS=ignore",
        "-e",
        "PYTHONDONTWRITEBYTECODE=1",
        "-e",
        "PYTHONPATH=/opt/text_metrics",
        "-v",
        f"{reference.resolve()}/text_metrics:/opt/text_metrics/text_metrics:ro",
        "-v",
        f"{SOURCE}:/inputs.py:ro",
        "-v",
        f"{output.resolve()}:/arrays",
        "--entrypoint",
        "python3",
        IMAGE,
        "/inputs.py",
        "/arrays",
    ]
    # One exchange per panel avoids repeatedly unpickling the same model.
    payload = "".join(
        json.dumps([r["document_id"], r["text"]], ensure_ascii=False) + "\n"
        for r in sorted(records, key=lambda r: len(r["text"]))
    )
    require(not any(output.iterdir()), "unfinished output, keep it and use a new path")
    subprocess.run(command, input=payload.encode(), check=True)
    require(
        sha(source) == cfg["source"] and sha(SOURCE) == cfg["extractor"],
        "source changed",
    )
    require(verify(reference)["ref"] == cfg["ref"], "reference changed")
    with receipt.open("x") as fp:
        json.dump(
            {"inputs": cfg, "arrays": {k: sha(output / k) for k in sorted(names)}},
            fp,
            indent=2,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("reference", type=Path)
    p.add_argument("network")
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--memory", default="1900m")
    a = p.parse_args()
    export(a.reference, a.network, a.source, a.output, a.memory)
