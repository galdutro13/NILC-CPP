"""Census of the first two prespecified Carolina length bands.

Use the same population, texts and five-place rule as the main study.
Both bands have core outputs. Only the shortest also has full outputs.
Private work folders contain full text, identifiers and per-document scores.
Only the count tables produced after a successful check are public.
"""

import argparse
import csv
import hashlib
import json
import os
import re
from collections import Counter
from pathlib import Path

import carolina
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from collect import command, execute, model_hashes
from lx_census import save
from panel import (
    CORE,
    FULL,
    LX,
    MORPH,
    REPORTS,
    REV,
    check_inputs,
    draw,
    inventory,
    native,
    require,
    same,
    sha,
    syntax,
)
from perf.signature import parquet
from run_python import DATABASE, IMAGE, ORACLE
from spacing import scan

LIMITS = (213, 2888)
EXPECTED = (145690, 145677)
BLOCK = 16384


def band(size):
    require(size > 0, "empty body")
    for key, end in enumerate(LIMITS):
        if size <= end:
            return key
    return None


def chunks(work, k, n):
    for lo in range(0, n, BLOCK):
        hi = min(lo + BLOCK, n)
        yield lo, hi, work / f"band-{k}-{lo:06d}-{hi:06d}.parquet"


def extract(root, work):
    work.mkdir(mode=0o700, exist_ok=False)
    texts = [[] for _ in LIMITS]

    def keep(row, body):
        k = band(len(body))
        if k is not None:
            texts[k].append((row["uid"], body))

    frame = scan(root, keep)
    require(frame == json.loads((REPORTS / "spacing.json").read_text()), "wrong frame")
    meta = {"frame": frame["frame"], "size": frame["eligible"], "parts": {}}
    for k, rows in enumerate(texts):
        require(len(rows) == EXPECTED[k], "wrong band size")
        for lo, hi, src in chunks(work, k, len(rows)):
            ids, raw = zip(*rows[lo:hi], strict=True)
            pq.write_table(pa.table({"document_id": ids, "text": raw}), src)
            meta["parts"][src.name] = sha(src)
        print(
            k,
            len(rows),
            "documents",
            sum(len(s) for _, s in rows),
            "characters",
            flush=True,
        )
    save(work / "inputs.json", meta)


def verified(work, population):
    meta = json.loads((work / "inputs.json").read_text())
    rows = pq.read_table(
        population, columns=["uid", "genre", "source", "length", "text_sha"]
    ).to_pylist()
    carolina.validate("frame", rows)
    require(
        meta["frame"] == carolina.EXPECTED["frame"]
        and meta["size"] == len(rows)
        and len(rows) == len({r["uid"] for r in rows}) == 436992,
        "wrong inventory",
    )
    prepared = []
    for k, n in enumerate(EXPECTED):
        group = [row for row in rows if band(row["length"]) == k]
        require(len(group) == n, "wrong number of documents")
        for lo, hi, src in chunks(work, k, n):
            batch = group[lo:hi]
            require(sha(src) == meta["parts"][src.name], "changed input")
            ids = check_inputs(src, batch)
            prepared.append((k, src, ids))
    require(
        sorted(meta["parts"]) == sorted(src.name for _, src, _ in prepared),
        "unexpected part",
    )
    return prepared


FINAL = "6a15be29ca78c7ed45408cf3d10ab47f9cb7164a"


def evaluate(
    src,
    ids,
    dest,
    side,
    exe,
    profile,
    models,
    trusted,
    check,
    *,
    threads=2,
    batch_size=512,
    snapshot=None,
    trace=False,
):
    """Bind both the command and all artifacts to a single private receipt."""
    path = dest / f"{side}-{profile}.parquet"
    record, log = path.with_suffix(".json"), path.with_suffix(".log")
    options = command(exe, models, src, path, profile, False)
    for key, value in (("--threads", str(threads)), ("--batch-size", str(batch_size))):
        options[options.index(key) + 1] = value
    if snapshot is None:
        require(side in ("A", "B"), "unknown endpoint")
        snapshot = (REV["A"] if side == "A" else FINAL, inventory(side))
    expected = {
        "revision": snapshot[0],
        "binary": trusted,
        "models": snapshot[1],
        "source": sha(src),
        "rows": len(ids),
        "command": options,
    }
    if trace:
        require(threads == 1, "trace requires serial execution")
        expected["trace"] = True
    require(sha(exe) == trusted, "executable changed")
    if not record.exists():
        require(not check and not path.exists() and not log.exists(), "missing receipt")
        seconds = execute(options, log, trace)
        parquet(path, profile, ids, profile == "full")
        require(sha(exe) == trusted and sha(src) == expected["source"], "input drift")
        save(record, {**expected, "output": sha(path), "log": sha(log)})
        print(src.stem, side, profile, len(ids), round(seconds, 1), flush=True)
    saved = json.loads(record.read_text())
    require(
        saved == {**expected, "output": sha(path), "log": sha(log)},
        "replay inputs or output changed",
    )
    return parquet(path, profile, ids, profile == "full"), sha(record)


