"""External controls for oblique pronouns and demonstrative pairs, UD 2.19."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from porttinari import align, read_trace, trace
from pronouns import evaluate, gold, oblique, resources, uses

MODES = ("reference", "meso", "inf", "inf+meso")
DIGESTS = Path(__file__).with_name("ud19.sha256")


def rows(root, digests=DIGESTS):
    for line in digests.read_text().splitlines():
        digest, rel = line.split()
        file = root / rel
        tree = rel.split("/")[0]
        source = file.read_bytes()
        if hashlib.sha256(source).hexdigest() != digest:
            raise ValueError(f"expected UD 2.19 in {file}")
        for k, block in enumerate(source.decode().strip().split("\n\n")):
            meta = {}
            tokens = []
            last = 0
            for row in block.splitlines():
                if row.startswith("#"):
                    if " = " in row:
                        tag, value = row[2:].split(" = ", 1)
                        meta[tag] = value
                    continue
                p = row.split("\t")
                idx, form = p[:2]
                if "." in idx:
                    continue
                if "-" in idx:
                    last = int(idx.split("-")[1])
                    tokens.append((form, []))
                else:
                    if int(idx) > last:
                        tokens.append((form, []))
                    tokens[-1][1].append(p)
            sid = meta["sent_id"]
            part = tree
            if tree == "Bosque":
                assert sid.startswith(("CF", "CP"))
                part += "." + sid[:2]
            yield {
                "part": part,
                "split": file.stem.rsplit("-", 1)[-1],
                "doc": sid.rsplit("-", 1)[0]
                if tree in ("Bosque", "PetroGold")
                else sid,
                "sid": rel + ":" + str(k),
                "tokens": tokens,
                "text": meta["text"],
            }


def prepare(args, digests=DIGESTS):
    panel = list(rows(args.ud, digests))
    args.out.mkdir(exist_ok=False)
    source = args.out / "panel.parquet"
    pq.write_table(
        pa.table(
            {
                "document_id": [s["sid"] for s in panel],
                "text": [s["text"] for s in panel],
            }
        ),
        source,
    )
    print(Counter(s["part"] for s in panel), flush=True)
    trace(args.exe, args.models, source, args.out / "panel.trace")


def assess(args):
    panel = list(rows(args.ud))
    source = pq.read_table(args.out / "panel.parquet")
    for key, column in (("sid", "document_id"), ("text", "text")):
        if source[column].to_pylist() != [s[key] for s in panel]:
            raise ValueError("unexpected UD input or row order")
    tags = {
        s["sid"]: d
        for s, d in zip(panel, read_trace(args.out / "panel.trace"), strict=True)
    }
    assert len(panel) == len(tags)
    groups = defaultdict(list)
    for s in panel:
        groups[s["part"]].append(s)
    verbs, _, forms = resources(args.models)
    results = {}
    extra = {}
    pairs = {}
    for name, group in groups.items():
        pairs[name] = {
            kind: uses(group, tags, forms, kind == "fixed")
            for kind in ("fixed", "automatic")
        }
        extra[name] = Counter()
        counter = extra[name]
        # GSD and PUD have missing PronType=Prs on many personal pronouns.
        # Report event counts only, never score the missing feature as negative.
        if name not in ("GSD", "PUD"):
            for kind in ("fixed", "automatic"):
                results[name + "-" + kind] = {
                    v: evaluate(group, tags, verbs, v, kind == "fixed") for v in MODES
                }
        for s in group:
            d = tags[s["sid"]]
            a = {tuple(v[:2]): i for i, v in align(s, d).items()}
            marked = {p[6] for _, ps in s["tokens"] for p in ps if p[7] == "case"}
            found = {v: oblique(d, verbs, v)[0] for v in MODES}
            for mode in MODES[1:]:
                for pos in found[mode].keys() ^ found["reference"].keys():
                    identity = "added" if found[mode][pos] else "removed"
                    counter[mode + "." + identity] += 1
                    if pos not in a:
                        counter[mode + ".unaligned"] += 1
                        continue
                    raw, ps = s["tokens"][a[pos]]
                    role = gold(raw, ps, marked)[0]
                    if name not in ("GSD", "PUD"):
                        counter[mode + "." + identity + "." + str(role)] += 1
            for i, (raw, ps) in enumerate(s["tokens"]):
                if (
                    raw.count("-") >= 2
                    and any(p[3] == "PRON" for p in ps)
                    and any(p[3] in ("VERB", "AUX") for p in ps)
                ):
                    counter["verb-pronoun-multiple-hyphens"] += 1
    (args.out / "transfer.json").write_text(
        json.dumps({"scores": results, "events": extra}, indent=2)
    )
    (args.out / "pairs.json").write_text(json.dumps(pairs, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("ud", "out", "models", "exe"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--reuse", action="store_true")
    args = parser.parse_args()
    if not args.reuse:
        prepare(args)
    assess(args)
