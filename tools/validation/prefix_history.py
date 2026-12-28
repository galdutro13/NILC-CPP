"""Test whether the prefix bug of #13 could fire in the complete pt-BR frame.
Keep all files, especially per-sentence samples, in a private work directory.
"""

import argparse
import csv
import hashlib
import json
import os
import shlex
import struct
import subprocess
import sys
from pathlib import Path

import extend_census
import numpy as np
import pyarrow.parquet as pq
import short_texts
import tail_columns
from collect import model_hashes
from lx_census import save
from panel import REPORTS, REV, require, sha
from replay import materialize
from run_python import IMAGE, verify
from snapshots import export
from trajectory import expected_resources

VERSIONS = [
    "04f57f5469712a28deda4bd36649d326128b8ca7",
    "17b498f728da1945ce3043cb2fdf722e65234e37",
]
# Independent screening by the last token of each possible proper prefix.
SIZE = [54, 973, 403936, 1401972]
PROBE = Path(__file__).with_name("prefix_probe.cpp").resolve()


def batches(work, frame):
    yield from short_texts.verified(work / "curtos", frame)
    meta = extend_census.population(frame)
    for src, ids in extend_census.batches(work / "contrastes", meta, "third"):
        yield 2, src, ids
    for src, ids in tail_columns.batches(work / "longos/text", frame):
        yield 3, src, ids


