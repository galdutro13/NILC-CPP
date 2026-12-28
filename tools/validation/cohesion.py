"""Cross-check word-pair overlap by counting collisions, without enumerating all pairs.

This is an independent calculation on fixed POS, not an oracle response.
"""

import argparse
import json
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq
from boundaries import sha
from language import CONTENT, NOUNS
from lexical_check import CONTEXT, lemmas, ratio, records
from panel import diagnostic_inventory, draw, inventory, native, parts, require
from porttinari import read_trace


def pairs(n):
    return n * (n - 1) // 2


def overlap(sentences):
    """All equal pairs, subtracting those inside the same sentence.

    Multiplicity is essential. Adjacent pairs use the dot product of the
    count vectors and include empty sentences in the denominator.
    """
    global_counts = Counter()
    previous = Counter()
    n = same_sentence = adjacent = 0
    for sentence in sentences:
        row = Counter(sentence)
        n += 1
        same_sentence += sum(pairs(value) for value in row.values())
        global_counts.update(row)
        adjacent += sum(v * previous[w] for w, v in row.items())
        previous = row
    total = sum(pairs(v) for v in global_counts.values()) - same_sentence
    return round(ratio(total, pairs(n)), 5), round(
        ratio(adjacent, n - 1) if n > 1 else 0.0, 5
    )


def projection(doc, mode, mapping):
    selected, default = mapping
    for sentence in doc:
        terms = []
        for token, tag in sentence:
            if mode == "arg":
                if tag in NOUNS or ("PRO" in tag and tag not in NOUNS):
                    terms.append(token.lower())
            elif tag in CONTENT:
                w = token.lower()
                if mode == "stem":
                    w = selected.get((w, CONTEXT.get(tag)), default.get(w, w))
                terms.append(w.lower())
        yield terms


def run(root, models, destination):
    meta = draw(root / "data")
    scores, _, _ = native(root, meta)
    hashes = inventory("B")
    target = models / "delaf.tsv"
    require(sha(target) == hashes["delaf.tsv"], "lemma table")
    preferences = Path(__file__).parents[1] / "lemma-choices.tsv"
    trained = {(w, p): l for w, p, l in records(preferences)}
    mapping = lemmas(target, trained)
    alt = {}
    for form, pos, lemma, _ in records(target):
        if (form, pos) in trained:
            alt[form, pos] = min(alt.get((form, pos), lemma), lemma)
    require(set(alt) == set(trained), "missing binary alternative")
    check = {}
    for label, group in parts(meta):
        base = root / "analysis/counters" / label
        report = json.loads(base.with_suffix(".json").read_text())
        table = base.with_suffix(".parquet")
        trace = base.with_suffix(".trace")
        require(
            sha(trace) == report["trace"]
            and sha(table) == report["out"]
            and report["models"] == diagnostic_inventory("counters")
            and report["input"] == sha(root / "data" / (label + ".parquet")),
            "counterfactual",
        )
        actual = pq.read_table(
            table, columns=["document_id", "stem_ovl", "adj_stem_ovl"]
        ).to_pylist()
        for rows, doc, c in zip(group, read_trace(trace), actual, strict=True):
            uid = rows["uid"]
            require(uid == c["document_id"], "order")
            b = scores["B"][uid]
            for kind in ("arg", "cw", "stem"):
                total, adj = overlap(projection(doc, kind, mapping))
                values = {"adj_" + kind + "_ovl": adj}
                if kind != "cw":
                    values[kind + "_ovl"] = total
                for k, v in values.items():
                    require(
                        v == b[k], f"recount differs from candidate in {label}, {k}"
                    )
                    check[k] = check.get(k, 0) + 1
            # Only preferred (form, POS) entries differ from the binary selection.
            selected, default = mapping
            selected.update(alt)
            total, adj = overlap(projection(doc, "stem", (selected, default)))
            selected.update(trained)
            require(
                total == c["stem_ovl"] and adj == c["adj_stem_ovl"], "binary policy"
            )
            for k in ("stem_ovl", "adj_stem_ovl"):
                check["binary_" + k] = check.get("binary_" + k, 0) + 1
        print(label, check, flush=True)
    require(
        sha(target) == hashes["delaf.tsv"]
        and len(check) == 7
        and set(check.values()) == {len(meta)},
        "coverage",
    )
    with destination.open("x") as stream:
        json.dump(check, stream, sort_keys=True, indent=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ("root", "models", "destination"):
        parser.add_argument(k, type=Path)
    options = parser.parse_args()
    run(options.root, options.models, options.destination)