def profiles(k):
    return {"core": CORE, "full": FULL} if k == 0 else {"core": CORE}


def check_instances(folder, batches, builds, check, limit):
    def resources():
        for side, (exe, models, digest) in builds.items():
            require(sha(exe) == digest, "binary digest")
            require(model_hashes(models) == inventory(side), "model mismatch")

    resources()
    for k, src, ids in batches:
        if k > limit:
            continue
        dest = folder / src.stem
        if not check:
            dest.mkdir(exist_ok=True, mode=0o700)
        results = {}
        receipts = []
        for side, (exe, models, digest) in builds.items():
            for profile in profiles(k):
                result, receipt = evaluate(
                    src, ids, dest, side, exe, profile, models, digest, check
                )
                receipts.append(receipt)
                if profile == "core":
                    core = result
                else:
                    require(
                        not core.delta(result.subset(core.names)).any(),
                        "different result across profiles",
                    )
                results[side] = result
        yield k, src, results, receipts
    resources()


def execute_study(a):
    batches = verified(a.work, a.population)
    builds = {
        "A": (a.exe_a, a.models_a, a.digest_a),
        "B": (a.exe_b, a.models_b, a.digest_b),
    }
    check = a.action == "check"
    iterator = check_instances(a.work, batches, builds, check, a.last_band)
    if check:
        summarize(a, iterator)
    else:
        for _ in iterator:
            pass
        print("verified selected profiles in both versions")


def detect(old, new, partial, invalid):
    """Extend value/validity comparison by the incomplete-parse states."""
    changed = old.delta(new)
    require(len(partial) == len(invalid) == len(old.ids), "bad status vector")
    if not LX.issubset(old.names):
        require(not any(partial) and not any(invalid), "unexpected core diagnostics")
    for k in LX.intersection(old.names):
        j = old.names.index(k)
        changed[:, j] |= partial
    for i, names in enumerate(invalid):
        for k in names:
            changed[i, old.names.index(k)] = True
    numeric = (
        ~old.missing & ~new.missing & np.isfinite(old.values) & np.isfinite(new.values)
    )
    up = numeric & (old.values < new.values)
    down = numeric & (old.values > new.values)
    require(not ((up | down) & ~changed).any(), "unreported change")
    return changed, numeric, up, down


def compare_sample(old, new, main, sample, group):
    observed = []
    for i, uid in enumerate(old.ids):
        if uid not in main:
            continue
        require(main[uid]["band"] == group, "sample in wrong band")
        for side, arr in (("A", old), ("B", new)):
            expected = sample[side][uid]
            for j, k in enumerate(arr.names):
                value = None if arr.missing[i, j] else arr.values[i, j]
                require(same(value, expected[k]), "different score in main sample")
        observed.append(i)
    return observed


def accumulate(totals, old, new, partial, invalid, selected, weights):
    changed, numeric, up, down = detect(old, new, partial, invalid)
    sample = changed[selected, :]
    require(len(weights) == len(selected), "unpaired weights")
    totals["observed"] += len(selected)
    totals["weights"] += sum(weights)
    require(set(totals["columns"]) == set(old.names), "profile coverage")
    if "full" in totals:
        totals["partial_a"] += int(sum(partial))
        totals["invalid_b"] += sum(bool(d) for d in invalid)
    for profile, fields in profiles(0 if "full" in totals else 1).items():
        pos = [old.names.index(k) for k in fields]
        n = changed[:, pos].sum(1)
        totals[profile].update(map(int, n))
        totals[profile + "_sample"] += int((n[selected] > 0).sum())
    for j, k in enumerate(old.names):
        totals["columns"][k].update(
            changes=int(changed[:, j].sum()),
            numeric=int(numeric[:, j].sum()),
            increases=int(up[:, j].sum()),
            decreases=int(down[:, j].sum()),
            sample=int(sample[:, j].sum()),
            mass=sum(w for flag, w in zip(sample[:, j], weights, strict=True) if flag),
        )


def counts(k=0):
    result = {
        "observed": 0,
        "weights": 0.0,
        "empty_b": 0,
        "core": Counter(),
        "core_sample": 0,
        "columns": {key: Counter() for key in (FULL if k == 0 else CORE)},
    }
    if k == 0:
        result.update(full=Counter(), full_sample=0, partial_a=0, invalid_b=0)
    return result


