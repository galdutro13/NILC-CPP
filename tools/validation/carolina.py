"""Recreate the fixed panels from a local copy of Corpus Carolina v2.0.1.

The input is the Hugging Face dataset directory containing corpus/. Raw
texts and document-level metadata stay in the user's private directory.
"""

import argparse
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

REVISION = "fe2fc8030f730932002d445a2f2152896f9b3bff"
EXPECTED = {
    "frame": "2975b7e26cc8ab1f6028419792b5067d6032c5b69bb1b5412a2f33c654591423",
    "pilot": "0acb45f8d989fa3f977d8f59722f864df46add79746cebfaea20ca0db3d39ad9",
    "main": "b30d0c9c9e443c0477ad7e8cd983ff732f777ec2441edb0b993dc3ecf291c311",
    "bench": "17b93a7c1d731a9754ffa2e73d187a3657282a68fcb304ad1790058b5f52857a",
    "bench-long": "f86f4c59a0b293515d198417c9d9d707934a9cbbb08433718fd4f83ca86784b0",
}


def validate(name, rows):
    h = hashlib.sha256()
    for row in rows:
        record = [row[k] for k in ("uid", "genre", "source", "length", "text_sha")]
        record.extend(row.get(k) for k in ("N", "n", "band"))
        h.update(json.dumps(record, separators=(",", ":")).encode() + b"\n")
    if h.hexdigest() != EXPECTED[name]:
        raise ValueError(f"wrong {name} inventory or order: {h.hexdigest()}")


def documents(path):
    # Only a host that reads TEI needs lxml. Sealed controls travel separately.
    from lxml import etree

    with gzip.open(path) as stream:
        for _, element in etree.iterparse(
            stream,
            events=("end",),
            tag="{*}TEI",
            no_network=True,
            resolve_entities=False,
            huge_tree=True,
        ):
            header = element.find("{*}teiHeader")
            uid = header.findtext("{*}fileDesc/{*}titleStmt/{*}title")
            body = element.find("{*}text/{*}body")
            if body is None or not uid:
                raise ValueError("missing document or title")
            yield uid, header, body
            element.clear()
            while element.getprevious() is not None:
                del element.getparent()[0]


def content(body):
    paragraphs = ["".join(node.itertext()) for node in body.iter("{*}p")]
    if (
        len(paragraphs) != len(body)
        or any(not isinstance(x.tag, str) or x.tag.split("}")[-1] != "p" for x in body)
        or (body.text or "").strip()
        or any((x.tail or "").strip() for x in body)
    ):
        raise ValueError("unexpected non-paragraph content")
    return "\n".join(paragraphs), len(paragraphs)


def source_name(header):
    url = next((m.get("url", "") for m in header.iter("{*}media")), "")
    parsed = urlparse(url if "://" in url else "//" + url)
    host = (parsed.hostname or "?").removeprefix("www.")
    if host in ("github.com", "kaggle.com", "nilc.icmc.usp.br", "linguateca.pt"):
        resource = "/".join(parsed.path.strip("/").split("/")[:2]).rstrip("/")
        return host, host + "/" + resource
    return host, "stf.jus.br" if host.endswith(".stf.jus.br") else host


def inventory(task):
    root, relative, checksum = task
    path = root / relative
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != checksum:
            raise ValueError(f"wrong corpus object {relative}")
    rows, languages = [], Counter()
    for i, (uid, header, body) in enumerate(documents(path)):
        langs = [
            x.get("ident", "?") for x in header.findall(".//{*}langUsage/{*}language")
        ]
        languages[",".join(langs) or "?"] += 1
        if langs != ["pt-BR"]:
            continue
        categories = [
            x.get("target", "").lstrip("#")
            for x in header.iter("{*}catRef")
            if x.get("scheme") == "#Source_typology"
        ]
        host, source = source_name(header)
        text, n = content(body)
        rows.append(
            {
                "uid": uid,
                "lang": "pt-BR",
                "genre": ",".join(categories) or "?",
                "host": host,
                "length": len(text),
                "paras": n,
                "n_split": len(text.split()),
                "text_sha": hashlib.sha256(text.encode()).hexdigest(),
                "shard": relative,
                "idx": i,
                "category": relative.split("/")[1],
                "source": source,
            }
        )
    return rows, languages


def frame(root, pool):
    manifest = Path(__file__).with_suffix(".sha256")
    tasks = []
    for line in manifest.read_text().splitlines():
        checksum, path = line.split("  ", 1)
        tasks.append((root, path, checksum))
    if len(tasks) != 554:
        raise ValueError("incomplete manifest")
    rows, languages = [], Counter()
    for part, counts in pool.map(inventory, tasks):
        rows.extend(part)
        languages.update(counts)
    if languages != {"pt": 1672007, "pt-BR": 436992}:
        raise ValueError(languages)
    for field in ("uid", "text_sha"):
        if len({r[field] for r in rows}) != len(rows):
            raise ValueError(f"duplicate {field}")
    return rows


