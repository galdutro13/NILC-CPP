"""Check lexical metrics independently on fixed surface/POS sequences.

This isolates the calculation from text cleanup, tagging and the index. It
does not validate the original lexica or claim human annotation accuracy.
Keep every per-document row in the private experiment directory.
"""

import argparse
import json
from collections import Counter, defaultdict
from itertools import groupby
from math import fsum
from pathlib import Path

import numpy as np
from boundaries import sha
from collect import model_hashes
from impact import write
from language import CONTENT, NOUNS
from panel import draw, inventory, native, parts, require
from porttinari import read_trace

PERSONS = {
    "first": {"eu", "nós"},
    "second": {"tu", "vós", "você", "vocês"},
    "third": {"ele", "ela", "eles", "elas"},
}
ABSTRACT = ("mento", "ção", "agem", "ura", "são", "ncia", "dela", "ria")
CONTEXT = {
    "V": "V",
    "VAUX": "V",
    "PCP": "V",
    "N": "N",
    "NPROP": "N+Pr",
    "ADJ": "A",
    "ADV": "ADV",
    "PREP+ADV": "ADV",
}
SENSES = {
    "verbs": ("V", "Verbo", {"V"}),
    "nouns": ("N", "Substantivo", NOUNS),
    "adjectives": ("A", "Adjetivo", {"ADJ"}),
    "adverbs": ("ADV", "Advérbio", {"ADV", "PREP+ADV"}),
}
FIELDS = ("concretude", "imageabilidade", "familiaridade", "idade_aquisicao")
RANGES = ("1_25", "25_4", "4_55", "55_7")


def ratio(a, b):
    return a / b if b else 0.0


def avg(values):
    return ratio(fsum(values), len(values))


def records(path):
    with path.open() as f:
        for line in f:
            if not line.startswith("#nilc-"):
                yield line.rstrip("\n").split("\t")


def lemmas(path, choices):
    """Re-derive the winners from the full inventory before reading any flags."""
    preferred = {}
    fallback = {}
    changes = {}
    for form, lines in groupby(records(path), lambda row: row[0]):
        options = defaultdict(list)
        flags = []
        for _, pos, lemma, chosen in lines:
            options[pos].append(lemma)
            flags.append((pos, lemma, chosen))
        require(form not in fallback, "non-contiguous DELAF runs")
        fallback[form] = min(l for values in options.values() for l in values)
        for pos, alternatives in options.items():
            key = form, pos
            binary = min(alternatives)
            winner = choices.get(key, binary)
            require(winner in alternatives, "unavailable preference")
            preferred[key] = winner
            if binary != winner:
                changes[key] = winner
        for pos, lemma, chosen in flags:
            require(
                chosen == str(int(preferred[form, pos] == lemma)), "wrong preference"
            )
    require(changes == choices, "unobserved preference")
    return preferred, fallback


def lexicon(words):
    """Two sets per polarity, tested by enumerating the word's own prefixes."""
    suffix = r"[^\W\d_]*"
    result = (set(), set())
    for pattern in words:
        stem = pattern.removesuffix(suffix).replace(r"\-", "-").lower()
        require(stem and "\\" not in stem, "unexpected LIWC pattern")
        result[pattern.endswith(suffix)].add(stem)
    return result


def affect(sets, word):
    exact, prefix = sets
    if word in exact or word in prefix:
        return True
    for i in range(len(word) - 1, 0, -1):
        if not word[i].isalpha():
            return False
        if word[:i] in prefix:
            return True
    return False


def load(path):
    data = json.loads((path / "patterns.json").read_text())
    preferences = Path(__file__).parents[1] / "lemma-choices.tsv"
    choices = {(w, p): l for w, p, l in records(preferences)}
    require(len(choices) == 25, "changed preferences")
    selected, default = lemmas(path / "delaf.tsv", choices)
    return {
        "choices": choices,
        "selected": selected,
        "default": default,
        "positive": lexicon(data["positive"]),
        "negative": lexicon(data["negative"]),
        "simple": set(data["simple"]),
        "psy": {w: tuple(map(float, x)) for w, *x in records(path / "psy.tsv")},
        "tep": {(w, p): int(n) for w, p, n in records(path / "tep.tsv")},
        "hyp": {w: int(n) for w, n in records(path / "hyp.tsv")},
        "freq": {w: int(n) for w, n in records(path / "freq.tsv")},
        "brwac": {w: float(n) for w, n in records(path / "brwac.tsv")},
        "phrases": {
            group: {tuple(x.lower().lstrip("\ufeff").split()) for x in data[group]}
            for group in ("easy", "hard")
        },
        "rules": {
            k: data["patterns"][k] for k in ("logic_operators", "negation_ratio")
        },
    }


