"""Run or check supplementary LSA evidence, separately from the reference ledger.

Use a private directory outside the reference run. Offsets select documents
sorted by the number of sentences, breaking ties by original row order.
"""

import argparse
import hashlib
import json
import subprocess
import uuid
from collections import Counter
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from lsa_export import IMAGE, SOURCE, key
from panel import LABELS, REV, inventory, require, sha
from run_python import verify


def read(path):
    return json.loads(path.read_text())


def inputs(a):
    src = a.root / "data" / (a.panel + ".parquet")
    output = a.root / "results" / f"{a.panel}-B-core.parquet"
    receipt = read(a.root / "state" / (output.name + ".json"))
    require(
        receipt["rev"] == REV["B"]
        and receipt["models"] == inventory("B")
        and receipt["profile"] == "core"
        and receipt["output"] == sha(output)
        and receipt["input_sha256"] == sha(src),
        "B provenance",
    )
    source = pq.read_table(src, columns=["document_id", "text"]).to_pylist()
    scores = pq.read_table(
        output, columns=["document_id", "sentences", *a.names]
    ).to_pylist()
    require(
        len(source)
        == len(scores)
        == receipt["n"]
        == len({x["document_id"] for x in scores}),
        "count",
    )
    require(
        all(
            x["document_id"] == y["document_id"]
            for x, y in zip(source, scores, strict=True)
        ),
        "order",
    )
    last = len(source) if a.stop is None else a.stop
    require(0 <= a.first < last <= len(source), "selection")
    order = sorted(range(len(source)), key=lambda i: scores[i]["sentences"])[
        a.first : last
    ]
    rows = [scores[i] for i in order]
    payload = "".join(
        json.dumps([source[i]["document_id"], source[i]["text"]], ensure_ascii=False)
        + "\n"
        for i in order
    ).encode()
    config = verify(a.reference)
    del config["oracle"]
    config.update(
        program=sha(a.script),
        panel=a.panel,
        part=a.part,
        source=sha(src),
        inputs=hashlib.sha256(payload).hexdigest(),
        first=a.first,
        stop=last,
        expected=sha(output),
    )
    return rows, payload, config


def call(a, payload, config, path):
    tmp = path.with_suffix(".partial")
    path.parent.mkdir(exist_ok=True, parents=True, mode=0o700)
    command = [
        "docker",
        "run",
        "--rm",
        "--platform",
        "linux/amd64",
        "--name",
        "nilc-supplement-" + uuid.uuid4().hex,
        "--network",
        a.network,
        "--memory",
        a.memory,
        "--memory-swap",
        a.memory,
        "-i",
        "-e",
        "PYTHONHASHSEED=42",
        "-e",
        "PYTHONWARNINGS=ignore",
        "-e",
        "OPENBLAS_NUM_THREADS=1",
        "-e",
        "OMP_NUM_THREADS=1",
        "-e",
        "PYTHONDONTWRITEBYTECODE=1",
        "-e",
        "PYTHONPATH=/opt/text_metrics",
        "-v",
        f"{a.reference.resolve()}/text_metrics:/opt/text_metrics/text_metrics:ro",
        "-v",
        f"{a.script.resolve()}:/run_control.py:ro",
        "--entrypoint",
        "python3",
        IMAGE,
        "/run_control.py",
    ]
    if a.part != "all":
        command.append(a.part)
        if a.panel == "official":
            command.append("--compare")
    with tmp.open("xb") as f:
        subprocess.run(command, check=True, input=payload, stdout=f)
    require(config == inputs(a)[2], "inputs changed during run")
    with path.with_suffix(".json").open("x") as f:
        json.dump({"config": config, "output": sha(tmp)}, f, indent=2)
    tmp.rename(path)


def observations(a):
    if a.panel == "official":
        return {
            (row["id"], k): row["values"][k]
            for row in map(
                json.loads,
                (a.root / "results/official-R.jsonl").read_text().splitlines(),
            )
            for k in a.names
        }
    path = a.matrix / "cells.parquet"
    seal = read(a.matrix / "manifest.json")
    require(seal["rev"] == REV and seal["output"] == sha(path), "matrix")
    records = pq.read_table(
        path,
        columns=["document_id", "metric", "r", "r_state"],
        filters=[("metric", "in", a.names)],
    ).to_pylist()
    values = {
        (r["document_id"], r["metric"]): r["r"]
        if r["r_state"] in ("finite", "zero")
        else None
        for r in records
    }
    require(len(values) == len(records), "duplicate cells")
    return values


