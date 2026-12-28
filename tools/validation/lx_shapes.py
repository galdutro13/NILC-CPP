"""Compare LX labeled tree structures for all marked sentences in the private census."""

import argparse
import hashlib
import json
import os
import subprocess
from collections import Counter
from pathlib import Path

from collect import model_hashes
from lx_census import save
from lx_inputs import JAR, read_tokens
from panel import inventory, require, sha
from run_python import IMAGE, verify

GRAMMAR = "25b28d44f5c74ae096df1f54f63d50f46ca487fa6feecf9e8060f31bb6631aff"

# Execute the original NLTK adapter, including the escaper and the one-tree-per-line check.
ADAPTER = r"""
import sys,json,hashlib
from text_metrics.resource_pool import rp
parser=rp.parser()
cmd=parser._cmd("unused")
def sha(path):
    with open(path, "rb") as src:
        return hashlib.sha256(src.read()).hexdigest()
def shape(tree):
    return "(" + tree.label() + "".join(shape(node) for node in tree if hasattr(node,"label")) + ")"
print(json.dumps([sha(cmd[3]),sha(cmd[-2])]),flush=True)
for raw in sys.stdin:
    key, group = json.loads(raw)
    try:
        trees=parser.parse_sents(group)
        result=[shape(t) for t in trees]
    except RuntimeError:
        result="RuntimeError"
    print(json.dumps([key,result]),flush=True)
"""


def load(path):
    return json.loads(path.read_text())


def cases(folder):
    original = folder / "python.jsonl"
    proc = folder / "tokens.txt"
    meta = load(folder / "java.json")
    require(
        meta["jar"] == JAR
        and sha(proc) == meta["result"]
        and sha(original) == meta["tokens"] == load(folder / "python.json")["sha"],
        "changed token stream",
    )
    groups = {}
    with proc.open("rb") as stream:
        for doc in read_tokens(original):
            for sent in doc:
                line = stream.readline()
                require(line.endswith(b"\n"), "truncated Java output")
                tokens = line[:-1].decode()
                general = " ".join(sent)
                if tokens == general:
                    continue
                count = len(tokens.split())
                key = (
                    "empty"
                    if not count
                    else "common"
                    if count <= 100
                    else "long"
                    if count <= 200
                    else f"outlier-{count}"
                )
                groups.setdefault(key, []).append((general, tokens))
        require(not stream.read(1), "additional Java output")
    return groups


def select(groups):
    for name, group in groups.items():
        if name == "empty":
            # Separate calls. Multiple blank lines are one undifferentiated gap in LX.
            for i, pair in enumerate(group):
                yield f"empty-{i}", [pair]
        else:
            yield name, group


def parse_cpp(parser, models, lines, log):
    env = {k: v for k, v in os.environ.items() if not k.startswith("NILC_")}
    with log.open("xb") as stream:
        subprocess.run(
            [parser, models],
            input="".join(t + "\n" for t in lines).encode(),
            stderr=stream,
            check=True,
            env=dict(env, NILC_LX="1"),
        )
    return sha(log)


def native(a):
    groups = cases(a.trace)
    a.work.mkdir(mode=0o700)
    exe = sha(a.parser)
    require(model_hashes(a.models) == inventory("B"), "wrong model inventory")
    records = {}
    for name, pairs in groups.items():
        if name == "empty":
            continue
        for index, side in enumerate(("before", "after")):
            path = a.work / (name + "-" + side + ".trace")
            records[path.name] = parse_cpp(
                a.parser, a.models, [pair[index] for pair in pairs], path
            )
            print(name, side, len(pairs), flush=True)
    require(
        sha(a.parser) == exe and model_hashes(a.models) == inventory("B"),
        "native inputs changed",
    )
    save(
        a.work / "native.json",
        {"parser": exe, "records": records, "tokens": sha(a.trace / "java.json")},
    )


def payload(groups):
    return "".join(
        json.dumps([name, [old for old, _ in group]]) + "\n"
        for name, group in select(groups)
    ).encode()