def matches(pattern, sentence):
    return len(pattern) == len(sentence) and all(
        w == token
        and (pos == "NO_POS" or tag in (pos if isinstance(pos, list) else [pos]))
        for (w, pos), (token, tag) in zip(pattern, sentence, strict=True)
    )


def phrases(doc, model):
    """Test complete windows of each possible length before the POS predicates."""
    lengths = defaultdict(set)
    for group, phrases in model["phrases"].items():
        for pattern in phrases:
            lengths[len(pattern)].add(group)
    types = defaultdict(list)
    for name, expressions in model["rules"].items():
        for pattern in expressions:
            types[pattern[0][0]].append((name, pattern))
    hits = Counter()
    for sent in doc:
        tokens = [(raw.lower(), tag) for raw, tag in sent]
        words = tuple(w for w, t in tokens if t != "PU")
        for n, groups in lengths.items():
            for i in range(len(words) - n + 1):
                span = words[i : i + n]
                for group in groups:
                    if span in model["phrases"][group]:
                        hits[group + "_conjunctions_ratio"] += 1
        for i, (w, _) in enumerate(tokens):
            for name, pattern in types.get(w, ()):
                if matches(pattern, tokens[i : i + len(pattern)]):
                    hits[name] += 1
    return hits


def scores(values):
    """Clip once. Count non-overlapping intervals with NumPy's histogram."""
    data = np.array(values, dtype=float).reshape(-1, 4)
    clipped = np.clip(data, 1.0, 7.0)
    result = {}
    for label, numbers in zip(FIELDS, clipped.T, strict=True):
        # Match R's scalar type until the publication step in tally().
        # np.nan_to_num(float(...)) returns np.float64, unlike a band ratio.
        result[label + "_mean"] = numbers.mean() if len(numbers) else 0
        result[label + "_std"] = numbers.std() if len(numbers) else 0
        counts = np.histogram(numbers, bins=[1.0, 2.5, 4.0, 5.5, 7.0])[0]
        require(sum(counts) == len(numbers), "missing psycholinguistic score")
        for suffix, n in zip(RANGES, counts, strict=True):
            result[f"{label}_{suffix}_ratio"] = ratio(int(n), len(numbers))
    return result, int((clipped != data).sum())


