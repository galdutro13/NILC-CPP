"""Verify tokenization and the six LX metrics' input counts in a private census."""

import argparse
import hashlib
import json
import os
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from collect import model_hashes
from lx_census import save, selected
from lx_reference import authenticated
from lx_spacing import EXTRA
from panel import LX, check_inputs, inventory, require, same, sha
from porttinari import read_trace, trace
from run_python import IMAGE, verify

DIVIDE = re.compile("[" + "".join(EXTRA) + "]")
JAVA = Path(__file__).resolve().with_name("LxTokens.java")
READER = """
import contextlib, json, os, sys
import text_metrics as tm
from text_metrics.resource_pool import rp
with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
    for line in sys.stdin:
        index, raw = json.loads(line)
        rp._unpinned_cache.clear()
        tokens = rp.get("tokens",tm.Text(raw))
        print(json.dumps([index,tokens]),file=sys.__stdout__,flush=True)
"""


READER_HASH = hashlib.sha256(READER.encode()).hexdigest()


def native(a):
    rows, record = selected(a.work)
    inputs = {
        "before": sha(a.prior),
        "after": sha(a.current),
        "models": model_hashes(a.models),
        "frame": record,
    }
    require(inputs["models"] == inventory("B"), "models changed")
    a.trace.mkdir(mode=0o700)
    src = a.trace / "cases.parquet"
    pq.write_table(
        pa.table(
            {"document_id": [r["uid"] for r in rows], "text": [r["text"] for r in rows]}
        ),
        src,
    )
    check_inputs(src, rows)
    digests = []
    for name, exe in [("before", a.prior), ("after", a.current)]:
        dest = a.trace / (name + ".trace")
        trace(exe, a.models, src, dest)
        digests.append(sha(dest))
        require(inputs[name] == sha(exe), "binary changed")
        print(name, digests[-1], flush=True)
    require(
        model_hashes(a.models) == inputs["models"] and len(set(digests)) == 1,
        "model drift or different traces",
    )
    check_inputs(src, rows)
    save(a.trace / "native.json", {**inputs, "trace": digests[0], "cases": sha(src)})


def reference(a):
    rows, record = selected(a.work)
    identity = verify(a.reference)
    src = a.trace / "python.jsonl"
    query = [
        "docker",
        "run",
        "--rm",
        "--network",
        a.network,
        "--platform",
        "linux/amd64",
        "--memory",
        "900m",
        "--memory-swap",
        "900m",
        "-i",
        "-e",
        "PYTHONHASHSEED=42",
        "-e",
        "OPENBLAS_NUM_THREADS=1",
        "-e",
        "OMP_NUM_THREADS=1",
        "-e",
        "PYTHONDONTWRITEBYTECODE=1",
        "-e",
        "PYTHONWARNINGS=ignore",
        "-e",
        "PYTHONPATH=/opt/text_metrics",
        "-v",
        f"{a.reference.resolve()}/text_metrics:/opt/text_metrics/text_metrics:ro",
        "--entrypoint",
        "python3",
        IMAGE,
        "-c",
        READER,
    ]
    data = "".join(json.dumps([i, r["text"]]) + "\n" for i, r in enumerate(rows))
    with src.open("xb") as output:
        subprocess.run(query, input=data.encode(), stdout=output, check=True)
    require(identity == verify(a.reference), "reference changed")
    save(
        a.trace / "python.json",
        {"identity": identity, "reader": READER_HASH, "frame": record, "sha": sha(src)},
    )
    print(len(rows), sha(src))


JDK = "eclipse-temurin@sha256:a23dfdaf46f0fed2a5332565fe504fc02cfe0149ca68f6a58722ab96020cf68d"
JAR = "f9f9632cf9e89e6ddd5e6bbb3dfad4f03d614d11c042ef338a1c59bf6e2ee71e"


def read_tokens(path):
    with path.open() as f:
        for i, line in enumerate(f):
            pos, document = json.loads(line)
            require(i == pos, "token order")
            yield document


def jar_inputs(path):
    for doc in read_tokens(path):
        for sent in doc:
            require(
                all(token and token.split() == [token] for token in sent),
                "token still contains general whitespace",
            )
            yield (" ".join(sent) + "\n").encode()


def pieces(token):
    return list(filter(None, DIVIDE.split(token)))


def java(a):
    require(sha(a.jar) == JAR, "unknown parser")
    src = a.trace / "python.jsonl"
    data = b"".join(jar_inputs(src))
    dest = a.trace / "tokens.txt"
    query = [
        "docker",
        "run",
        "--rm",
        "--network",
        "none",
        "--memory",
        "380m",
        "-i",
        "-v",
        f"{a.jar.resolve()}:/lx.jar:ro",
        "-v",
        f"{JAVA}:/LxTokens.java:ro",
        "--entrypoint",
        "java",
        JDK,
        "-Xmx164m",
        "-classpath",
        "/lx.jar",
        "/LxTokens.java",
    ]
    with dest.open("xb") as output:
        subprocess.run(query, input=data, stdout=output, check=True)
    require(sha(a.jar) == JAR, "parser changed")
    save(
        a.trace / "java.json",
        {
            "jar": JAR,
            "jdk": JDK,
            "reader": sha(JAVA),
            "tokens": sha(src),
            "result": sha(dest),
        },
    )
    print(len(data), sha(dest))


