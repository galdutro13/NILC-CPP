"""Compare local rules on fixed annotations. See docs/PRONOMES.md."""

import argparse
import json
import statistics
import time
from collections import Counter, defaultdict
from pathlib import Path

from porttinari import align, corpus, partitions, read_trace

FREE = {
    "me",
    "te",
    "o",
    "a",
    "nos",
    "vos",
    "os",
    "as",
    "lhe",
    "lhes",
    "mim",
    "ti",
    "si",
    "se",
    "comigo",
    "contigo",
    "consigo",
    "conosco",
    "convosco",
}
PREP = {"ela", "ele", "elas", "eles", "nós", "vós"}
BOUND = {
    "me",
    "te",
    "o",
    "a",
    "os",
    "as",
    "no",
    "na",
    "nos",
    "nas",
    "lo",
    "la",
    "los",
    "las",
    "lhe",
    "lhes",
    "se",
    "vos",
}
PERSONAL = FREE | PREP | BOUND | {"eu", "tu", "você", "vocês"}
A_ATONIC = {"me", "te", "o", "a", "nos", "vos", "os", "as", "lhe", "lhes"}
A_ENDINGS = tuple("-" + x for x in BOUND - {"se"})
VERBAL = {"V", "VAUX", "PCP"}
ENDING = {"ei", "ás", "á", "emos", "eis", "ão", "ia", "ias", "íamos", "íeis", "iam"}
VARIANTS = ("old", "reference", "inf", "meso", "no_se", "inf+meso", "inf+meso+no_se")
DESIGNS = ("old", "degree", "M_all", "M_filter", "MF_all", "MF_filter")
NOUNS = {"N", "NPROP"}


def pronoun(tag):
    return "PRO" in tag and tag != "NPROP"


def den_ud(token):
    return token[3] == "PRON" or (token[3] == "DET" and "PronType=Art" not in token[5])


def personal(token):
    return (
        token[3] == "PRON"
        and token[1].lower() in PERSONAL
        and "PronType=Prs" in token[5]
        and "Poss=Yes" not in token[5]
    )


def fixed_tag(parts):
    """Map UPOS and features without using the dependency relation."""
    head = parts[0]
    if head[3] == "ADP" and len(parts) > 1 and personal(parts[-1]):
        return "PREP+PROPESS"
    if personal(head):
        return "PROPESS"
    if den_ud(head):
        return "PROSUB"
    return {
        "VERB": "V",
        "AUX": "VAUX",
        "PUNCT": "PU",
        "ADP": "PREP",
        "NOUN": "N",
        "PROPN": "NPROP",
    }.get(head[3], head[3])


def gold(ud, parts, marked):
    pron = [p for p in parts if personal(p)]
    count = sum(den_ud(p) for p in parts)
    word = ud.lower()
    if len(pron) > 1:
        return None, count, "multiple"
    if not pron:
        return False, count, "homograph" if word in PERSONAL or "-" in word else "other"
    p = pron[0]
    rel = p[7].split(":")[0]
    kind = "bound" if "-" in word else "contracted" if len(parts) > 1 else "free"
    if p[1].lower() == "se":
        kind += "_se"
    if rel == "nsubj":
        return False, count, kind + "_subject"
    if rel == "expl":
        return None, count, kind + "_expl"
    if rel in ("obj", "iobj", "obl") or (
        rel == "nmod" and (p[0] in marked or len(parts) > 1)
    ):
        return True, count, kind
    return None, count, kind + "_unclear"


