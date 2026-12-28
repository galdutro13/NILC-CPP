"""Out-of-sample checks of the frozen policies on the remaining UD 2.19 treebanks.

The CLI processes each surface sentence unchanged. The extra files never
participate in fitting lemma preferences or choosing a pronoun rule.
"""

import argparse
import json
import os
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pyarrow.compute as pc
import pyarrow.parquet as pq
from external_checks import learned, normalize, rare
from lemma_choice import evaluate as lemmas
from oblique_transfer import MODES, prepare, rows
from panel import CORE, inventory, require, sha
from porttinari import align, read_trace
from pronouns import BOUND, evaluate, gold, oblique, ratio, resources, uses

DIGESTS = Path(__file__).with_name("ud19extra.sha256")
OPT = {"reference": None, "meso": "mesoclisis", "inf": "infinitive", "inf+meso": "both"}
METRIC = "oblique_pronouns_ratio"


def columns_equal(a, b):
    if a.equals(b):
        return True
    if not a.is_null().equals(b.is_null()):
        return False
    return np.array_equal(
        pc.drop_null(a).to_numpy(), pc.drop_null(b).to_numpy(), equal_nan=True
    )


def extract(a):
    source = a.out / "panel.parquet"
    env = {k: v for k, v in os.environ.items() if not k.startswith("NILC_")}
    env.update(
        OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1"
    )
    for key, opt in OPT.items():
        path = a.out / (key + ".parquet")
        cmd = [
            a.exe,
            "extract",
            "--input",
            source,
            "--output",
            path,
            "--models",
            a.models,
            "--profile",
            "core",
            "--threads",
            "1",
            "--batch-size",
            "32",
            "--prefetch",
            "0",
        ]
        if opt:
            cmd += ["--experimental-obliques", opt]
        with path.with_suffix(".log").open("x") as stream:
            subprocess.run(cmd, env=env, stdout=stream, stderr=stream, check=True)
        print("extracted", key, flush=True)


def compare(a, groups, tags, verbs):
    sources = pq.read_table(a.out / "panel.parquet")
    expected = {m: [] for m in MODES}
    names = []
    for group in groups.values():
        for s in group:
            names.append(s["sid"])
            actual = tags[s["sid"]]
            for m in MODES:
                p, n = oblique(actual, verbs, m)
                expected[m].append(round(ratio(sum(p.values()), sum(n.values())), 5))
    require(
        len(names) == len(set(names)) and names == sources["document_id"].to_pylist(),
        "unexpected panel IDs",
    )
    checked = {}
    for mode in MODES:
        data = pq.read_table(a.out / (mode + ".parquet"))
        require(
            data["document_id"].equals(sources["document_id"])
            and set(data.column_names) == set(CORE) | {"document_id"}
            and len(data.column_names) == 146,
            "unexpected CLI output",
        )
        if mode == "reference":
            baseline = data
        require(data.column_names == baseline.column_names, "column order")
        for k in CORE:
            if k != METRIC:
                require(columns_equal(data[k], baseline[k]), f"{mode} changed {k}")
        require(
            data[METRIC].to_pylist() == expected[mode],
            f"{mode} disagrees with Python recount",
        )
        checked[mode] = {
            "n": len(data),
            "different": sum(
                x != y
                for x, y in zip(expected["reference"], expected[mode], strict=True)
            ),
        }
    return checked


def cintil_rows(tokens):
    """Drop the separator inside the UD clitic label, never in the input."""
    normalized = []
    changed = unresolved = 0
    for raw, parts in tokens:
        labels = []
        for idx, p in enumerate(parts):
            if idx and p[3] == "PRON" and p[1].startswith("-"):
                if p[1][1:].lower() in BOUND:
                    p = [p[0], p[1][1:], *p[2:]]
                    changed += 1
                else:
                    unresolved += 1
            labels.append(p)
        normalized.append((raw, labels))
    return normalized, changed, unresolved


def holdout(group, tags, lex, freq, exclude):
    test = [s for s in group if normalize(s["text"]) not in exclude]
    data, _ = lemmas(test, tags, lex, freq)
    result = {"excluded_train": len(group) - len(test)}
    for k, suffix in [("automatic", "_auto"), ("fixed", "")]:
        paired = [
            r
            for r in data
            if r["candidate"] and r["choices"] > 1 and (not suffix or r["aligned"])
        ]
        a = "binary" + suffix
        b = "frequency" + suffix
        losses = [r for r in paired if r[a] and not r[b]]
        result[k] = {
            "n": len(paired),
            "binary": sum(r[a] for r in paired),
            "frequency": sum(r[b] for r in paired),
            "gained": sum(r[b] and not r[a] for r in paired),
            "lost": len(losses),
            "lost_foi_foram": sum(r["form"] in ("foi", "foram") for r in losses),
        }
    return result