def tally(doc, model):
    lookup = model["selected"].get
    default = model["default"].get
    stats = Counter()
    simple = model["simple"]
    psy = []
    counts = {k: [] for k in (*SENSES, "content_words")}
    h = []
    current = {name: [] for name in ("cw_freq", "cw_freq_brwac", "freq_brwac")}
    minima = {name: [] for name in current}
    persons = Counter()
    for sent in doc:
        start = {key: len(v) for key, v in current.items()}
        for raw, t in sent:
            if t == "PU":
                continue
            stats["words"] += 1
            w = raw.lower()
            for polarity in ("positive", "negative"):
                stats[polarity] += affect(model[polarity], w)
            if w in PERSONS["second"] or w in PERSONS["first"] or w in PERSONS["third"]:
                persons[w] += 1
            br = model["brwac"].get(f"{w}_{t.lower()}", 0.0)
            current["freq_brwac"].append(br)
            key = w, CONTEXT.get(t)
            stem = lookup(key, default(w))
            known = w in simple or raw in simple
            known_stem = stem in simple
            stats["familiar"] += known or known_stem
            stats["form_only"] += known and not known_stem
            stats["case_sensitive"] += raw in simple and w not in simple
            stats["preferred"] += key in model["choices"]
            if t not in CONTENT:
                continue
            stats["content"] += 1
            current["cw_freq"].append(model["freq"].get(w, 0))
            current["cw_freq_brwac"].append(br)
            if t in NOUNS and w.endswith(ABSTRACT):
                stats["abstract"] += 1
            stats["simple"] += known_stem or (known and w == stem)
            if t in ("V", "PCP") and w in model["hyp"]:
                h.append(model["hyp"][w])
            for name, (p, c, tags) in SENSES.items():
                if t in tags:
                    lemma = lookup((w, p), default(w))
                    n = model["tep"].get((lemma, c), 0)
                    counts[name].append(n)
                    if n:
                        counts["content_words"].append(n)
            lemma = lookup((w, "A" if t == "ADJ" else t), default(w))
            if lemma in model["psy"]:
                psy.append(model["psy"][lemma])
        for name, values in current.items():
            batch = values[start[name] :]
            if batch:
                minima[name].append(min(batch))
    result, clipped = scores(psy)
    total = stats["words"]
    stats.update(
        predictions=len(psy) * 4,
        outside_scale=clipped,
        verbs_with_hypernyms=len(h),
        eligible_tep=sum(len(counts[k]) for k in SENSES),
        covered_tep=len(counts["content_words"]),
    )
    hits = phrases(doc, model)
    rare = 100 * ratio(total - stats["familiar"], total)
    result.update(
        words=total,
        sentences=len(doc),
        positive_words=ratio(stats["positive"], total),
        negative_words=ratio(stats["negative"], total),
        dalechall_adapted=0.1579 * rare
        + 0.0496 * ratio(total, len(doc))
        + (3.6365 if rare > 5 else 0.0),
        simple_word_ratio=ratio(stats["simple"], stats["content"]),
        abstract_nouns_ratio=ratio(stats["abstract"], total),
        hypernyms_verbs=avg(h),
    )
    for name in (
        "logic_operators",
        "negation_ratio",
        "easy_conjunctions_ratio",
        "hard_conjunctions_ratio",
    ):
        result[name] = ratio(hits[name], total)
    for label, forms in PERSONS.items():
        result[label + "_person_pronouns"] = ratio(
            sum(persons[f] for f in forms), persons.total()
        )
    for k, v in counts.items():
        result[k + "_ambiguity"] = avg(v)
    for k, v in current.items():
        result[k] = avg(v)
        result["min_" + k] = avg(minima[k])
    return {k: float(round(v, 5)) for k, v in result.items()}, stats


def verify(root, models, out):
    out.mkdir(parents=True, exist_ok=False)
    meta = draw(root / "data")
    base, _, _ = native(root, meta)
    require(model_hashes(models) == inventory("B"), "model identity")
    resources = load(models)
    trace_seals = json.loads((root / "analysis/language/receipt.json").read_text())
    observations = []
    columns = None
    bad = []
    for label, group in parts(meta):
        path = root / "analysis/counters" / (label + ".trace")
        require(sha(path) == trace_seals[label]["trace"], "trace identity")
        for row, doc in zip(group, read_trace(path), strict=True):
            uid = row["uid"]
            values, stats = tally(doc, resources)
            if columns is None:
                columns = sorted(values)
            require(columns == sorted(values), "incomplete lexical panel")
            for name, x in values.items():
                y = base["B"][uid][name]
                if x != y:
                    bad.append({"uid": uid, "metric": name, "recount": x, "B": y})
            observations.append(dict(uid=uid, **stats))
        print(label, len(observations), len(columns), len(bad), flush=True)
    require(model_hashes(models) == inventory("B"), "models changed")
    keys = sorted({k for row in observations for k in row} - {"uid"})
    summary = {
        "metrics": columns,
        "n": len(meta),
        "tested": len(columns) * len(meta),
        "mismatches": len(bad),
        "counts": {k: sum(row.get(k, 0) for row in observations) for k in keys},
        "documents": {k: sum(row.get(k, 0) > 0 for row in observations) for k in keys},
    }
    write(out / "tokens.csv", observations)
    for name, data in (("differences", bad), ("summary", summary)):
        with (out / (name + ".json")).open("x") as f:
            json.dump(data, f, indent=2, sort_keys=True)
    require(not bad, "unexplained independent recounts")
    return summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "models", "output"):
        cli.add_argument(key, type=Path)
    args = cli.parse_args()
    verify(args.root, args.models, args.output)