def oblique(doc, verbs, variant):
    found, total = Counter(), Counter()
    old = variant == "old"
    prev = None
    for j, sent in enumerate(doc):
        for i, (raw, tag) in enumerate(sent):
            k = j, i
            if tag == "PU":
                continue
            if pronoun(tag):
                total[k] += 1
            if old:
                if prev:
                    at, w, label = prev
                    if w.endswith(A_ENDINGS) or (
                        w in A_ATONIC and tag == "V" and not raw.endswith("r")
                    ):
                        found[at] += 1
                    elif w not in A_ATONIC and label == "PREP" and tag == "PROPESS":
                        found[k] += 1
                prev = k, raw, tag
                continue
            word = raw.lower()
            if pronoun(tag):
                if tag != "PROPESS":
                    continue
                if word in FREE:
                    clitic = word
                elif word in PREP and i and sent[i - 1][1] == "PREP":
                    if (
                        "inf" in variant
                        and sent[i - 1][0].lower() == "de"
                        and i + 1 < len(sent)
                        and sent[i + 1][1] == "V"
                        and sent[i + 1][0]
                        .lower()
                        .endswith(("r", "res", "rmos", "rdes", "rem"))
                    ):
                        continue
                    clitic = word
                else:
                    continue
            elif "-" in word:
                base, _, clitic = word.rpartition("-")
                if "meso" in variant and clitic in ENDING and "-" in base:
                    base, _, clitic = base.rpartition("-")
                if not (base and clitic in BOUND and (tag in VERBAL or base in verbs)):
                    continue
                total[k] += 1
            else:
                continue
            if clitic != "se" or "no_se" not in variant:
                found[k] += 1
    if not old:
        assert found <= total
    return found, total


def ratio(n, d):
    return n / d if d else 0.0


def point(predicted, truth, bucket):
    if predicted and truth:
        bucket["tp"] += 1
    elif predicted:
        bucket["fp"] += 1
    elif truth:
        bucket["fn"] += 1
    else:
        bucket["tn"] += 1


def scores(bucket):
    a, b, c = (bucket[k] for k in ("tp", "fp", "fn"))

    def div(n, d):
        return n / d if d else None

    return {k: bucket[k] for k in ("tp", "fp", "fn", "tn")} | {
        "precision": div(a, a + b),
        "recall": div(a, a + c),
        "f1": div(2 * a, 2 * a + b + c),
    }


def evaluate(panel, tracemap, verbs, variant, fixed):
    stats = defaultdict(Counter)
    groups = defaultdict(Counter)
    coverage = Counter()
    for s in panel:
        source = s["tokens"]
        tagged = tracemap[s["sid"]]
        aligned = align(s, tagged)
        if fixed:
            tagged = [[(w, fixed_tag(ps)) for w, ps in source]]
        found, total = oblique(tagged, verbs, variant)
        marked = {p[6] for _, parts in source for p in parts if p[7] == "case"}
        valid = set()
        for i, (word, parts) in enumerate(source):
            value, den, kind = gold(word, parts, marked)
            coverage["tokens"] += 1
            coverage["ud_pronouns"] += den
            if i not in aligned:
                coverage["unaligned"] += 1
                coverage["unaligned_pronouns"] += den
                if value:
                    coverage["unaligned_positive"] += 1
                continue
            k = (0, i) if fixed else aligned[i][:2]
            match = bool(found[k])
            if kind.endswith("_se_expl"):
                point(match, True, stats["se_as_positive"])
                point(match, False, stats["se_as_negative"])
                coverage["se_expl"] += 1
                coverage["se_expl_detected"] += match
            if value is None:
                coverage["uncertain"] += 1
                coverage["uncertain_pronouns"] += den
                continue
            valid.add(k)
            for b in ("all", "se_as_positive", "se_as_negative", kind):
                point(match, value, stats[b])
            g = groups[s["doc"]]
            g["num"] += found[k]
            g["den"] += total[k]
            g["gold_num"] += int(value)
            g["gold_den"] += den
        coverage["excluded_predictions"] += sum(
            v for k, v in found.items() if k not in valid
        )
    result = {k: scores(v) for k, v in stats.items()}
    for key, nonempty in (("all_docs", False), ("with_ud", True)):
        rows = [g for g in groups.values() if not nonempty or g["gold_den"]]
        errors = [
            abs(ratio(g["num"], g["den"]) - ratio(g["gold_num"], g["gold_den"]))
            for g in rows
        ]
        result[key] = {
            "n": len(rows),
            "mae": statistics.fmean(errors) if rows else None,
            "different": sum(x != 0 for x in errors),
            "out_of_range": sum(ratio(g["num"], g["den"]) > 1 for g in rows),
            "counts": dict(sum(rows, Counter())),
        }
    result["coverage"] = dict(coverage)
    return result


