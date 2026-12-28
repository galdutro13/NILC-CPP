"""Validate frozen inputs, every native receipt and the approved counterfactuals."""

import hashlib
import json
import math
import re
from pathlib import Path

import carolina
import pyarrow.parquet as pq
from boundaries import sha

TOOLS = Path(__file__).resolve().parents[1]
REPORTS = TOOLS.parent / "reports/validation"
REV = {
    "A": "9982d77cf2c366c6fd95d9073779aee178b00011",
    "B": "22a170475348d84d36b5819f07a0b7c60b4e4b46",
    "R": "a0d1f264e12a2d1ae668ac39283bf40702597a84",
}
LABELS = ("main-standard", "main-large", "main-extreme")
CORE = (TOOLS / "core").read_text().strip().split(",")
FULL = (TOOLS / "profile").read_text().strip().split(",")
FAMILIES = json.loads((TOOLS / "validation/families.json").read_text())
AUX = {"lx_max_tokens", "lx_omitted", "lx_trees"}
LX = set(FULL) - set(CORE) - {"dep_distance"}
DEMO = "demonstrative_pronoun_ratio"
LEVELS = {"concretude", "idade_aquisicao", "familiaridade", "imageabilidade"}
PSY = {name for name in FULL if any(name.startswith(k + "_") for k in LEVELS)}
FREQUENCY = {"cw_freq", "min_cw_freq"}
REFERENCE = {"adjacent_refs", "anaphoric_refs", "coreference_pronoun_ratio", DEMO}
AMBIGUITY = set(FAMILIES["ambiguity"]) | {"content_words_ambiguity"}
LEMMAS = (
    PSY
    | REFERENCE
    | AMBIGUITY
    | {
        "simple_word_ratio",
        "dalechall_adapted",
        "stem_ovl",
        "adj_stem_ovl",
        "hypernyms_verbs",
    }
)
MORPH = {
    f"{name}_{stat}"
    for name in ("adjectives", "verbs", "adverbs", "nouns", "pronouns", "content_word")
    for stat in ("min", "max", "standard_deviation")
}


def require(test, message):
    if not test:
        raise ValueError(message)


def inventory(side):
    records = [
        line.split("  ", 1)
        for line in (REPORTS / f"models-{side}.sha256").read_text().splitlines()
    ]
    files = {key: value for value, key in records}
    require(len(files) == len(records) == 21, "wrong model manifest")
    return files


def same(x, y):
    if x is None or y is None:
        return x is y
    if isinstance(x, str) or isinstance(y, str):
        return x == y
    return x == y or (math.isnan(x) and math.isnan(y))


def published(x):
    return isinstance(x, (float, int)) and not isinstance(x, bool) and math.isfinite(x)


def table(path, ids, profile):
    t = pq.read_table(path)
    cols = set(CORE) if profile == "core" else set(FULL) | AUX
    require(
        set(t.column_names) == cols | {"document_id"}
        and len(t.column_names) == 1 + len(cols),
        f"wrong schema at {path.name}",
    )
    require(
        t["document_id"].to_pylist() == ids,
        f"missing, reordered or repeated IDs at {path.name}",
    )
    # Preserve None (Arrow validity mask) separately from a valid float NaN.
    return t.to_pylist()


def draw(data):
    meta = json.loads((data / "main.json").read_text())
    carolina.validate("main", meta)
    require(
        len(meta) == 1200 and len({r["uid"] for r in meta}) == 1200, "wrong main sample"
    )
    return meta


def check_inputs(src, meta):
    t = pq.read_table(src, columns=["document_id", "text"])
    ids = []
    for row, r in zip(t.to_pylist(), meta, strict=True):
        text = row["text"]
        require(
            row["document_id"] == r["uid"]
            and len(text) == r["length"]
            and hashlib.sha256(text.encode()).hexdigest() == r["text_sha"],
            f"changed input at {src.name}",
        )
        ids.append(r["uid"])
    require(len(ids) == len(set(ids)), "duplicate IDs")
    return ids


def parts(meta):
    for label, a, b in zip(
        LABELS, [0, 50000, 200000], [50000, 200000, 10**9], strict=True
    ):
        yield label, [r for r in meta if a < r["length"] <= b]


def parse_log(path, n):
    pattern = re.compile(
        r"syntax error row (\d+) lx_limit=(\d+) lx_incomplete=(\d+) dep_incomplete=(\d+)"
    )
    issues = {}
    for line in path.read_text().splitlines():
        if line.startswith("syntax error"):
            match = pattern.fullmatch(line)
            require(match is not None, "unrecognized diagnostic")
            row, omitted, lx, dep = map(int, match.groups())
            require(
                0 < row <= n and row not in issues and (omitted or lx or dep),
                "invalid syntax failure record",
            )
            issues[row] = (omitted, lx, dep)
    return issues


def syntax(records, log):
    messages = parse_log(log, len(records))
    diagnostics = {}
    for index, r in enumerate(records, 1):
        omitted, invalid, dep = messages.get(index, (0, 0, 0))
        require(omitted == r["lx_omitted"], "wrong omitted sentence count")
        expected = LX.copy() if omitted or invalid else set()
        if dep:
            expected.add("dep_distance")
        actual = {k for k in LX | {"dep_distance"} if r[k] is None}
        require(actual == expected, "syntax status without supporting diagnostic")
        if expected:
            diagnostics[r["document_id"]] = {
                k: (
                    "dep_incomplete"
                    if k == "dep_distance"
                    else "lx_limit"
                    if omitted
                    else "lx_incomplete"
                )
                for k in expected
            }
    return diagnostics