def tables(name):
    with (REPORTS / "carolina" / name).open() as f:
        return [r for r in csv.DictReader(f) if r["level"] == "band"]


def checked_band(k, totals, *, size=None, upper=None):
    n = EXPECTED[k] if size is None else size
    require(abs(totals["weights"] - n) < 1e-6, "incorrect survey mass")
    metrics = {
        r["metric"]: r for r in tables("group-metrics.csv") if int(r["band"]) == k
    }
    survey = {r["profile"]: r for r in tables("groups.csv") if int(r["band"]) == k}
    require(set(metrics) == set(FULL), "missing survey metric")
    require(set(totals) == set(counts(k)), "wrong set of profiles")
    require(set(totals["columns"]) == set(FULL if k == 0 else CORE), "census columns")
    require(
        all(
            type(totals[z]) is int and 0 <= totals[z] <= n
            for z in (("partial_a", "invalid_b", "empty_b") if k == 0 else ("empty_b",))
        ),
        "invalid state totals",
    )
    for key, col in totals["columns"].items():
        ref = metrics[key]
        if key in MORPH:
            require(
                col["numeric"] <= n - totals["empty_b"],
                "missing score treated as numeric",
            )
        require(
            all(
                type(col[m]) is int
                for m in ("increases", "decreases", "numeric", "changes", "sample")
            )
            and min(col["increases"], col["decreases"], col["sample"]) >= 0
            and col["increases"] + col["decreases"]
            <= min(col["numeric"], col["changes"])
            and max(col["numeric"], col["changes"]) <= n
            and col["sample"]
            <= col["changes"]
            <= n - totals["observed"] + col["sample"],
            "invalid column counts",
        )
        require(
            int(ref["N"]) == n
            and int(ref["n"]) == totals["observed"]
            and int(ref["n_changed"]) == col["sample"]
            and abs(float(ref["proportion"]) - col["mass"] / n) < 1e-11,
            "wrong sample count or prevalence",
        )
    for profile, keys in profiles(k).items():
        hist = totals[profile]
        total = sum(count * freq for count, freq in hist.items())
        mass = sum(totals["columns"][m]["mass"] for m in keys)
        ref = survey[profile]
        require(
            all(
                0 <= pos <= len(keys) and type(num) is int and num > 0
                for pos, num in hist.items()
            )
            and sum(hist.values()) == n
            and total == sum(totals["columns"][m]["changes"] for m in keys)
            and int(ref["n_changed"]) == totals[profile + "_sample"]
            and abs(mass / n - float(ref["count_mean"])) < 1e-11,
            "column totals or sample disagree",
        )
        totals[profile] = {
            "histogram": {str(num): value for num, value in sorted(hist.items())},
            "n_changed": n - hist[0],
            "n_cells": total,
            "n_metrics": sum(totals["columns"][m]["changes"] > 0 for m in keys),
        }
        print(k, profile, n, "unchanged", hist[0], "mean", round(total / n, 5))
    return {"upper": LIMITS[k] if upper is None else upper, "n": n, **totals}


def published_report(data):
    """Recompute totals from the public histograms and marginal counts."""
    require(data["reference_frame"] == carolina.EXPECTED["frame"], "wrong frame")
    require(set(data["binaries"]) == {REV["A"], FINAL}, "wrong binaries")
    require(
        all(
            re.fullmatch("[a-f0-9]{64}", v)
            for v in [data["inputs"], data["receipts"], *data["binaries"].values()]
        ),
        "invalid digest",
    )
    require(len(data["bands"]) == len(LIMITS), "incomplete census")
    for k, row in enumerate(data["bands"]):
        profile_counts = {
            field: Counter({int(i): n for i, n in row[field]["histogram"].items()})
            for field in profiles(k)
        }
        totals = {key: v for key, v in row.items() if key not in {"upper", "n"}}
        require(
            checked_band(k, {**totals, **profile_counts}) == row, "inconsistent band"
        )


