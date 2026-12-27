"""Check all Carolina panels for repeated texts and possible editions.

This is a sensitivity diagnostic. No observation is removed from the draw.
Output contains document identifiers and must remain private.
"""

import argparse
import hashlib
import json
import unicodedata
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import carolina
import pyarrow.parquet as pq


def fold(s):
    return " ".join(unicodedata.normalize("NFC", s.casefold()).split())


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest() if s else None


def citation(task):
    path, index = task
    rows = {}
    for i, (uid, header, body) in enumerate(carolina.documents(path)):
        if i not in index:
            continue
        r = index[i]
        if uid != r["uid"] or digest(carolina.content(body)[0]) != r["text_sha"]:
            raise ValueError("different TEI record")
        stmt = header.find(".//{*}sourceDesc//{*}titleStmt")
        title = fold(stmt.findtext("{*}title/{*}name") or "")
        author = fold(stmt.findtext("{*}author") or "")
        rows[uid] = {
            "title": digest(title),
            "bibliography": digest(title + "\0" + author) if title and author else None,
            "source": carolina.source_name(header)[1],
        }
        if len(rows) == len(index):
            break
    if len(rows) != len(index):
        raise ValueError("incomplete bibliography")
    return rows


def shingles(text):
    # Use short hashes as a prefilter. Recheck every candidate with the
    # original strings before reporting a pair.
    words = text.split()
    if len(words) < 30:
        return set()
    return {
        hashlib.blake2b(" ".join(words[i : i + 5]).encode(), digest_size=12).digest()
        for i in range(len(words) - 4)
    }


def jaccard(a, b):
    common = len(a & b)
    return common / (len(a) + len(b) - common) if common else 0.0


def exact(text):
    words = text.split()
    return {tuple(words[i : i + 5]) for i in range(len(words) - 4)}


def pairs(rows, texts):
    sets = {uid: shingles(t) for uid, t in texts.items()}
    ids = sorted(sets, key=lambda k: (len(sets[k]), k))
    for i, u in enumerate(ids):
        a = sets[u]
        for v in ids[i + 1 :]:
            b = sets[v]
            same = [
                k
                for k in ("folded", "bibliography", "title")
                if rows[u][k] and rows[u][k] == rows[v][k]
            ]
            close = False
            if a and 5 * len(a) >= 4 * len(b) and jaccard(a, b) >= 0.8:
                close = jaccard(exact(texts[u]), exact(texts[v])) >= 0.8
            if same or close:
                yield {"u": u, "v": v, "same": same, "close": close}


def audit(corpus, inputs, workers):
    by_source = defaultdict(dict)
    rows, texts = {}, {}
    for panel in ("main", "pilot", "bench", "bench-long"):
        draw = json.loads((inputs / f"{panel}.json").read_text())
        carolina.validate(panel, draw)
        table = pq.read_table(inputs / f"{panel}.parquet")
        for r, item in zip(draw, table.to_pylist(), strict=True):
            uid = r["uid"]
            if (
                uid in rows
                or uid != item["document_id"]
                or digest(item["text"]) != r["text_sha"]
            ):
                raise ValueError("wrong ID, content or order")
            by_source[corpus / r["shard"]][r["idx"]] = r
            texts[uid] = fold(item["text"])
            rows[uid] = {
                "panel": panel,
                "folded": digest(texts[uid]),
                "source": r["source"],
            }
    with ProcessPoolExecutor(workers) as pool:
        for part in pool.map(citation, by_source.items()):
            for uid, info in part.items():
                if info["source"] != rows[uid]["source"]:
                    raise ValueError("source mismatch")
                rows[uid].update(info)
    if not all("title" in r for r in rows.values()):
        raise ValueError("missing headers")
    return {"rows": rows, "pairs": list(pairs(rows, texts))}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("corpus", type=Path)
    cli.add_argument("inputs", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--workers", type=int, default=2)
    args = cli.parse_args()
    result = audit(args.corpus, args.inputs, args.workers)
    with args.output.open("x") as out:
        json.dump(result, out, indent=1)
    print(len(result["rows"]), "headers,", len(result["pairs"]), "candidate pairs")