def panels(rows):
    validate("frame", rows)
    lengths = np.array([r["length"] for r in rows])
    bands = np.searchsorted([213, 2888, 90896], lengths, side="left").tolist()
    groups = defaultdict(list)
    for i, r in enumerate(rows):
        groups[r["genre"], r["source"], bands[i]].append(i)

    pilot_rng = np.random.default_rng(20261228)
    pilot = []
    for lo, hi, count in [
        (0, 213, 10),
        (213, 2888, 10),
        (2888, 90896, 12),
        (90896, 200000, 3),
        (200000, 10**9, 1),
    ]:
        eligible = np.flatnonzero((lengths > lo) & (lengths <= hi))
        pilot.extend(pilot_rng.choice(eligible, count, replace=False).tolist())

    sizes = {k: len(v) for k, v in groups.items()}
    counts = {k: min(2, n) for k, n in sizes.items()}
    remaining = 1200 - sum(counts.values())
    capacity = {k: n - counts[k] for k, n in sizes.items()}
    total = sum(capacity.values())
    ideal = {k: remaining * c / total for k, c in capacity.items()}
    for k in counts:
        counts[k] += int(ideal[k])
    order = sorted(counts, key=lambda k: (-(ideal[k] % 1), k))
    for k in order[: 1200 - sum(counts.values())]:
        counts[k] += 1
    if len(counts) != 120 or sum(counts.values()) != 1200:
        raise ValueError("inconsistent allocation")

    result = {"pilot": [dict(rows[i], band=bands[i]) for i in pilot]}
    used = set(pilot)
    rng = np.random.default_rng(20261227)
    main = []
    for k in sorted(groups):
        available = [i for i in groups[k] if i not in used]
        N, n = sizes[k], counts[k]
        selected = rng.choice(available, n, replace=False).tolist()
        main.extend(
            dict(rows[i], band=bands[i], N=N, n=n, weight=N / n) for i in selected
        )
        used.update(selected)
    rng.shuffle(main)
    result["main"] = main
    candidates = np.array([i for i in range(len(rows)) if i not in used])
    eligible = (lengths[candidates] >= 11677) & (lengths[candidates] <= 90896)
    for key, ids, n in [
        ("bench", candidates, 320),
        ("bench-long", candidates[eligible], 40),
    ]:
        selected = [int(i) for i in rng.permutation(ids) if i not in used][:n]
        used.update(selected)
        result[key] = [dict(rows[i], band=bands[i]) for i in selected]
    for name, panel in result.items():
        validate(name, panel)
    return result


def extract(task):
    path, selected = task
    found = {}
    for i, (uid, _, body) in enumerate(documents(path)):
        if i not in selected:
            continue
        row = selected[i]
        text, _ = content(body)
        if (
            uid != row["uid"]
            or hashlib.sha256(text.encode()).hexdigest() != row["text_sha"]
        ):
            raise ValueError(f"mismatched content in {path}")
        found[uid] = text
        if len(found) == len(selected):
            break
    if len(found) != len(selected):
        raise ValueError(f"missing selected text in {path}")
    return found


def materialize(root, out, draws, pool):
    by_file = defaultdict(dict)
    for rows in draws.values():
        for row in rows:
            by_file[row["shard"]][row["idx"]] = row
    tasks = [(root / path, records) for path, records in by_file.items()]
    texts = {k: v for result in pool.map(extract, tasks) for k, v in result.items()}
    if len(texts) != sum(map(len, draws.values())):
        raise ValueError("panels overlap")
    for name, rows in draws.items():
        (out / f"{name}.json").write_text(
            json.dumps(rows, ensure_ascii=False, indent=1)
        )

        def write(key, items):
            ids = [r["uid"] for r in items]
            table = pa.table({"document_id": ids, "text": [texts[k] for k in ids]})
            pq.write_table(table, out / f"{key}.parquet", compression="zstd")

        write(name, rows)
        for group, start, end in [
            ("standard", 0, 50000),
            ("large", 50000, 200000),
            ("extreme", 200000, 10**9),
        ]:
            part = [r for r in rows if start < r["length"] <= end]
            if part:
                write(f"{name}-{group}", part)
        print(
            name, len(rows), sum(r["length"] for r in rows), EXPECTED[name], flush=True
        )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("corpus", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--workers", type=int, default=4)
    args = cli.parse_args()
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    with ProcessPoolExecutor(args.workers) as pool:
        rows = frame(args.corpus, pool)
        draws = panels(rows)
        pq.write_table(
            pa.Table.from_pylist(rows), args.output / "ptbr.parquet", compression="zstd"
        )
        materialize(args.corpus, args.output, draws, pool)


if __name__ == "__main__":
    main()
