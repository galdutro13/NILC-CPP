"""Independent recounts on the preserved sequence of (surface, POS) pairs."""

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from boundaries import sha
from porttinari import read_trace
from pronouns import demonstrate, oblique, ratio, resources

NOUNS = {"N", "NPROP"}
ADVERBS = {"ADV", "PDEN", "PREP+ADV"}
CONTENT = NOUNS | ADVERBS | {"V", "VAUX", "PCP", "ADJ"}
PREFIXES = ("verbs", "nouns", "adjectives", "adverbs", "pronouns", "content_word")


def describe(name, observations):
    if observations:
        values = np.asarray(observations, dtype=float)
        result = [np.min(values), np.max(values), np.std(values)]
        result = [float(np.round(x, 5)) for x in result]
    else:
        result = [None] * 3
    return {
        f"{name}_{k}": v
        for k, v in zip(("min", "max", "standard_deviation"), result, strict=True)
    }


def proportions(doc):
    """Vary word eligibility and content divisor independently.

    The 'divisor' control changes the denominator only in sentences with
    words. A punctuation-only sentence still supplies the legacy zero.
    The 'eligibility' control omits these sentences but keeps all tokens
    in the content denominator. Both are experimental decompositions.
    """
    values = [[] for _ in PREFIXES]
    old_content = []
    no_empty = []
    new_divisor = []
    empty = 0
    nwords = 0
    for sent in doc:
        tags = Counter(tag for _, tag in sent if tag != "PU")
        n = tags.total()
        nwords += n
        if not n:
            empty += 1
            old_content.append(0.0 if sent else float("nan"))
            new_divisor.append(old_content[-1])
            continue
        amounts = [
            tags["V"],
            sum(tags[k] for k in NOUNS),
            tags["ADJ"],
            sum(tags[k] for k in ADVERBS),
            sum(v for k, v in tags.items() if "PRO" in k and k not in NOUNS),
            sum(tags[k] for k in CONTENT),
        ]
        for dest, count in zip(values, amounts, strict=True):
            dest.append(count / n)
        old_content.append(amounts[-1] / len(sent))
        no_empty.append(old_content[-1])
        new_divisor.append(amounts[-1] / n)
    current = {}
    old = {}
    for key, fractions in zip(PREFIXES, values, strict=True):
        current.update(describe(key, fractions))
        if key == "content_word":
            old.update(describe(key, old_content))
        else:
            old.update(describe(key, [0.0] if empty else fractions))
    return {
        "no_words": empty,
        "words": nwords,
        "old": old,
        "current": current,
        "divisor": {**old, **describe("content_word", new_divisor)},
        "eligibility": {**current, **describe("content_word", no_empty)},
    }


def recount(doc, approved, alternate):
    verbs, nouns, forms = approved
    _, binary, _ = alternate
    record = proportions(doc)
    for v in ("base", "meso", "inf", "inf+meso"):
        p, q = oblique(doc, verbs, v)
        a, b = sum(p.values()), sum(q.values())
        record[v] = {"num": a, "den": b, "ratio": round(ratio(a, b), 5)}
    for label, lexicon in (("", nouns), ("binary_", binary)):
        for variant in ("old", "degree", "M_filter", "M_all", "MF_filter", "MF_all"):
            events = demonstrate(doc, lexicon, forms, variant)
            key = label + ("original_demonstratives" if variant == "old" else variant)
            if key in record:
                raise ValueError("reused variant label")
            record[key] = {
                "counts": dict(events),
                "ratio": round(ratio(events["num"], events["den"]), 5),
            }
    return record


def analyze(args):
    approved = resources(args.models)
    alternate = resources(args.binary)
    if approved[0] != alternate[0] or approved[2] != alternate[2]:
        raise ValueError(
            "counterfactual changed the verb inventory or demonstrative forms"
        )
    args.output.mkdir(mode=0o700, exist_ok=False)
    receipt = {}
    mismatches = []
    for label in ("main-standard", "main-large", "main-extreme"):
        trace = args.trace / (label + ".trace")
        cpp = args.results / (label + "-B-core.parquet")
        control = args.trace / (label + ".parquet")
        dst = args.output / (label + ".json")
        results = []
        for doc, row, r in zip(
            read_trace(trace),
            pq.read_table(cpp).to_pylist(),
            pq.read_table(control).to_pylist(),
            strict=True,
        ):
            uid = row["document_id"]
            if uid != r["document_id"]:
                raise ValueError("document order changed")
            v = recount(doc, approved, alternate)
            expected = {
                **v["current"],
                "demonstrative_pronoun_ratio": v["M_filter"]["ratio"],
                "oblique_pronouns_ratio": v["base"]["ratio"],
                "words": v["words"],
            }
            for k, x in expected.items():
                if row[k] != x:
                    mismatches.append([uid, k, row[k], x])
            for key, variant in (
                ("demonstrative_pronoun_ratio", "binary_M_filter"),
                ("oblique_pronouns_ratio", "base"),
            ):
                if v[variant]["ratio"] != r[key]:
                    mismatches.append([uid, variant, r[key], v[variant]["ratio"]])
            results.append({"id": uid, **v})
        dst.write_text(json.dumps(results))
        receipt[label] = {
            "trace": sha(trace),
            "candidate": sha(cpp),
            "alternate": sha(control),
            "output": sha(dst),
        }
        print(
            label, len(results), "cumulative discrepancies", len(mismatches), flush=True
        )
    (args.output / "discrepancies.json").write_text(json.dumps(mismatches))
    receipt["lexicons"] = {
        s: {f: sha(path / f) for f in ("nouns.tsv", "delaf.tsv", "rules.json")}
        for s, path in (("approved", args.models), ("alternate", args.binary))
    }
    (args.output / "receipt.json").write_text(json.dumps(receipt, indent=2))
    if mismatches:
        raise ValueError("recount failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("trace", "results", "models", "binary", "output"):
        parser.add_argument("--" + arg, type=Path, required=True)
    analyze(parser.parse_args())