def inspect_tokens(sentence, tagged, verbs, result):
    """Reconcile each changed position, including ambiguities and alignment gaps."""
    positions = {v[:2]: idx for idx, v in align(sentence, tagged).items()}
    tokens = sentence["tokens"]
    marked = {p[6] for _, ps in tokens for p in ps if p[7] == "case"}
    base, _ = oblique(tagged, verbs, "reference")
    meso, _ = oblique(tagged, verbs, "meso")
    inf, _ = oblique(tagged, verbs, "inf")
    for k in meso:
        action = "add" if not base[k] else "remove" if not inf[k] else "stay"
        if k not in positions:
            result[action + "_unaligned"] += 1
            continue
        raw, parts = tokens[positions[k]]
        state = gold(raw, parts, marked)[0]
        label = {True: "positive", False: "negative", None: "unclear"}[state]
        result[action + "_" + label] += 1
        j, i = k
        if (
            base[k]
            and state is False
            and raw.lower() == "se"
            and parts[0][3] == "SCONJ"
            and tagged[j][i][1] == "PROPESS"
        ):
            result["fp_se_conjunction"] += 1


def reconcile_tokens(events, scores):
    for mode in MODES:
        actions = ["stay"]
        if mode not in ("inf", "inf+meso"):
            actions.append("remove")
        if mode in ("meso", "inf+meso"):
            actions.append("add")
        for label, field in [("positive", "tp"), ("negative", "fp")]:
            require(
                sum(events[action + "_" + label] for action in actions)
                == scores[mode]["all"][field],
                "position and function totals disagree",
            )


def report(a):
    groups = defaultdict(list)
    tagged = {}
    sources = pq.read_table(a.out / "panel.parquet").to_pylist()
    norm = unresolved = 0
    for s, row, actual in zip(
        rows(a.ud, DIGESTS), sources, read_trace(a.out / "panel.trace"), strict=True
    ):
        require(
            s["sid"] == row["document_id"] and s["text"] == row["text"], "changed panel"
        )
        if s["part"] == "CINTIL":
            s["tokens"], n, u = cintil_rows(s["tokens"])
            norm += n
            unresolved += u
        groups[s["part"]].append(s)
        tagged[s["sid"]] = actual
    verbs, _, forms = resources(a.models)
    checks = compare(a, groups, tagged, verbs)
    print("checks", checks, flush=True)
    lex, freq, excluded = learned(a.porttinari, a.old / "delaf.tsv")
    items = {}
    for name, group in groups.items():
        print("checking", name, len(group), flush=True)
        audit = defaultdict(Counter)
        events = Counter()
        for s in group:
            rare(s, tagged[s["sid"]], verbs, audit)
            inspect_tokens(s, tagged[s["sid"]], verbs, events)
        study = {
            "sentences": len(group),
            "rare": audit,
            "events": events,
            "lemma": holdout(group, tagged, lex, freq, excluded),
        }
        for kind in ("automatic", "fixed"):
            fixed = kind == "fixed"
            d = {"pairs": uses(group, tagged, forms, fixed)}
            for mode in MODES:
                counts = evaluate(group, tagged, verbs, mode, fixed)
                d[mode] = {
                    k: counts[k]
                    for k in ("all", "coverage", "se_as_negative", "se_as_positive")
                }
            study[kind] = d
        reconcile_tokens(events, study["automatic"])
        items[name] = study
    result = {
        "checks": checks,
        "cintil": {"converted": norm, "unresolved": unresolved},
        "treebanks": items,
    }
    with a.output.open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for opt in ("ud", "models", "old", "exe", "porttinari", "out", "output"):
        cli.add_argument("--" + opt, type=Path, required=True)
    args = cli.parse_args()
    require(not args.output.exists(), "expected a new output")
    for filename, digest in inventory("B").items():
        require(sha(args.models / filename) == digest, filename)
    prepare(args, DIGESTS)
    extract(args)
    report(args)