def selection(n):
    k = min(1024, n)
    return [(2 * i + 1) * n // (2 * k) for i in range(k)]


def feed(child, texts, offsets):
    parts = [struct.pack("<Q", len(texts))]
    for text, indices in zip(texts, offsets, strict=True):
        raw = text.encode()
        parts.extend(
            (
                struct.pack("<QQ", len(raw), len(indices)),
                struct.pack(f"<{len(indices)}Q", *indices),
                raw,
            )
        )
    child.stdin.write(b"".join(parts))
    child.stdin.flush()
    data = []
    samples = []
    for i in range(len(texts)):
        row = list(map(int, child.stdout.readline().split()))
        require(len(row) == 8 and min(row) >= 0, "invalid result")
        data.append(row[:-1])
        for _ in range(row[-1]):
            samples.append([i, *json.loads(child.stdout.readline())])
    return data, samples


def store(path, record):
    with path.open("x", encoding="utf8") as f:
        json.dump(record, f, ensure_ascii=False)


def run(a, rev):
    base = a.work / rev[:7]
    probe = base / "probe"
    require((base / "revision").read_text().strip() == rev, "wrong build")
    require(
        model_hashes(a.models) == expected_resources("13") == expected_resources("17"),
        "changed resources",
    )
    dest = base / "counts"
    dest.mkdir(mode=0o700, exist_ok=True)
    sig = {"revision": rev, "probe": sha(probe), "source": sha(PROBE)}
    previous = a.work / VERSIONS[0][:7] / "counts"
    corrected = rev == VERSIONS[1]
    done = [0] * 4
    with subprocess.Popen(
        [probe, a.models], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as child:
        try:
            for g, src, ids in batches(a.qa, a.frame):
                out = dest / (src.stem + ".json")
                key = dict(sig, input=sha(src), band=g)
                if corrected:
                    before = json.loads((previous / out.name).read_text())
                    require(
                        before["input"] == key["input"] and before["band"] == g,
                        "different shard",
                    )
                    counts = np.array(before["data"], dtype=np.int64)
                    bounds = done[g] + counts[:, 2].cumsum()
                    start = [done[g], *bounds[:-1]]
                    draws = [[] for _ in ids]
                    for index in selection(SIZE[g]):
                        if done[g] <= index < bounds[-1]:
                            doc = int(bounds.searchsorted(index, side="right"))
                            draws[doc].append(int(index - start[doc]))
                else:
                    draws = [[] for _ in ids]
                if out.exists():
                    saved = json.loads(out.read_text())
                    require(all(saved[k] == v for k, v in key.items()), "stale result")
                    data, samples = saved["data"], saved["samples"]
                else:
                    data, samples = feed(
                        child,
                        pq.read_table(src, columns=["text"])["text"].to_pylist(),
                        draws,
                    )
                vals = np.array(data, dtype=np.int64)
                require(vals.shape == (len(ids), 7) and np.all(vals >= 0), "shape")
                cursors = [(i, j) for i, j, *_ in samples]
                require(
                    cursors == [(i, j) for i, t in enumerate(draws) for j in t],
                    "sampling",
                )
                if corrected:
                    require(
                        np.array_equal(counts[:, :6], vals[:, :6]),
                        "different eligibility",
                    )
                    require(
                        np.array_equal(counts[:, 6] - vals[:, 6], vals[:, 5]),
                        "different numerator",
                    )
                if not out.exists():
                    store(out, dict(key, data=data, samples=samples))
                done[g] += int(vals[:, 2].sum())
                print(rev[:7], src.stem, done[g], int(vals[:, 5].sum()), flush=True)
        finally:
            child.stdin.close()
            require(not child.stdout.read() and child.wait() == 0, "probe failed")
    require(sha(probe) == sig["probe"] and done == SIZE, "coverage")
    print("complete", rev[:7], done)


def build(a):
    a.work.mkdir(mode=0o700, parents=True, exist_ok=False)
    for rev in VERSIONS:
        c = (a.work / rev[:7]).resolve()
        c.mkdir()
        export(rev[:7], rev, c)
        b = c / "run/mac"
        env = dict(
            os.environ,
            D=str(c / "run"),
            PY=sys.executable,
            KENLM=str(a.kenlm.resolve()),
            BUILD_DIR=str(b),
        )
        subprocess.run(
            ["bash", "tools/build_macos.sh", "-DBUILD_TESTING=OFF"],
            cwd=c,
            env=env,
            check=True,
        )
        # Compile the same translation unit with the extra observation code.
        lines = subprocess.check_output(
            ["ninja", "-t", "commands", "nilc-cpp"], cwd=b, text=True
        ).splitlines()
        (cmd,) = [shlex.split(line) for line in lines if "engine.cpp.o -c " in line]
        obj = str(c / "probe.o")
        step = cmd[: cmd.index("-MD")] + [
            "-I" + str(c / "src"),
            "-c",
            str(PROBE),
            "-o",
            obj,
        ]
        (link,) = [shlex.split(line)[2:-2] for line in lines if " -o nilc-cpp " in line]
        link[link.index("CMakeFiles/nilc-cpp.dir/src/main.cpp.o")] = obj
        link[link.index("nilc-cpp")] = str(c / "probe")
        for task in (step, link):
            subprocess.run(task, check=True, cwd=b)
        (c / "revision").write_text(rev + "\n")


READER = """
import contextlib, json, os, sys
import text_metrics
from text_metrics.resource_pool import rp
from text_metrics.utils import count_occurrences_for_all
with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
    tagger = rp.pos_tagger()
    inventory = tagger.tagset.LOGIC_OPERATORS
    rules = [tuple(w for w, t in p) for p in inventory if len(p) > 1]
    assert len(rules)==11
    prefixes = [p[:i] for p in rules for i in range(1,len(p))]
    assert len(prefixes)==16 and len(set(prefixes))==15
    def count(row):
        return count_occurrences_for_all(row,inventory)
    for p in sorted(set(prefixes) | set(rules)):
        fixed = [(word,"KS") for word in p]
        assert count(fixed)==int(p in rules)+p.count("se")
    for line in sys.stdin:
        index,tokens = json.loads(line)
        row = tagger.tag(tokens)
        assert list(tokens)==[w for w,t in row]
        n = len(tokens)
        counts = hits = 0
        for p in prefixes:
            if len(p)<=n and tuple(w.lower() for w,t in row[-len(p):])==p:
                counts += 1
                hits += all(t=="KS" for w,t in row[-len(p):])
        print(json.dumps([index,counts,hits,count(row)]),file=sys.__stdout__)
"""


def consult(a, rows):
    identity = verify(a.reference)
    args = [
        "docker",
        "run",
        "--rm",
        "--network",
        a.network,
        "--platform",
        "linux/amd64",
        "-i",
        "--memory",
        "900m",
        "--memory-swap",
        "900m",
    ]
    for var in (
        "PYTHONHASHSEED=42",
        "PYTHONDONTWRITEBYTECODE=1",
        "PYTHONWARNINGS=ignore",
        "OMP_NUM_THREADS=1",
        "OPENBLAS_NUM_THREADS=1",
        "PYTHONPATH=/opt/text_metrics",
    ):
        args.extend(["-e", var])
    args.extend(
        [
            "-v",
            f"{a.reference.resolve()}/text_metrics:/opt/text_metrics/text_metrics:ro",
            "--entrypoint",
            "python3",
            IMAGE,
            "-c",
            READER,
        ]
    )
    data = "".join(
        json.dumps([i, words]) + "\n" for i, (_, _, words) in enumerate(rows)
    ).encode()
    response = subprocess.check_output(args, input=data)
    require(verify(a.reference) == identity, "reference changed")
    results = [json.loads(line) for line in response.splitlines()]
    for i, ((g, expected, _), actual) in enumerate(zip(rows, results, strict=True)):
        require(
            actual == [i, *expected], f"reference mismatch in band {g}, position {i}"
        )
    return hashlib.sha256(response).hexdigest()


FIELDS = (
    "sentences",
    "tokens",
    "candidate_sentences",
    "prefixes",
    "tagged",
    "events",
    "numerator",
)


def compare(a):
    bands = [
        dict(
            docs=0,
            candidate_docs=0,
            **dict.fromkeys(FIELDS, 0),
            after=0,
            direct=0,
            direct_prefixes=0,
            direct_numerator=0,
        )
        for _ in range(4)
    ]
    selected = []
    for g, src, ids in batches(a.qa, a.frame):
        pair = []
        for rev in VERSIONS:
            root = a.work / rev[:7]
            result = json.loads((root / "counts" / (src.stem + ".json")).read_text())
            require(
                result["revision"] == rev
                and result["input"] == sha(src)
                and result["probe"] == sha(root / "probe")
                and result["source"] == sha(PROBE)
                and result["band"] == g,
                "wrong probe receipt",
            )
            pair.append(np.array(result["data"], dtype=np.int64))
        before, after = pair
        require(
            before.shape == after.shape == (len(ids), 7)
            and np.all(before >= 0)
            and np.all(after >= 0)
            and np.all(after[:, 0] >= after[:, 2])
            and np.all(after[:, 2] <= after[:, 3])
            and np.all(after[:, 3] <= 2 * after[:, 2])
            and np.all(after[:, 4:6] == 0)
            and np.array_equal(before[:, :6], after[:, :6])
            and np.array_equal(before[:, 6] - after[:, 6], before[:, 5]),
            "different eligibility or numerator",
        )
        row = bands[g]
        start = row["candidate_sentences"]
        counts = np.cumsum(after[:, 2])
        for i, j, n, hits, value, *words in result["samples"]:
            require(
                0 <= i < len(ids)
                and 0 <= j < after[i, 2]
                and n > 0
                and hits == 0
                and value >= 0
                and words,
                "invalid sample",
            )
            rank = start + int(counts[i] - after[i, 2]) + j
            require(rank == selection(SIZE[g])[row["direct"]], "different sample")
            selected.append((g, [n, hits, value], words))
            row["direct"] += 1
            row["direct_prefixes"] += n
            row["direct_numerator"] += value
        row["docs"] += len(ids)
        row["candidate_docs"] += int(np.count_nonzero(before[:, 2]))
        for field, value in zip(FIELDS, before.sum(axis=0), strict=True):
            row[field] += int(value)
        row["after"] += int(after[:, 6].sum())
    report = {
        "versions": VERSIONS,
        "python": REV["R"],
        "probe": sha(PROBE),
        "reader": hashlib.sha256(READER.encode()).hexdigest(),
        "tagged_controls": 26,
        "bands": bands,
        "image": IMAGE,
        "sample_receipt": consult(a, selected),
    }
    report["total"] = {k: sum(b[k] for b in bands) for k in bands[0]}
    validate(report)
    save(a.output, report)


def validate(report):
    bands = report["bands"]
    require(
        report["versions"] == VERSIONS
        and report["python"] == REV["R"]
        and report["image"] == IMAGE
        and report["probe"] == sha(PROBE)
        and report["reader"] == hashlib.sha256(READER.encode()).hexdigest()
        and len(bytes.fromhex(report["sample_receipt"])) == 32
        and report["tagged_controls"] == 26
        and len(bands) == 4,
        "versions",
    )
    require(
        json.loads((REPORTS / "short-stages.json").read_text())["steps"]["13"][
            "affected"
        ]
        == 0,
        "short-band disagreement",
    )
    for i, (row, count) in enumerate(
        zip(bands, [145690, 145677, 141255, 4370], strict=True)
    ):
        require(
            all(type(v) is int and v >= 0 for v in row.values())
            and row["docs"] == count
            and row["candidate_sentences"] == SIZE[i]
            and 0 < row["candidate_docs"] <= min(SIZE[i], count)
            and SIZE[i] <= row["sentences"]
            and SIZE[i] <= row["prefixes"] <= 2 * SIZE[i]
            and row["events"] == row["tagged"] == 0
            and row["after"] == row["numerator"]
            and row["direct"] == len(selection(SIZE[i]))
            and row["direct"] <= row["direct_prefixes"] <= 2 * row["direct"]
            and row["direct_numerator"] <= row["after"],
            "invalid band",
        )
    total = report["total"]
    with (REPORTS / "census-distributions.csv").open() as f:
        (s,) = [r for r in csv.DictReader(f) if r["metric"] == "sentences"]
    require(
        total == {k: sum(b[k] for b in bands) for k in bands[0]}
        and total["docs"] == int(s["n"]) == 436992
        and total["sentences"] * 100000 == int(s["sum_b"])
        and total["tokens"] == 1043320743
        and total["prefixes"] == 3215922
        and total["candidate_docs"] == 60888
        and total["numerator"] == 577303
        and total["direct"] == 3075,
        "invalid totals",
    )
    print(total)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_subparsers(dest="action", required=True)
    for action, paths in [
        ("build", "work kenlm"),
        ("run", "work qa frame old new"),
        ("compare", "work qa frame reference output"),
        ("published", "report"),
    ]:
        parser = modes.add_parser(action)
        for key in paths.split():
            parser.add_argument(key, type=Path)
        if action == "compare":
            parser.add_argument("network")
    args = p.parse_args()
    if args.action == "build":
        build(args)
    elif args.action == "run":
        args.models = materialize(args.work / "resources", args.old, args.new)["13"]
        for version in VERSIONS:
            run(args, version)
    elif args.action == "compare":
        compare(args)
    else:
        validate(json.loads(args.report.read_text()))