def measure(doc, stream):
    counts = Counter(documents=1, sentences=len(doc))
    before, after = Counter(), Counter()
    for sent in doc:
        words = []
        for w in sent:
            group = pieces(w)
            if not group:
                counts["dropped"] += 1
            elif len(group) > 1:
                counts["split"] += 1
            elif group != [w]:
                counts["trimmed"] += 1
            words.extend(group)
        require(stream.readline() == (" ".join(words) + "\n").encode(), "jar tokens")
        counts["general_tokens"] += len(sent)
        counts["lx_tokens"] += len(words)
        counts["affected_sentences"] += int(words != sent)
        counts["emptied"] += int(not words and bool(sent))
        for group, size in ((before, len(sent)), (after, len(words))):
            group["lx_max_tokens"] = max(group["lx_max_tokens"], size)
            group["lx_omitted"] += int(size > 699)
            group["lx_trees"] += int(0 < size <= 699)
    return counts, before, after


def group_label(counts):
    if counts["split"]:
        return "dropped_and_split" if counts["dropped"] else "split"
    if counts["dropped"]:
        return "dropped"
    return "edge_only" if counts["trimmed"] else "no_mark_in_tokens"


def check(a):
    rows, values = authenticated(a.work)

    def load(p):
        return json.loads(p.read_text())

    report = load(a.work / "comparison.json")
    inputs = load(a.trace / "native.json")
    src = a.trace / "cases.parquet"
    check_inputs(src, rows)
    require(
        inputs["models"] == inventory("B")
        and inputs["cases"] == sha(src)
        and inputs["frame"] == report["frame"]
        and all(inputs[k] == v for k, v in report["binaries"].items()),
        "wrong native record",
    )
    cpp = a.trace / "after.trace"
    require(
        sha(a.trace / "before.trace") == inputs["trace"] == sha(cpp), "different traces"
    )
    path = a.trace / "python.jsonl"
    actual = a.trace / "tokens.txt"
    digest = verify(a.reference)
    require(
        load(a.trace / "python.json")
        == {
            "identity": digest,
            "reader": READER_HASH,
            "frame": inputs["frame"],
            "sha": sha(path),
        },
        "reference drift",
    )
    proof = load(a.trace / "java.json")
    require(
        proof
        == {
            "jar": JAR,
            "jdk": JDK,
            "reader": sha(JAVA),
            "tokens": sha(path),
            "result": sha(actual),
        },
        "invalid JAR receipt",
    )
    totals = Counter()
    groups = defaultdict(Counter)
    with actual.open("rb") as java_rows:
        for i, (tagged, tokens, (old, new)) in enumerate(
            zip(read_trace(cpp), read_tokens(path), values, strict=True)
        ):
            native_doc = [[token for token, _ in sent] for sent in tagged]
            require(native_doc == tokens, f"reference tokens differ at {i}")
            counts, before, after = measure(tokens, java_rows)
            for stats, result in ((before, old), (after, new)):
                for field in ("lx_max_tokens", "lx_omitted", "lx_trees"):
                    require(stats[field] == result[field], f"diagnostic {field} at {i}")
            counts["changed"] = int(any(not same(old[k], new[k]) for k in LX))
            counts["status"] = int(
                any((old[k] is None) != (new[k] is None) for k in LX)
            )
            counts["with_emptied"] = int(bool(counts["emptied"]))
            totals.update(counts)
            groups[group_label(counts)].update(counts)
        require(not java_rows.read(1), "too many Java outputs")
    require(
        totals["changed"] == report["changed_documents"]
        and totals["status"] == report["changed_status_documents"],
        "inconsistent scores",
    )
    result = {
        "comparison": sha(a.work / "comparison.json"),
        "trace": inputs["trace"],
        "reader": READER_HASH,
        "reference": digest,
        "java": proof,
        "totals": totals,
        "groups": groups,
    }
    if not a.output.exists():
        save(a.output, result)
    require(load(a.output) == result, "different output")
    print(totals)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for fn, fields in (
        (native, "prior current models"),
        (reference, "reference network"),
        (java, "jar"),
        (check, "reference output"),
    ):
        cmd = commands.add_parser(fn.__name__)
        for field in ("work trace " + fields).split():
            cmd.add_argument(field, type=str if field == "network" else Path)
        cmd.set_defaults(operation=fn)
    args = parser.parse_args()
    args.operation(args)