def reference(a):
    groups = cases(a.trace)
    identity = verify(a.reference)
    require(
        load(a.trace / "python.json")["identity"] == identity,
        "wrong Python environment",
    )
    log = a.work / "reference.jsonl"
    data = payload(groups)
    query = [
        "docker",
        "run",
        "--rm",
        "--network",
        a.network,
        "--platform",
        "linux/amd64",
        "--memory",
        "1150m",
        "--memory-swap",
        "1150m",
        "-i",
        "-e",
        "PYTHONDONTWRITEBYTECODE=1",
        "-e",
        "OPENBLAS_NUM_THREADS=1",
        "-e",
        "OMP_NUM_THREADS=1",
        "-e",
        "PYTHONHASHSEED=42",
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
        ADAPTER,
    ]
    with log.open("xb") as stream:
        subprocess.run(query, input=data, stdout=stream, check=True)
    require(verify(a.reference) == identity, "changed Python")
    save(
        a.work / "reference.json",
        {
            "identity": identity,
            "reader": hashlib.sha256(ADAPTER.encode()).hexdigest(),
            "source": hashlib.sha256(data).hexdigest(),
            "output": sha(log),
        },
    )
    print(len(log.read_bytes().splitlines()), sha(log))


def counts(before, after, expected):
    require(len(before) == len(after), "unpaired trees")
    result = Counter(total=len(before))
    for a, b in zip(before, after, strict=True):
        require(
            all(
                tree.startswith("(") and tree.count("(") == tree.count(")")
                for tree in (a, b)
            ),
            "malformed trace",
        )
        result["changed"] += int(a != b)
    if expected == "RuntimeError":
        result["unavailable"] = len(before)
        return result
    require(
        isinstance(expected, list) and all(isinstance(s, str) for s in expected),
        "unknown LX result",
    )
    for a, b, c in zip(before, after, expected, strict=True):
        result["returned"] += 1
        result["old_equal"] += int(a == c)
        result["new_equal"] += int(b == c)
        result["gained"] += int(a != c and b == c)
        result["lost"] += int(a == c and b != c)
        result["neither"] += int(a != c and b != c)
    return result


def check(a):
    groups = cases(a.trace)
    manifest = load(a.summary)
    require(manifest["java"] == load(a.trace / "java.json"), "unverified tokens")
    native = load(a.work / "native.json")
    require(native["tokens"] == sha(a.trace / "java.json"), "other parser input")
    status = load(a.work / "reference.json")
    log = a.work / "reference.jsonl"
    require(
        status["identity"] == manifest["reference"] == verify(a.reference)
        and status["source"] == hashlib.sha256(payload(groups)).hexdigest()
        and status["reader"] == hashlib.sha256(ADAPTER.encode()).hexdigest()
        and status["output"] == sha(log),
        "unexpected R output",
    )
    rows = iter(map(json.loads, log.read_bytes().splitlines()))
    require(next(rows) == [JAR, GRAMMAR], "LX artifacts")
    result = Counter()
    for (key, requests), (returned, shapes) in zip(select(groups), rows, strict=True):
        require(key == returned, "wrong order")
        if key.startswith("empty-"):
            require(shapes == "RuntimeError", "empty tree accepted")
            result["empty_errors"] += 1
            continue
        structures = []
        for side in ("before", "after"):
            target = a.work / f"{key}-{side}.trace"
            require(sha(target) == native["records"][target.name], "trace changed")
            col = [line[line.index("(") :] for line in target.read_text().splitlines()]
            require(len(col) == len(requests), "incomplete trace")
            structures.append(col)
        counter = counts(*structures, shapes)
        result.update(counter)
        print(key, dict(counter))
    require(
        result["empty_errors"] == manifest["totals"]["emptied"]
        and result["empty_errors"] + result["total"]
        == manifest["totals"]["affected_sentences"]
        and result["returned"] + result["unavailable"] == result["total"]
        and result["new_equal"] - result["old_equal"]
        == result["gained"] - result["lost"],
        "incomplete study",
    )
    report = {
        "source": sha(a.summary),
        "grammar": GRAMMAR,
        "jar": JAR,
        "native": native,
        "reference": status,
        "counts": result,
    }
    if not a.output.exists():
        save(a.output, report)
    require(load(a.output) == report, "results changed")
    print(result)


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for fn, fields in (
        (native, "parser models"),
        (reference, "reference network"),
        (check, "reference summary output"),
    ):
        cmd = commands.add_parser(fn.__name__)
        for field in ("trace work " + fields).split():
            cmd.add_argument(field, type=str if field == "network" else Path)
        cmd.set_defaults(operation=fn)
    args = parser.parse_args()
    args.operation(args)
