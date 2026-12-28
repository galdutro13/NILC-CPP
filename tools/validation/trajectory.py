"""Reconcile every A→B change using intermediate builds and fixed-input controls."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from boundaries import sha
from panel import (
    AMBIGUITY,
    CORE,
    DEMO,
    FULL,
    LABELS,
    LEMMAS,
    LX,
    MORPH,
    PSY,
    REFERENCE,
    check_inputs,
    draw,
    inventory,
    native,
    parts,
    require,
    same,
    table,
)

STAGES = json.loads(Path(__file__).with_name("stages.json").read_text())
BRIDGE = {"13", "17", "17exp", "18", "19", "23"}
PUNCT = {"punctuation_ratio", "punctuation_diversity"}
CONJ = {"easy_conjunctions_ratio", "hard_conjunctions_ratio"}
ALLOWED = {
    "25+26": set(FULL),
    "27+28": PUNCT,
    "30": LX,
    "31": LX | {"dep_distance"},
    "14": set(),
    "29": {"cw_freq_brwac", "min_cw_freq_brwac", "freq_brwac", "min_freq_brwac"},
    "1": {"positive_words", "negative_words"},
    "2": {"positive_words", "negative_words"},
    "15": LEMMAS,
    "3": {"dalechall_adapted"},
    "4": {"simple_word_ratio", "dalechall_adapted"},
    "5+6": MORPH,
    "7": PSY,
    "16": AMBIGUITY,
    "21": {"hypernyms_verbs"},
    "20": REFERENCE,
    "8": {"second_person_pronouns", "third_person_pronouns"},
    "22": {"abstract_nouns_ratio"},
    "9": {"logic_operators"},
    "13": {"logic_operators", "negation_ratio"},
    "17": {"oblique_pronouns_ratio"},
    "17-default": set(),
    "18": {DEMO},
    "19": {DEMO},
    "23": CONJ,
    "24": CONJ,
    "10": {"lsa_all_std"},
    "11": {"lsa_span_mean", "lsa_span_std"},
    "12": {"lsa_span_mean", "lsa_span_std"},
}
PATTERNS_9 = "6a8a2a4f6dd3d15728f0bf262ea5dd553a559c1609a7f2eb3df5bded881cddcb"


def expected_resources(tag):
    a = inventory("A")
    b = inventory("B")
    for row in STAGES:
        issue = row["issue"]
        for name in {
            "14": ["freq.tsv"],
            "29": ["brwac.tsv"],
            "15": ["delaf.tsv", "nouns.tsv", "hyp.tsv"],
            "18": ["rules.json"],
            "23": ["patterns.json"],
        }.get(issue, ()):
            a[name] = b[name]
        if issue == "9":
            a["patterns.json"] = PATTERNS_9
        if row["tag"] == tag:
            return a
    raise ValueError(tag)


def intermediate(root, label, stage, ids, digest, executables):
    tag = stage["tag"]
    profile = "full" if tag in {"27", "30", "31", "14"} else "core"
    key = label.removeprefix("main-") + "-before" + tag
    dirname = "bridge" if tag in BRIDGE else "chain"
    src = root / "analysis" / dirname / (key + ".parquet")
    meta = json.loads(src.with_suffix(".json").read_text())
    require(
        meta["output"] == sha(src)
        and meta["src"] == digest
        and meta["n"] == len(ids)
        and meta["rev"] == stage["revision"]
        and meta["profile"] == profile
        and meta["models"] == expected_resources(tag)
        and meta["exe"] == executables.setdefault(tag, meta["exe"]),
        f"invalid receipt at {key}",
    )
    output = table(src, ids, profile)
    if tag in BRIDGE:
        early = root / "analysis/chain" / src.name
        if early.exists():
            receipt = json.loads(early.with_suffix(".json").read_text())
            require(
                receipt["output"] == sha(early)
                and receipt["src"] == digest
                and receipt["exe"] == meta["exe"],
                "conjunction control receipt",
            )
            other = table(early, ids, profile)
            require(
                all(
                    same(t[k], u[k])
                    for t, u in zip(output, other, strict=True)
                    for k in set(CORE) - CONJ
                ),
                "later conjunction patterns changed unrelated scores",
            )
    return output


def factors(root, label, ids):
    checks = {}
    for name in ["boundaries", "language"]:
        directory = root / "analysis" / name
        path = directory / f"{label}.json"
        rec = json.loads((directory / "receipt.json").read_text())[label]
        require(
            sha(path) == rec["output"]
            and sha(root / "analysis/counters" / (label + ".trace")) == rec["trace"],
            "recount checksum changed",
        )
        results = json.loads(path.read_text())
        require([r["id"] for r in results] == ids, "unpaired recount")
        checks[name] = results
    return checks


def factor_paths(root, label, group, uid_map):
    checks = factors(root, label, list(uid_map))
    directory = root / "analysis/boundaries"
    src = directory / f"{label}.parquet"
    which = [
        row
        for row, x in zip(group, checks["boundaries"], strict=True)
        if x["cleanup_changed"]
    ]
    subset = check_inputs(src, which)
    singles = {}
    for opt in ("25", "26"):
        path = directory / f"{label}-only{opt}.parquet"
        receipt = json.loads(path.with_suffix(".json").read_text())
        require(
            receipt["output"] == sha(path)
            and receipt["input"] == sha(src)
            and receipt["models"] == inventory("A"),
            "invalid markup control",
        )
        singles[opt] = {v["document_id"]: v for v in table(path, subset, "full")}
    return checks, singles


def record(history, uid, k, step, before, after):
    if same(before, after):
        return
    if history[uid, k]:
        require(
            same(history[uid, k][-1]["after"], before), f"incomplete transition in {k}"
        )
    history[uid, k].append(
        {
            "document_id": uid,
            "metric": k,
            "issue": step,
            "before": before,
            "after": after,
        }
    )


def compare_step(history, uid, prev, current, step, fields):
    changed = set()
    for k in fields:
        if not same(prev[k], current[k]):
            changed.add(k)
            record(history, uid, k, step, prev[k], current[k])
    return changed


def split_step(history, interactions, uid, x, y, left, right, a, b, allowed):
    """Follow a then b. Also record the reverse path as a sensitivity check."""
    for k in sorted(allowed):
        av, bv = x[k], y[k]
        va, vb = left[k], right[k]
        record(history, uid, k, a, av, va)
        record(history, uid, k, b, va, bv)
        if not all(same(av, val) for val in (bv, va, vb)):
            interactions.append(
                {
                    "document_id": uid,
                    "metric": k,
                    "first": a,
                    "second": b,
                    "initial": av,
                    "only_first": va,
                    "only_second": vb,
                    "both": bv,
                }
            )


def analyze(root, output, labels, screen):
    meta = draw(root / "data")
    ab, _, executables = native(root, meta)
    history = defaultdict(list)
    interactions = []
    receipts = {}
    summaries = {}
    verified = 0
    for label, group in parts(meta):
        if label not in labels:
            continue
        ids = [r["uid"] for r in group]
        digest = sha(root / "data" / (label + ".parquet"))
        last = [ab["A"][k] for k in ids]
        final = [ab["B"][k] for k in ids]
        if screen:
            checks = factors(root, label, ids)
            singles = None
        else:
            checks, singles = factor_paths(
                root, label, group, {uid: i for i, uid in enumerate(ids)}
            )
        for stage in STAGES:
            tag, issue = stage["tag"], stage["issue"]
            current = (
                intermediate(root, label, stage, ids, digest, executables)
                if tag != "B"
                else final
            )
            scope = FULL if tag in {"27", "30", "31", "14"} else CORE
            counts = Counter()
            for i, (uid, x, y) in enumerate(zip(ids, last, current, strict=True)):
                changed = {k for k in scope if not same(x[k], y[k])}
                outside = changed - ALLOWED[issue]
                require(
                    not outside, f"{issue}: unexpected changes in {sorted(outside)}"
                )
                counts.update(changed)
                bound = checks["boundaries"][i]
                lang = checks["language"][i]
                if issue == "25+26" and singles is not None:
                    only25 = singles["25"].get(uid, x)
                    only26 = singles["26"].get(uid, y)
                    split_step(
                        history,
                        interactions,
                        uid,
                        x,
                        y,
                        only25,
                        only26,
                        "25",
                        "26",
                        FULL,
                    )
                elif issue == "27+28":
                    require(
                        all(
                            same(x[k], bound["digit0_dash0"][k])
                            and same(y[k], bound["digit1_dash1"][k])
                            for k in PUNCT
                        ),
                        "punctuation recount",
                    )
                    split_step(
                        history,
                        interactions,
                        uid,
                        x,
                        y,
                        bound["digit1_dash0"],
                        bound["digit0_dash1"],
                        "27",
                        "28",
                        PUNCT,
                    )
                elif issue == "5+6":
                    require(
                        all(
                            same(x[k], lang["old"][k])
                            and same(y[k], lang["current"][k])
                            for k in MORPH
                        ),
                        "sentence proportion recount",
                    )
                    split_step(
                        history,
                        interactions,
                        uid,
                        x,
                        y,
                        lang["divisor"],
                        lang["eligibility"],
                        "5",
                        "6",
                        MORPH,
                    )
                else:
                    compare_step(history, uid, x, y, issue, sorted(changed))
                if tag == "14":
                    require(
                        all(same(y[k], final[i][k]) for k in set(FULL) - set(CORE)),
                        "unexpected later syntax change",
                    )
                if tag in {"20", "8", "18", "23"}:
                    variant = {
                        "20": "original_demonstratives",
                        "8": "degree",
                        "18": "degree",
                        "23": "M_filter",
                    }[tag]
                    require(
                        same(y[DEMO], lang[variant]["ratio"]),
                        f"demonstrative recount at {tag}",
                    )
                if tag == "19":
                    events = lang["M_filter"]["counts"]
                    n = events.get("den", 0) - events.get("pair", 0)
                    num = events.get("num", 0) - events.get("pair_num", 0)
                    require(
                        same(y[DEMO], round(num / n, 5) if n else 0.0),
                        "single demonstrative recount",
                    )
            summaries[label, issue] = dict(counts)
            last = current
        for uid in ids:
            for k in FULL:
                path = history.get((uid, k), [])
                x = ab["A"][uid][k]
                y = ab["B"][uid][k]
                if path:
                    require(
                        same(path[0]["before"], x) and same(path[-1]["after"], y),
                        f"incomplete path for {k}",
                    )
                else:
                    require(same(x, y), f"unexplained change to {k}")
                verified += 1
        receipts[label] = digest
    output.mkdir(mode=0o700, exist_ok=False)
    path = output / "history.parquet"
    all_transitions = [v for values in history.values() for v in values]
    pq.write_table(pa.Table.from_pylist(all_transitions), path, compression="zstd")
    f = output / "interaction.parquet"
    pq.write_table(pa.Table.from_pylist(interactions), f, compression="zstd")
    record_data = {
        "stages": STAGES,
        "inputs": receipts,
        "verified": verified,
        "executables": executables,
        "history": sha(path),
        "interaction": sha(f),
        "screen": screen,
        "summaries": [[label, stage, v] for (label, stage), v in summaries.items()],
    }
    (output / "manifest.json").write_text(json.dumps(record_data, indent=2))
    print(
        "closed cells",
        verified,
        "events",
        len(all_transitions),
        "paths",
        len(history),
        "intermediate interactions",
        len(interactions),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--labels", nargs="+", choices=LABELS, default=LABELS)
    parser.add_argument(
        "--screen",
        action="store_true",
        help="keep #25 and #26 together during the initial screen",
    )
    args = parser.parse_args()
    analyze(args.root, args.output, args.labels, args.screen)