def native(root, meta):
    ids = check_inputs(root / "data/main.parquet", meta)
    require(
        len(CORE) == 145
        and len(FULL) == 152
        and len(LX) == 6
        and sorted(FULL) == sorted(k for family in FAMILIES.values() for k in family),
        "metric manifest",
    )
    outputs = {"A": {}, "B": {}}
    executables = {}
    status = {}
    for label, group in parts(meta):
        src = root / "data" / f"{label}.parquet"
        order = check_inputs(src, group)
        for side, bucket in outputs.items():
            profiles = {}
            for profile in ("core", "full"):
                f = root / "results" / f"{label}-{side}-{profile}.parquet"
                cfg = json.loads((root / "state" / (f.name + ".json")).read_text())
                require(
                    cfg["rev"] == REV[side]
                    and cfg["profile"] == profile
                    and cfg["n"] == len(order)
                    and cfg["models"] == inventory(side)
                    and cfg["input_sha256"] == sha(src)
                    and cfg["output"] == sha(f)
                    and executables.setdefault(side, cfg["exe"]) == cfg["exe"],
                    f"invalid native receipt {f.name}",
                )
                profiles[profile] = table(f, order, profile)
                if profile == "full" and side == "B":
                    status.update(
                        syntax(profiles[profile], root / "logs" / (f.stem + ".log"))
                    )
            for r, other in zip(profiles["full"], profiles["core"], strict=True):
                require(
                    all(same(r[k], other[k]) for k in CORE),
                    f"{side} core/full mismatch",
                )
                bucket[r["document_id"]] = r
    require(
        all(set(side) == set(ids) for side in outputs.values()),
        "incomplete native panel",
    )
    return outputs, status, executables


def diagnostic_inventory(mode):
    require(mode in {"binary", "counters"}, "unknown counterfactual")
    files = inventory("B")
    files.update(
        {
            "hyp.tsv": "cbb865a693b612f902d9cac28956a6d55de685c10dbfaadf6b4f41d6a5a3ad99",
            "nouns.tsv": "64ba5f547ab593c02222c14d538d520d4a26d9460c24d182501d9677713fc27d",
            "delaf.tsv": "d021d561b5d58ee079a60880f8e873282465b5362e76af807648a4e8a8b38978",
        }
    )
    if mode == "counters":
        files["freq.tsv"] = (
            "5dec6e5fa55a0fc9a1c4050e151e16992675fbbacf14456dbecaa9c567538717"
        )
    return files


def changes(old, new):
    require(old.keys() == new.keys(), "model file set changed")
    return {k for k in old if old[k] != new[k]}


def diagnostic_controls(root, meta, exe, candidate):
    """Return the actual Python-policy counterfactual and its observed mechanisms."""
    audit = root / "analysis"
    names = {"delaf.tsv", "nouns.tsv", "hyp.tsv"}
    results = {}
    reasons = {}
    receipt = json.loads((audit / "language/receipt.json").read_text())
    baseline = inventory("B")
    frozen = {}
    for label, group in parts(meta):
        ids = [r["uid"] for r in group]
        tables = {}
        for mode in ("binary", "counters"):
            directory = audit / mode
            t = directory / (label + ".parquet")
            s = json.loads((directory / (label + ".json")).read_text())
            require(
                s["exe"] == exe
                and s["input"] == sha(root / "data" / (label + ".parquet"))
                and s["out"] == sha(t)
                and s["trace"] == sha(directory / (label + ".trace"))
                and s["models"] == diagnostic_inventory(mode)
                and changes(baseline, s["models"])
                == names | ({"freq.tsv"} if mode == "counters" else set())
                and frozen.setdefault(mode, s["models"]) == s["models"],
                "counterfactual receipt",
            )
            tables[mode] = table(t, ids, "core")
        require(
            changes(frozen["binary"], frozen["counters"]) == {"freq.tsv"},
            "interacting resources",
        )
        require(
            all(
                receipt["lexicons"][k]
                == {
                    name: manifest[name]
                    for name in ("nouns.tsv", "delaf.tsv", "rules.json")
                }
                for k, manifest in (
                    ("approved", baseline),
                    ("alternate", frozen["counters"]),
                )
            ),
            "recount lexicon changed",
        )
        rec = audit / "language" / (label + ".json")
        require(
            receipt[label]["output"] == sha(rec)
            and receipt[label]["trace"] == s["trace"]
            and receipt[label]["alternate"] == s["out"]
            and receipt[label]["candidate"]
            == sha(root / "results" / (label + "-B-core.parquet")),
            "recount mismatch",
        )
        for uid, binary, counter, counts in zip(
            ids,
            tables["binary"],
            tables["counters"],
            json.loads(rec.read_text()),
            strict=True,
        ):
            b = candidate[uid]
            require(
                counts["id"] == uid
                and counts["M_filter"]["ratio"] == b[DEMO]
                and counts["binary_M_filter"]["ratio"] == counter[DEMO]
                and all(same(b[k], v) for k, v in counts["current"].items())
                and counts["base"]["ratio"] == b["oblique_pronouns_ratio"],
                "recount does not reproduce native output",
            )
            why = {}
            for k in CORE:
                path = []
                if not same(b[k], binary[k]):
                    require(k in LEMMAS, f"lemma effect outside expected columns: {k}")
                    path.append("15")
                if not same(binary[k], counter[k]):
                    require(
                        k in FREQUENCY,
                        f"frequency effect outside expected columns: {k}",
                    )
                    path.append("14")
                if k == DEMO and counter[k] != counts["binary_M_all"]["ratio"]:
                    path.append("19")
                    counter[k] = counts["binary_M_all"]["ratio"]
                if path:
                    why[k] = "+".join(path)
            results[uid] = {**b, **counter}
            reasons[uid] = why
    return results, reasons
