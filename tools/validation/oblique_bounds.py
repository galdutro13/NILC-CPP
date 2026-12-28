"""Paired sensitivity to the interpretation of 'se' expletives (#17).

Hold the observed automatic detections fixed. Both systems receive the same
latent binary label per expletive. This is not a change to the metric or to
the primary annotation protocol.
"""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import extra_ud
import oblique_transfer as transfer
import porttinari
import pyarrow as pa
import pyarrow.parquet as pq
from impact import write
from panel import inventory, require, sha
from pronouns import evaluate, gold, oblique, resources


def panels(a):
    groups = defaultdict(list)
    groups["Porttinari"] = porttinari.partitions(list(porttinari.corpus(a.porttinari)))[
        0
    ]["test"]
    for s in transfer.rows(a.ud):
        if s["part"] not in ("PUD", "GSD"):
            groups[s["part"]].append(s)
    for s in transfer.rows(a.extra, extra_ud.DIGESTS):
        if s["part"] == "CINTIL":
            s["tokens"], _, _ = extra_ud.cintil_rows(s["tokens"])
        groups[s["part"]].append(s)
    require(
        len(groups) == 9 and len(groups["Porttinari"]) == 1683, "unexpected UD groups"
    )
    return groups


def frame(groups):
    items = [s for group in groups.values() for s in group]
    ids = [s["sid"] for s in items]
    require(len(ids) == len(set(ids)), "duplicate input ID")
    return pa.table({"document_id": ids, "text": [s["text"] for s in items]})


def seal(a):
    models = inventory("B")
    require(all(sha(a.models / k) == v for k, v in models.items()), "model changed")
    names = ["panel.parquet", "panel.trace", *(s + ".parquet" for s in transfer.MODES)]
    return {"cli": sha(a.exe), "files": {k: sha(a.out / k) for k in names}}


def prepare(a):
    a.out.mkdir(exist_ok=False)
    inputs = frame(panels(a))
    source = a.out / "panel.parquet"
    pq.write_table(inputs, source)
    porttinari.trace(a.exe, a.models, source, a.out / "panel.trace")
    extra_ud.extract(a)
    with (a.out / "seal.json").open("x") as f:
        json.dump(seal(a), f, indent=2)


def interval(base, variant, cells, measure):
    """Sharp bounds on variant minus reference over all joint label vectors."""
    known = base["tp"] + base["fn"]
    require(known == variant["tp"] + variant["fn"] > 0, "different positive sets")
    n = sum(cells.values())
    p0 = base["tp"] + base["fp"] + cells[1, 0] + cells[1, 1]
    p1 = variant["tp"] + variant["fp"] + cells[0, 1] + cells[1, 1]
    require(
        p0 > 0 and p1 > 0 and measure in ("precision", "recall", "f1"),
        "undefined score",
    )
    low, high = 1.0, -1.0
    for count in range(n + 1):
        actual = known + count
        d0, d1, scale = {
            "precision": (p0, p1, 1),
            "recall": (actual, actual, 1),
            "f1": (p0 + actual, p1 + actual, 2),
        }[measure]
        # For fixed count both denominators are constant. Compare changes
        # using a common integer denominator, then select the count smallest
        # (or largest) contributions, respecting the four cell capacities.
        terms = sorted((y * d0 - x * d1, freq) for (x, y), freq in cells.items())
        for upper in (False, True):
            left = count
            num = variant["tp"] * d0 - base["tp"] * d1
            for weight, size in reversed(terms) if upper else terms:
                take = min(left, size)
                num += weight * take
                left -= take
            value = scale * num / (d0 * d1)
            if upper:
                high = max(high, value)
            else:
                low = min(low, value)
    return low, high


def paired(group, tags, verbs):
    counts = {key: Counter() for key in transfer.MODES[1:]}
    for s in group:
        doc = tags[s["sid"]]
        alignment = porttinari.align(s, doc)
        words = s["tokens"]
        marked = {p[6] for _, parts in words for p in parts if p[7] == "case"}
        at = [
            alignment[i][:2]
            for i, (raw, parts) in enumerate(words)
            if i in alignment and gold(raw, parts, marked)[2].endswith("_se_expl")
        ]
        if not at:
            continue
        predictions = {key: oblique(doc, verbs, key)[0] for key in transfer.MODES}
        for key, cells in counts.items():
            for i in at:
                cells[bool(predictions["reference"][i]), bool(predictions[key][i])] += 1
    return counts


def contrast(name, group, tags, verbs):
    modes = {m: evaluate(group, tags, verbs, m, False) for m in transfer.MODES}
    ref = modes["reference"]
    for mode, cells in paired(group, tags, verbs).items():
        var = modes[mode]
        for side, x in enumerate((ref, var)):
            require(
                sum(cells.values()) == x["coverage"].get("se_expl", 0),
                "unpaired expletive",
            )
            require(
                sum(n for pair, n in cells.items() if pair[side])
                == x["coverage"].get("se_expl_detected", 0),
                "detections",
            )
        for measure in ("precision", "recall", "f1"):
            lo, hi = interval(ref["all"], var["all"], cells, measure)
            all_neg = var["se_as_negative"][measure] - ref["se_as_negative"][measure]
            all_pos = var["se_as_positive"][measure] - ref["se_as_positive"][measure]
            require(
                all(lo - 1e-14 <= value <= hi + 1e-14 for value in (all_neg, all_pos)),
                "scenario outside bounds",
            )
            yield {
                "panel": name,
                "variant": mode,
                "measure": measure,
                "sentences": len(group),
                "neither": cells[0, 0],
                "reference_only": cells[1, 0],
                "variant_only": cells[0, 1],
                "both": cells[1, 1],
                **{
                    prefix + "_" + kind: info["all"][kind]
                    for prefix, info in (("reference", ref), ("variant", var))
                    for kind in ("tp", "fp", "fn")
                },
                "reference": ref["all"][measure],
                "variant_score": var["all"][measure],
                "delta": var["all"][measure] - ref["all"][measure],
                "negative_delta": all_neg,
                "positive_delta": all_pos,
                "lower_delta": lo,
                "upper_delta": hi,
            }


def analyze(a):
    require(seal(a) == json.loads((a.out / "seal.json").read_text()), "changed outputs")
    groups = panels(a)
    expected = frame(groups)
    require(
        expected.equals(pq.read_table(a.out / "panel.parquet")),
        "document or order changed",
    )
    tags = dict(
        zip(
            expected["document_id"].to_pylist(),
            porttinari.read_trace(a.out / "panel.trace"),
            strict=True,
        )
    )
    verbs, _, _ = resources(a.models)
    print(extra_ud.compare(a, groups, tags, verbs), flush=True)
    result = []
    for name, group in groups.items():
        result.extend(contrast(name, group, tags, verbs))
        print(name, len(group), flush=True)
    write(a.out / "bounds.csv", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("porttinari", "ud", "extra", "models", "exe", "out"):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("--analyze-only", action="store_true")
    args = parser.parse_args()
    if not args.analyze_only:
        prepare(args)
    analyze(args)
