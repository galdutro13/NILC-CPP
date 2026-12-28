"""Check sensitivity of the #19 filter to all completions of ambiguous UD labels.

This post-hoc calculation does not label any new token, alter the filter
or change the original evaluation. Use an empty private directory for the
tagger trace. Only the returned aggregate summary may be published.
"""

import argparse
import json
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

import pyarrow.parquet as pq
from oblique_transfer import prepare, rows
from panel import require, sha
from porttinari import align, read_trace
from pronouns import NOUNS, fixed_tag, resources, uses

FIELDS = ("tp", "fp", "fn", "tn", "kept", "removed")


def rates(tp, fp, fn):
    return {
        name: Fraction(num, den) if den else None
        for name, num, den in (
            ("precision", tp, tp + fp),
            ("recall", tp, tp + fn),
            ("f1", 2 * tp, 2 * tp + fp + fn),
        )
    }


def scenarios(count):
    require(
        count.keys() == set(FIELDS)
        and all(type(v) is int and v >= 0 for v in count.values()),
        "invalid classification",
    )
    tp, fp, fn, tn, kept, removed = (count[k] for k in FIELDS)
    for x in range(kept + 1):
        for y in range(removed + 1):
            left = rates(tp + fn + x + y, fp + tn + kept + removed - x - y, 0)
            right = rates(tp + x, fp + kept - x, fn + y)
            yield {
                k: None if None in (left[k], right[k]) else right[k] - left[k]
                for k in left
            }


def bounds(count):
    values = list(scenarios(count))
    record = {"data": dict(count), "classes": len(values)}
    for name in ("precision", "recall", "f1"):
        diffs = [v[name] for v in values if v[name] is not None]
        record[name] = {
            "min": float(min(diffs)) if diffs else None,
            "max": float(max(diffs)) if diffs else None,
            "undefined": len(values) - len(diffs),
        }
    return record


def predictions(group, tags, forms, fixed):
    # Recover the total number retained without consulting the reference
    # relation. Subtract the adjudicable counts in the published experiment.
    result = Counter()
    for sentence in group:
        words = sentence["tokens"]
        actual = tags[sentence["sid"]]
        match = align(sentence, actual)
        for i in range(1, len(words)):
            if (words[i - 1][0] + " " + words[i][0]).lower() not in forms:
                continue
            j, k = match[i][:2]
            require(tuple(match[i - 1][:2]) == (j, k - 1), "alignment changed")
            if fixed:
                nxt = fixed_tag(words[i + 1][1]) if i + 1 < len(words) else ""
            else:
                nxt = actual[j][k + 1][1] if k + 1 < len(actual[j]) else ""
            result["removed" if nxt in NOUNS else "kept"] += 1
    return result


def classify(group, tags, forms, fixed, original):
    require(uses(group, tags, forms, fixed) == original, "original counts changed")
    base = original["filter"]
    total = predictions(group, tags, forms, fixed)
    c = Counter({k: base[k] for k in FIELDS[:4]})
    c["kept"] = total["kept"] - c["tp"] - c["fp"]
    c["removed"] = total["removed"] - c["tn"] - c["fn"]
    require(
        sum(c.values()) == original["counts"]["pairs"]
        and c["kept"] + c["removed"] == original["counts"]["uncertain"]
        and c["tp"] + c["fn"] == original["literal"]["tp"]
        and c["fp"] + c["tn"] == original["literal"]["fp"],
        "coverage changed",
    )
    return c


def main(a):
    if not a.replay:
        prepare(a)
    panel = list(rows(a.ud))
    source = pq.read_table(a.out / "panel.parquet").to_pydict()
    tags = {}
    groups = defaultdict(list)
    for sentence, sid, text, trace in zip(
        panel,
        source["document_id"],
        source["text"],
        read_trace(a.out / "panel.trace"),
        strict=True,
    ):
        require(
            sentence["sid"] == sid and sentence["text"] == text and sid not in tags,
            "wrong trace input",
        )
        tags[sid] = trace
        groups[sentence["part"]].append(sentence)
    previous = json.loads(a.original.read_text())
    require(len(panel) == 31323 and groups.keys() == previous.keys(), "panel changed")
    _, _, forms = resources(a.models)
    result = {
        "input": sha(a.out / "panel.parquet"),
        "trace": sha(a.out / "panel.trace"),
        "previous": sha(a.original),
    }
    for key in ("automatic", "fixed"):
        matrix = {}
        for part, group in groups.items():
            matrix[part] = classify(
                group, tags, forms, key == "fixed", previous[part][key]
            )
        for label, subset in (
            ("total", sorted(groups)),
            ("br", ["Bosque.CF", "PetroGold"]),
        ):
            matrix[label] = Counter(
                {k: sum(matrix[part][k] for part in subset) for k in FIELDS}
            )
        result[key] = {label: bounds(c) for label, c in matrix.items()}
        print(key, result[key]["total"], flush=True)
    with a.output.open("x") as file:
        json.dump(result, file, indent=2, sort_keys=True, allow_nan=False)
        file.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("ud", "models", "exe", "out", "original", "output"):
        parser.add_argument(arg, type=Path)
    parser.add_argument(
        "--replay", action="store_true", help="read an existing private trace"
    )
    main(parser.parse_args())