def uses(panel, tracemap, forms, fixed):
    stats = defaultdict(Counter)
    counts = Counter()
    errors = Counter()
    for s in panel:
        actual = tracemap[s["sid"]]
        aligned = align(s, actual)
        tokens = s["tokens"]
        byid = {p[0]: p for _, parts in tokens for p in parts}
        for i in range(1, len(tokens)):
            pair = (tokens[i - 1][0] + " " + tokens[i][0]).lower()
            if pair not in forms:
                continue
            counts["pairs"] += 1
            if (
                i - 1 not in aligned
                or i not in aligned
                or aligned[i - 1][0] != aligned[i][0]
                or aligned[i - 1][1] + 1 != aligned[i][1]
            ):
                counts["unaligned"] += 1
                continue
            head = tokens[i][1][0]
            governor = byid.get(head[6])
            rel = head[7].split(":")[0]
            if governor and rel in ("amod", "det") and governor[3] in ("NOUN", "PROPN"):
                truth = False
            elif head[3] == "PRON" and rel in ("nsubj", "obj", "iobj", "obl"):
                truth = True
            else:
                counts["uncertain"] += 1
                continue
            ud_next = fixed_tag(tokens[i + 1][1]) if i + 1 < len(tokens) else ""
            nxt = ud_next
            if not fixed:
                j, k = aligned[i][:2]
                nxt = actual[j][k + 1][1] if k + 1 < len(actual[j]) else ""
            point(True, truth, stats["literal"])
            point(nxt not in NOUNS, truth, stats["filtered"])
            if (nxt not in NOUNS) != truth:
                kind = "fn" if truth else "fp"
                errors[f"{kind}/{ud_next or 'end'}/{nxt or 'end'}"] += 1
    return {
        "counts": dict(counts),
        "literal": scores(stats["literal"]),
        "filter": scores(stats["filtered"]),
        "filter_errors_next_ud_and_used": dict(sorted(errors.items())),
    }


def demonstrate(doc, nouns, forms, variant):
    previous = None
    events = Counter()
    for sent in doc:
        current = Counter()
        for i, (raw, tag) in enumerate(sent):
            word = raw.lower()
            if tag in NOUNS:
                code = nouns.get(word, "")
                if variant != "old" and code[:1] in {"D", "A"} and len(code) == 3:
                    code = code[1:]
                if code in {"ms", "fs", "mp", "fp"}:
                    current[code] += 1
                    current["a" + code[1]] += 1
            if previous is None:
                continue
            group = "single"
            match = forms.get(word)
            if variant not in ("old", "degree"):
                if word in ("tal", "tais"):
                    match = "as" if word == "tal" else "ap"
                    group = "tal"
                if word in ("aquilo", "naquilo"):
                    match = "as" if variant.startswith("MF") else "ms"
                    group = "neuter"
                if not match and i:
                    match = forms.get(sent[i - 1][0].lower() + " " + word)
                    if match:
                        group = "pair"
                        if (
                            variant.endswith("filter")
                            and i + 1 < len(sent)
                            and sent[i + 1][1] in NOUNS
                        ):
                            events["filtered"] += 1
                            continue
            if match:
                events["den"] += 1
                events["num"] += previous[match]
                events[group] += 1
                events[group + "_num"] += previous[match]
        previous = current
    return events


def distribution(rows):
    return [ratio(r["num"], r["den"]) for r in rows]


