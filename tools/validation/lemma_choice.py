"""Compare, without installing, DELAF tie policies on fixed UD partitions."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import numpy as np
from porttinari import NLP, UPOS, align, corpus, partitions, read_trace

POLICIES = ("old_general", "old_class", "binary", "frequency")


def training(sentences):
    freq = defaultdict(Counter)
    for s in sentences:
        for w, parts in s["tokens"]:
            if len(parts) != 1:
                continue
            _, _, lemma, tag = parts[0][:4]
            if tag in UPOS and lemma != "_":
                freq[(w.lower(), UPOS[tag])][lemma.lower()] += 1
    return freq


def inventory(path, words=None):
    old = {}
    byclass = {}
    native = {}
    best = {}
    with path.open(encoding="utf8") as f:
        for line in f:
            w, pos, l = line.rstrip("\n").split("\t")
            if words is not None and w not in words:
                continue
            k = w, pos
            old.setdefault(w, l)
            native.setdefault(k, l)
            best[w] = min(best.get(w, l), l)
            byclass.setdefault(k, set()).add(l)
    return old, native, best, byclass


def rank(key, choices, training_counts):
    """Restrict to the same candidates. An unseen or tied key uses byte order."""
    first = min(choices)
    counts = training_counts.get(key, {})
    n = max((counts.get(x, 0) for x in choices), default=0)
    leading = [x for x in choices if counts.get(x, 0) == n]
    if n == 0:
        return first, "unseen"
    if len(leading) > 1:
        return first, "tie"
    return leading[0], "unique"


def evaluate(pages, predicted, lex, counts):
    old, native, best, candidates = lex
    scores = []
    reasons = Counter()
    for s in pages:
        tagged = predicted[s["sid"]]
        matched = align(s, tagged)
        for i, (raw, parts) in enumerate(s["tokens"]):
            if len(parts) != 1:
                reasons["multiword_tokens"] += 1
                continue
            _, _, lemma, tag = parts[0][:4]
            if tag not in UPOS or lemma == "_":
                continue
            w = raw.lower()
            gold = lemma.lower()
            p = UPOS[tag]
            key = (w, p)
            mapping = candidates.get(key)
            aligned = i in matched
            actual = NLP.get(matched[i][3]) if aligned else None
            auto = (w, actual)
            alternatives = candidates.get(auto)
            freq, branch = (
                rank(key, mapping, counts) if mapping else (best.get(w), "fallback")
            )
            r = {
                "doc": s["doc"],
                "form": w,
                "tag": p,
                "aligned": aligned,
                "tag_correct": p == actual,
                "choices": len(mapping or ()),
                "candidate": bool(mapping and gold in mapping),
                "branch": branch,
                "old_general": old.get(w) == gold,
                "old_class": native.get(key, old.get(w)) == gold,
                "binary": (min(mapping) if mapping else best.get(w)) == gold,
                "frequency": freq == gold,
                "binary_auto": (min(alternatives) if alternatives else best.get(w))
                == gold,
                "frequency_auto": (
                    rank(auto, alternatives, counts)[0] if alternatives else best.get(w)
                )
                == gold,
            }
            scores.append(r)
            reasons["total"] += 1
            if not aligned:
                reasons["unaligned"] += 1
            elif not r["tag_correct"]:
                reasons["wrong_tag_or_mapping"] += 1
            if w not in old:
                reasons["no_entry"] += 1
            elif not mapping:
                reasons["no_class"] += 1
            elif not r["candidate"]:
                reasons["no_correct_candidate"] += 1
    return scores, reasons


def ratio(x, n):
    return round(x / n, 6) if n else None


def score(rows, policies=POLICIES):
    n = len(rows)
    groups = defaultdict(list)
    for r in rows:
        groups[r["form"], r["tag"]].append(r)
    d = {"n": n, "forms": len(groups), "documents": len({r["doc"] for r in rows})}
    for policy in policies:
        hits = sum(r[policy] for r in rows)
        d[policy] = {
            "correct": hits,
            "accuracy": ratio(hits, n),
            "macro": round(mean(mean(r[policy] for r in v) for v in groups.values()), 6)
            if groups
            else None,
        }
    return d


def bootstrap(rows):
    # Paired document resampling, conditional on the available test inventory.
    docs = defaultdict(lambda: [0, 0, 0])
    for r in rows:
        v = docs[r["doc"]]
        v[0] += 1
        v[1] += r["binary"]
        v[2] += r["frequency"]
    if len(docs) < 2:
        return None
    rng = np.random.default_rng(20261227)
    values = np.array(list(docs.values()))
    n, b, f = values[rng.integers(len(values), size=(5000, len(values)))].sum(1).T
    return np.quantile((f - b) / n, [0.025, 0.975]).round(6).tolist()


def report(rows, reasons):
    amb = [r for r in rows if r["choices"] > 1]
    eligible = [r for r in amb if r["candidate"]]
    auto = [r for r in rows if r["aligned"]]

    def binary(x):
        return x["binary"]

    def freq(x):
        return x["frequency"]

    return {
        "counts": reasons,
        "global_scores": score(rows),
        "ambiguous": score(amb),
        "ambiguous_with_gold": score(eligible),
        "frequency_minus_binary_ci": bootstrap(eligible),
        "by_tag": {
            k: score([r for r in eligible if r["tag"] == k])
            for k in sorted(set(UPOS.values()))
        },
        "by_train": {
            k: score([r for r in eligible if r["branch"] == k])
            for k in ["unseen", "tie", "unique"]
        },
        "aligned": score(auto, ["binary_auto", "frequency_auto", "old_general"]),
        "aligned_ambiguous": score(
            [r for r in eligible if r["aligned"]],
            ["binary_auto", "frequency_auto", "old_general"],
        ),
        "gained": sum(freq(r) and not binary(r) for r in eligible),
        "lost": sum(binary(r) and not freq(r) for r in eligible),
        "common": [
            dict(key=k, **score([r for r in eligible if (r["form"], r["tag"]) == k]))
            for k, _ in Counter((r["form"], r["tag"]) for r in eligible).most_common(12)
        ],
    }


def main(args):
    all_sents = list(corpus(args.ud))
    parts, metadata = partitions(all_sents)
    counts = training(parts["train"])
    tagged = {
        s["sid"]: doc
        for s, doc in zip(all_sents, read_trace(args.output / "ud.trace"), strict=True)
    }
    lex = inventory(args.models / "delaf.tsv")
    overrides = {}
    for k in sorted(counts):
        options = lex[-1].get(k)
        if not options or len(options) < 2:
            continue
        chosen, reason = rank(k, options, counts)
        if chosen != min(options):
            assert reason == "unique"
            overrides[k] = chosen
    with (args.output / "lemma-choices.tsv").open("w", encoding="utf8") as f:
        for (w, p), v in overrides.items():
            print(w, p, v, sep="\t", file=f)
    evidence = {"panel": metadata, "overrides": len(overrides), "seen": len(counts)}
    for part in ("dev", "test"):
        rows, errors = evaluate(parts[part], tagged, lex, counts)
        evidence[part] = report(rows, errors)
    (args.output / "lemma.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    for item in ["ud", "models", "output"]:
        cli.add_argument(item, type=Path)
    main(cli.parse_args())
