"""Freeze proportional, disjoint folds. Only data preparation, never runtime."""

import os, json, hashlib, random, collections, sys
from pathlib import Path
import pyarrow as pa, pyarrow.compute as pc, pyarrow.parquet as pq

pa.set_cpu_count(4)
million = sys.argv[1:] == ["--million"]
scale = sys.argv[1:] == ["--scale"] or million
phase2 = sys.argv[1:] == ["--phase2"] or scale
holdout = sys.argv[1:] == ["--holdout"] or phase2
assert not sys.argv[1:] or holdout
new_sizes = {"p2tune": 20000, "p2oracle": 5000, "p2test": 50000, "p2blind": 5000}
scale_sizes = {"p2scale": 250000}
large_sizes = {"p2million": 1000000}
dest = Path(os.environ["D"]) / "data"
base = Path(os.environ["P"]) / "artifacts/full/documents.parquet"
root = Path(
    "../estudo_datasets_com_edu_classifier/artifacts/2aaaaf0ed4f6fd00/sample/parquet_500k"
)


def save(name, table):
    if scale and name not in scale_sizes:
        return
    if phase2 and name not in new_sizes and name not in scale_sizes:
        return
    if holdout and not phase2 and name != "holdout":
        return
    out = dest / (name + ".parquet")
    pq.write_table(
        table.select(["document_id", "text"]),
        out.with_suffix(".tmp"),
        compression="zstd",
        row_group_size=4096 if phase2 else 128,
    )
    out.with_suffix(".tmp").replace(out)
    print(
        name,
        len(table),
        hashlib.file_digest(out.open("rb"), "sha256").hexdigest(),
        flush=True,
    )


def read(tab):
    return tab.select(["document_id", "text_sha256", "sampling_stratum"])


cols = ["document_id", "text_sha256", "sampling_stratum", "text"]
dev = pq.read_table(base, columns=cols)
assert len(dev) == 50000


def split(tab, sizes):
    r = random.Random(42)
    groups = collections.defaultdict(list)
    for i, s in enumerate(tab["sampling_stratum"].to_pylist()):
        groups[s].append(i)
    for g in groups.values():
        r.shuffle(g)
    result = {}
    for name, n in sizes.items():
        ideal = {
            s: n * len(g) / sum(map(len, groups.values())) for s, g in groups.items()
        }
        quota = {s: int(v) for s, v in ideal.items()}
        for s in sorted(groups, key=lambda s: quota[s] - ideal[s])[
            : n - sum(quota.values())
        ]:
            quota[s] += 1
        ids = [g.pop() for s, g in groups.items() for _ in range(quota[s])]
        r.shuffle(ids)
        result[name] = ids
    return result


for name, ids in split(dev, {"dev": 1000, "extended": 5000, "perf": 10000}).items():
    save(name, dev.take(ids))
gold = Path(os.environ["N"]) / "tests/inputs"
files = sorted(gold.glob("*.txt"))
save(
    "official",
    pa.table(
        dict(document_id=[p.stem for p in files], text=[p.read_text() for p in files])
    ),
)
cases = [
    "",
    "Água.",
    '"O sol!"',
    "<title>Fim</title>",
    "João & Maria",
    "A. B. C.",
    "...",
    "1.500,20",
    "— Sim!",
    "Olá\n\nmundo.",
    "A\u0301gua",
    "Ele saiu. Ela entrou.",
]
cases += [
    a + b + c
    for a in ["Sr. João", "Uma árvore", "😊", "O que", "Não", "123", "—", "João-do-Rio"]
    for b in [" falou", " saiu", " correu", " falou, sim"]
    for c in [".", "!", "?", "...", "\nFim.", "; depois."]
]
cases += ["O gato correu. " * n for n in [299, 300, 301, 500]]
save("edge", pa.table(dict(document_id=list(map(str, range(len(cases)))), text=cases)))
fs = sorted(root.glob("*.parquet"))
meta = pa.concat_tables([pq.read_table(p, columns=cols[:3]) for p in fs])
keep = pc.invert(
    pc.or_(pc.is_in(meta[0], value_set=dev[0]), pc.is_in(meta[1], value_set=dev[1]))
)
eligible = meta.append_column("idx", pa.array(range(len(meta)))).filter(keep)
unique = eligible.group_by("text_sha256", use_threads=False).aggregate([("idx", "min")])
idx = unique["idx_min"].to_numpy()
pool = meta.take(idx)
assert pc.count_distinct(pool[0]).as_py() == len(pool)
sizes = {"confirm": 5000, "reserve": 5000, "extra": 1000}
if holdout:
    sizes["holdout"] = 5000
if phase2:
    sizes.update(new_sizes)
if scale:
    sizes.update(scale_sizes)
    if million:
        sizes.update(large_sizes)
    assert sum(sizes.values()) <= len(pool)
    print("eligible", len(pool), file=sys.stderr, flush=True)
    if any(
        (dest / (n + ".parquet")).exists()
        for n in (large_sizes if million else scale_sizes)
    ):
        raise FileExistsError("scale fold already exists")
sel = split(pool, sizes)
if holdout:
    for name in ["confirm", "reserve", "extra"] + (["holdout"] if phase2 else []):
        assert pool.take(sel[name])[0].equals(
            pq.read_table(dest / (name + ".parquet"), columns=["document_id"])[0]
        )
    assert len(set(sum(sel.values(), []))) == sum(sizes.values())
    if scale:
        for name in [*new_sizes, *(scale_sizes if million else [])]:
            assert pool.take(sel[name])[0].equals(
                pq.read_table(dest / (name + ".parquet"), columns=["document_id"])[0]
            )
    selected = (
        large_sizes
        if million
        else scale_sizes
        if scale
        else new_sizes
        if phase2
        else ["holdout"]
    )
    sel = {name: sel[name] for name in selected}
needed = {int(idx[j]) for ids in sel.values() for j in ids}
rows = {}
offset = 0
for p in fs:
    for t in pq.ParquetFile(p).iter_batches(
        batch_size=4096, columns=["document_id", "text"]
    ):
        for i in range(offset, offset + len(t)):
            if i in needed:
                rows[i] = dict(
                    document_id=t[0][i - offset].as_py(), text=t[1][i - offset].as_py()
                )
        offset += len(t)
for name, ids in sel.items():
    if million:
        # Bound Arrow UTF-8 offsets even if the complete sample is > 2 GiB.
        out = dest / (name + ".parquet")
        tmp = out.with_suffix(".tmp")
        schema = pa.schema([("document_id", pa.string()), ("text", pa.string())])
        with pq.ParquetWriter(tmp, schema, compression="zstd") as writer:
            for start in range(0, len(ids), 4096):
                part = [rows.pop(idx[i]) for i in ids[start : start + 4096]]
                writer.write_table(pa.Table.from_pylist(part, schema=schema))
        actual = pq.ParquetFile(tmp)
        assert actual.metadata.num_rows == len(ids) and not rows
        tmp.replace(out)
        print(
            name,
            len(ids),
            hashlib.file_digest(out.open("rb"), "sha256").hexdigest(),
            flush=True,
        )
    else:
        save(name, pa.Table.from_pylist([rows[idx[i]] for i in ids]))