def audit(a, rows, path, config):
    seal = read(path.with_suffix(".json"))
    require(seal == {"config": config, "output": sha(path)}, "invalid receipt")
    direct = observations(a)
    folder = a.root / "analysis" / "lsa-check" / a.panel
    if a.part == "all":
        receipt = read(folder / "inputs.json")
        check = receipt["inputs"]
        require(
            all(check[k] == config[k] for k in ("source", "ref", "db", "image"))
            and check["extractor"] == sha(SOURCE),
            "sentence vector provenance",
        )
    # A whole shard may lack direct calls. Counter() leaves that field out
    # when converted to a dict, which would make zero overlap ambiguous.
    stats = Counter(R=0)
    with path.open() as data:
        for b, x in zip(rows, map(json.loads, data), strict=True):
            uid = b["document_id"]
            require(x["id"] == uid, "document order")
            if a.part == "all":
                item = folder / key(uid)
                require(
                    sha(item) == receipt["arrays"][item.name], "changed vector receipt"
                )
                with np.load(item, allow_pickle=False) as doc:
                    metadata = json.loads(str(doc["metadata"]))
                    n = len(doc["ends"])
                require(
                    x["digest"] == metadata["sentences"]
                    and n == x["sentences"] == b["sentences"],
                    "sentence vectors",
                )
                require(
                    x["test"] == "enumeration"
                    and x["control"] == 37311
                    and x["pairs"] == sum(x["counts"]) == n * (n - 1) // 2,
                    "enumeration",
                )
                require(
                    all(
                        0 <= n1 <= n2
                        for n1, n2 in zip(x["inspected"], x["counts"], strict=True)
                    ),
                    "cosine sample",
                )
                stats.update(
                    sentences=n, pairs=x["pairs"], inspected=sum(x["inspected"])
                )
                for label, count in zip(
                    ["dd", "ds", "sd", "ss"], x["counts"], strict=True
                ):
                    stats[label] += count
                values = dict(zip(a.names, x["published"], strict=True))
                require(
                    values[a.names[0]] == round(x["mean"], 5)
                    and values[a.names[1]] == round(np.float64(x["std"]), 5),
                    "publication",
                )
            else:
                require(
                    x["test"] == "short_keys"
                    and x["limit"] == 256
                    and x["checked"] == (a.panel == "official"),
                    "cache policy",
                )
                if a.panel != "official":
                    require(
                        x["skipped"] > 0 and x["longest"] > 256,
                        "cache experiment not exercised",
                    )
                stats.update(skipped=x["skipped"], slots=x["slots"])
                values = x["values"]
            require(set(values) == set(a.names), "columns")
            for k, value in values.items():
                require(
                    value == b[k],
                    f"mismatch with B at row {stats['documents'] + 1} {k}",
                )
                stats["B"] += 1
                ref = direct[uid, k]
                if ref is not None:
                    require(
                        value == ref,
                        f"mismatch with R at row {stats['documents'] + 1} {k}",
                    )
                    stats["R"] += 1
            stats["documents"] += 1
    print(
        json.dumps(
            {
                "panel": a.panel,
                "part": a.part,
                "first": config["first"],
                "stop": config["stop"],
                **stats,
            }
        ),
        flush=True,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("reference", type=Path)
    p.add_argument("network")
    p.add_argument("matrix", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("part", choices=("all", "given", "span"))
    p.add_argument("panel", choices=("official", *LABELS))
    p.add_argument("--first", type=int, default=0)
    p.add_argument("--stop", type=int)
    p.add_argument("--memory", default="2300m")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    a.script = Path(__file__).with_name(
        "lsa_enumerate.py" if a.part == "all" else "lsa_cache.py"
    )
    group = "givenness" if a.part == "given" else a.part
    a.names = [f"lsa_{group}_{s}" for s in ("mean", "std")]
    rows, payload, config = inputs(a)
    path = a.output / f"{a.part}-{a.panel}-{config['first']}-{config['stop']}.jsonl"
    if not a.check:
        require(
            not path.exists() and not path.with_suffix(".json").exists(),
            "previous trial exists",
        )
        call(a, payload, config, path)
    audit(a, rows, path, config)


if __name__ == "__main__":
    main()
