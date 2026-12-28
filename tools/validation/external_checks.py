"""Measure transfer without fitting new rules or changing NILC outputs.

The form audit describes rare constructions. Keep it separate from the
function-based precision and recall produced by oblique_transfer.py.
"""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow.parquet as pq
from lemma_choice import bootstrap, evaluate, inventory, rank, score, training
from oblique_transfer import rows
from panel import inventory as hashes
from panel import require, sha
from porttinari import align, corpus, partitions, read_trace
from pronouns import PREP, fixed_tag, gold, oblique, personal, resources

EXTERNAL = ("Bosque.CF", "PetroGold", "Bosque.CP")


def normalize(text):
    return " ".join(text.lower().split())


def meso_form(raw, parts):
    """Look at the UD compound and inflection; never consult the suffix list."""
    if len(parts) != 2:
        return False
    verb, pron = parts
    features = verb[5].split("|")
    pieces = raw.lower().split("-")
    return (
        verb[3] in ("VERB", "AUX")
        and ("Mood=Cnd" in features or "Tense=Fut" in features)
        and personal(pron)
        and len(pieces) == 3
        and all(pieces)
        and pieces[1] == pron[1].lower()
    )


def inf_subject(tokens, i, byid):
    """Separate infinitive heads from the infinitive of a passive or copula."""
    raw, parts = tokens[i]
    if i == 0 or tokens[i - 1][0].lower() != "de" or raw.lower() not in PREP:
        return None
    if len(parts) != 1 or not personal(parts[0]):
        return None
    pron = parts[0]
    head = byid.get(pron[6])
    if pron[7].split(":")[0] != "nsubj" or not head:
        return None

    def infinitive(p):
        return p[3] in ("VERB", "AUX") and "VerbForm=Inf" in p[5].split("|")

    if infinitive(head):
        return "head"
    for p in byid.values():
        if p[6] == head[0] and p[7].split(":")[0] in ("aux", "cop") and infinitive(p):
            return "auxiliary"
    return None


def rare(s, actual, verbs, counts):
    tokens = s["tokens"]
    byid = {p[0]: p for _, ps in tokens for p in ps}
    marked = {p[6] for p in byid.values() if p[7] == "case"}
    matched = align(s, actual)
    tagged = [[(raw, fixed_tag(ps)) for raw, ps in tokens]]
    for kind, labels in (("automatic", actual), ("fixed", tagged)):
        c = counts[kind]
        base, _ = oblique(labels, verbs, "reference")
        meso, _ = oblique(labels, verbs, "meso")
        inf, _ = oblique(labels, verbs, "inf")
        both, _ = oblique(labels, verbs, "inf+meso")
        require(inf <= base <= meso and both == inf + (meso - base), "interaction")
        added = set(meso - base)
        removed = set(base - inf)
        c["meso_added"] += len(added)
        c["inf_removed"] += len(removed)
        for i, (raw, parts) in enumerate(tokens):
            form = meso_form(raw, parts)
            subject = inf_subject(tokens, i, byid)
            if not form and not subject:
                continue
            group = "meso" if form else "subject"
            c[group + "_candidates"] += 1
            if i not in matched:
                c[group + "_unaligned"] += 1
                continue
            key = (0, i) if kind == "fixed" else matched[i][:2]
            if form:
                role = {True: "positive", False: "negative", None: "unclear"}[
                    gold(raw, parts, marked)[0]
                ]
                c["meso_" + role] += 1
                if key in added:
                    c["meso_added_" + role] += 1
            else:
                c["subject_" + subject] += 1
                c["subject_detected_by_base"] += key in base
                c["subject_removed"] += key in removed
        require(c["subject_removed"] <= c["inf_removed"], "subject removal")


def learned(porttinari, delaf):
    split, _ = partitions(list(corpus(porttinari)))
    train = split["train"]
    freq = training(train)
    exclude = {normalize(s["text"]) for s in train}
    require(sha(delaf) == hashes("A")["delaf.tsv"], "expected the A inventory")
    lex = inventory(delaf)
    choices = {}
    for key in freq:
        options = lex[-1].get(key)
        if options:
            selection, _ = rank(key, options, freq)
            if selection != min(options):
                choices[key] = selection
    stored = Path(__file__).resolve().parents[1] / "lemma-choices.tsv"
    lines = "".join(f"{w}\t{t}\t{l}\n" for (w, t), l in sorted(choices.items()))
    require(len(choices) == 25 and lines == stored.read_text(), "different tie policy")
    return lex, freq, exclude


def compare(observations):
    ambiguous = [r for r in observations if r["choices"] > 1 and r["candidate"]]
    result = {}
    for group, data in (("eligible", observations), ("ambiguous", ambiguous)):
        for variant in ("manual", "automatic"):
            suffix = "" if variant == "manual" else "_auto"
            paired = [
                {
                    **row,
                    "binary": row["binary" + suffix],
                    "frequency": row["frequency" + suffix],
                }
                for row in data
                if not suffix or row["aligned"]
            ]
            summary = score(paired, ["binary", "frequency"])
            gains = [r for r in paired if r["frequency"] and not r["binary"]]
            losses = [r for r in paired if r["binary"] and not r["frequency"]]
            require(
                summary["frequency"]["correct"] - summary["binary"]["correct"]
                == len(gains) - len(losses),
                "unpaired hit counts",
            )
            summary["gained"] = len(gains)
            summary["lost"] = len(losses)
            summary["lost_foi_foram"] = sum(
                r["form"] in ("foi", "foram") for r in losses
            )
            if group == "ambiguous":
                summary["net_gain_ci"] = bootstrap(paired)
            result[group + "_" + variant] = summary
    return result


def run(a):
    lex, freq, exclude = learned(a.porttinari, a.old / "delaf.tsv")
    for path in ("delaf.tsv", "nouns.tsv", "rules.json"):
        require(sha(a.models / path) == hashes("B")[path], path)
    verbs = resources(a.models)[0]
    docs = pq.read_table(a.panel / "panel.parquet").to_pylist()
    tags = read_trace(a.panel / "panel.trace")
    groups = defaultdict(list)
    tagged = {}
    audit = {g: defaultdict(Counter) for g in EXTERNAL}
    removed = Counter()
    for s, doc, actual in zip(rows(a.ud), docs, tags, strict=True):
        require(
            s["sid"] == doc["document_id"] and s["text"] == doc["text"], "alignment"
        )
        group = s["part"]
        if group not in EXTERNAL:
            continue
        rare(s, actual, verbs, audit[group])
        if normalize(s["text"]) in exclude:
            removed[group] += 1
            continue
        groups[group].append(s)
        tagged[s["sid"]] = actual
    results = {}
    for g in EXTERNAL:
        values, reasons = evaluate(groups[g], tagged, lex, freq)
        results[g] = {
            "excluded_train": removed[g],
            "n_sentences": len(groups[g]),
            "counts": reasons,
            **compare(values),
        }
    with a.output.open("x") as stream:
        json.dump({"lemma": results, "rare": audit}, stream, indent=2, sort_keys=True)
        stream.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for key in ("porttinari", "ud", "old", "models", "panel", "output"):
        parser.add_argument(key, type=Path)
    run(parser.parse_args())