def changes(x, ref):
    delta = [a - b for a, b in zip(x, ref, strict=True)]
    return {
        "changed": sum(round(a, 5) != round(b, 5) for a, b in zip(x, ref, strict=True)),
        "max_abs": max(map(abs, delta)),
        "mean_delta": statistics.fmean(delta),
        "mae": statistics.fmean(map(abs, delta)),
    }


def run_rules(documents, verbs, nouns, forms):
    summary = {}
    data = {}
    for key, options, ref in [
        ("oblique", VARIANTS, "reference"),
        ("demonstrative", DESIGNS, "M_all"),
    ]:
        table = {}
        result = {}
        for variant in options:
            start = time.process_time()
            rows = []
            for doc in documents:
                if key == "oblique":
                    found, total = oblique(doc, verbs, variant)
                    rows.append(
                        Counter(num=sum(found.values()), den=sum(total.values()))
                    )
                else:
                    rows.append(demonstrate(doc, nouns, forms, variant))
            duration = time.process_time() - start
            table[variant] = distribution(rows)
            result[variant] = {
                "n": len(rows),
                "seconds": duration,
                "mean": statistics.fmean(table[variant]),
                "above_one": sum(x > 1 for x in table[variant]),
                "occurrences": dict(sum(rows, Counter())),
            }
        for variant in options:
            for comp in ("old", ref):
                result[variant]["vs_" + comp] = changes(table[variant], table[comp])
        if key == "demonstrative":
            result["interaction"] = changes(
                [a - b for a, b in zip(table["MF_all"], table["MF_filter"])],
                [a - b for a, b in zip(table["M_all"], table["M_filter"])],
            )
            for g in ("M", "MF"):
                result["filter_at_" + g] = changes(
                    table[g + "_filter"], table[g + "_all"]
                )
            for s in ("all", "filter"):
                result["gender_at_" + s] = changes(table["MF_" + s], table["M_" + s])
        summary[key] = result
        data[key] = table
    return summary, data


def resources(path):
    with (path / "delaf.tsv").open(encoding="utf8") as f:
        next(f)
        verbs = {
            w
            for w, p, _, _ in (line.rstrip("\n").split("\t") for line in f)
            if p == "V"
        }
    with (path / "nouns.tsv").open(encoding="utf8") as f:
        next(f)
        nouns = dict(line.rstrip("\n").split("\t") for line in f)
    refs = json.loads((path / "rules.json").read_text(encoding="utf8"))["refs"][1]
    forms = {key[1:-1]: value for key, value in refs.items()}
    # Recreate the pre-fix inventory in the comparison, even on a new export.
    forms.update({"tal": "sm", "tais": "sp", "naquilo": "sm"})
    assert sum(" " in word for word in forms) == 8
    return verbs, nouns, forms


def report(args):
    sentences = list(corpus(args.ud))
    panels, stats = partitions(sentences)
    trace_map = {
        s["sid"]: d for s, d in zip(sentences, read_trace(args.trace), strict=True)
    }
    assert len(trace_map) == len(sentences)
    values = resources(args.models)
    verbs, _nouns, forms = values
    results = {"partitions": stats}
    args.output.mkdir(exist_ok=False)
    for split in ("dev", "test"):
        panel = panels[split]
        for kind in ("fixed", "automatic"):
            fixed = kind == "fixed"
            result = {
                "oblique": {
                    v: evaluate(panel, trace_map, verbs, v, fixed) for v in VARIANTS
                },
                "demonstrative": uses(panel, trace_map, forms, fixed),
            }
            results[split + "_" + kind] = result
    for path in args.panel:
        docs = list(read_trace(path))
        summary, data = run_rules(docs, *values)
        results[path.stem] = summary
        (args.output / (path.stem + "-values.json")).write_text(json.dumps(data))
    (args.output / "summary.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("ud", "trace", "models", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--panel", action="append", type=Path, default=[])
    report(parser.parse_args())