def check_controls(report, digest, core, syntax):
    """Check the conditioned subsets against the published census margins."""
    first = report["bands"][0]
    ncore = sum(row["n"] - row["core"]["n_changed"] for row in report["bands"])
    nsyntax = first["full"]["n_changed"] - first["core"]["n_changed"]
    reference = {"db": DATABASE, "image": IMAGE, "oracle": sha(ORACLE), "ref": REV["R"]}
    for r, scope, n, keys in (
        (core, "all_core_stable", ncore, CORE),
        (syntax, "syntax_only", nsyntax, FULL),
    ):
        require(
            r["report"] == digest
            and r["scope"] == scope
            and r["n"] == n
            and r["reference"] == reference
            and re.fullmatch("[a-f0-9]{64}", r["receipt"]),
            "mismatched reference control",
        )
        require(set(r["scores"]) == {"A", "B"}, "missing side")
        for row in r["scores"].values():
            totals, errors = row["counts"], row["differences"]
            require(
                set(totals) <= {"equal", "different", "unpaired"}
                and all(type(i) is int and i > 0 for i in totals.values())
                and sum(totals.values()) == n * len(keys)
                and set(errors) <= set(keys)
                and all(type(i) is int and 0 < i <= n for i in errors.values())
                and sum(errors.values()) == totals.get("different", 0),
                "inconsistent totals",
            )
        print(scope, n, "documents", n * len(keys), "positions per version")
    require(core["scores"]["A"] == core["scores"]["B"], "unequal stable outputs")
    for k in CORE:
        diffs = [v["differences"].get(k, 0) for v in syntax["scores"].values()]
        require(
            diffs[0] == diffs[1] <= core["scores"]["A"]["differences"].get(k, 0),
            "inconsistent core subset",
        )


def no_words(new):
    """No sentence with words means no observations for all six triples."""
    pos = new.names.index("words")
    empty = new.values[:, pos] == 0
    require(
        not new.missing[:, pos].any() and np.isfinite(new.values[:, pos]).all(),
        "word count",
    )
    for name in MORPH:
        require(
            np.array_equal(empty, new.missing[:, new.names.index(name)]),
            "morphosyntactic state differs from word count",
        )
    return int(empty.sum())


def summarize(a, iterator):
    meta = draw(a.study / "data")
    sample, _, executables = native(a.study, meta)
    require(executables["A"] == a.digest_a, "wrong baseline binary")
    main = {r["uid"]: r for r in meta}
    report = [counts(k) for k in range(a.last_band + 1)]
    digests = hashlib.sha256()
    for k, src, values, receipts in iterator:
        for receipt in receipts:
            digests.update(bytes.fromhex(receipt))
        old, new = values["A"], values["B"]
        report[k]["empty_b"] += no_words(new)
        if "full" in profiles(k):
            folder = a.work / src.stem
            partial = (
                pq.read_table(folder / "A-full.parquet", columns=["lx_omitted"])[
                    "lx_omitted"
                ].to_numpy()
                > 0
            )
            rows = pq.read_table(
                folder / "B-full.parquet",
                columns=["document_id", "lx_omitted", *sorted(LX), "dep_distance"],
            ).to_pylist()
            reasons = syntax(rows, folder / "B-full.log")
            invalid = [reasons.get(uid, {}) for uid in new.ids]
        else:
            partial = np.zeros(len(old.ids), dtype=bool)
            invalid = [{} for _ in old.ids]
        selected = compare_sample(old, new, main, sample, k)
        weights = [main[old.ids[i]]["weight"] for i in selected]
        accumulate(report[k], old, new, partial, invalid, selected, weights)
    save(
        a.output,
        {
            "reference_frame": carolina.EXPECTED["frame"],
            "inputs": sha(a.work / "inputs.json"),
            "receipts": digests.hexdigest(),
            "binaries": {REV["A"]: a.digest_a, FINAL: a.digest_b},
            "bands": [checked_band(k, t) for k, t in enumerate(report)],
        },
    )


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    create = sub.add_parser("extract")
    create.add_argument("corpus", type=Path)
    create.add_argument("work", type=Path)
    check = sub.add_parser("inputs")
    check.add_argument("work", type=Path)
    check.add_argument("population", type=Path)
    public = sub.add_parser("published")
    public.add_argument("report", type=Path)
    public.add_argument("--controls", nargs=2, type=Path, metavar=("CORE", "SYNTAX"))
    for mode in ("run", "check"):
        study = sub.add_parser(mode)
        for field in ("work", "population", "exe_a", "models_a", "exe_b", "models_b"):
            study.add_argument(field, type=Path)
        study.add_argument("digest_a")
        study.add_argument("digest_b")
        study.add_argument("--last-band", type=int, choices=[0, 1], default=1)
        if mode == "check":
            study.add_argument("study", type=Path)
            study.add_argument("output", type=Path)
    a = cli.parse_args()
    if a.action == "extract":
        extract(a.corpus, a.work)
    elif a.action == "inputs":
        print("verified", len(verified(a.work, a.population)), "parts")
    elif a.action == "published":
        report = json.loads(a.report.read_text())
        published_report(report)
        if a.controls:
            check_controls(
                report, sha(a.report), *(json.loads(p.read_text()) for p in a.controls)
            )
    else:
        execute_study(a)


if __name__ == "__main__":
    main()
