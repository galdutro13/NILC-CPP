"""Freeze or compare both profiles across systems using exported models."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from controls import samples
from core_stability import examples

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/phase2"))
from trial import D, compare, digest


def inputs():
    extra = [
        "",
        "Óleo & água!",
        "Um. Dois. Três.",
        "à\u0301\n\nO gato corre.",
        "Uma árvore. " * 3,
        "👩🏽‍💻 está em São Paulo.",
    ]
    short = pa.table({"document_id": list(map(str, range(len(extra)))), "text": extra})
    return pa.concat_tables([examples(), samples(), short])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument(
        "--freeze", action="store_true", help="create a new reference only"
    )
    args = parser.parse_args()
    cli = os.environ["NILC_CLI"]
    ref = args.reference
    models = D / "models"
    with tempfile.TemporaryDirectory(dir=D / "state") as tmp:
        work = Path(tmp)
        synthetic = work / "synthetic.parquet"
        pq.write_table(inputs(), synthetic)
        sources = {"official": D / "data/official.parquet", "synthetic": synthetic}
        hashes = {
            p.name: digest(p)
            for p in models.iterdir()
            if p.is_file() and p.suffix != ".idx"
        }
        hashes["official.parquet"] = digest(sources["official"])
        if args.freeze:
            ref.mkdir()
            pq.write_table(inputs(), ref / "synthetic.parquet")
        else:
            if hashes != json.loads((ref / "hashes.json").read_text()):
                raise ValueError("models or official input changed")
            if not inputs().equals(pq.read_table(ref / "synthetic.parquet")):
                raise ValueError("synthetic cases changed")
        index = work / "local.idx"
        if not args.freeze:
            subprocess.run(
                [cli, "index", "--models", models, "--output", index], check=True
            )
        for profile, names in [("core", "core"), ("full", "profile")]:
            metrics = sorted(Path("tools", names).read_text().strip().split(","))
            for group, source in sources.items():
                name = f"{group}-{profile}.parquet"
                for indexed in [False] if args.freeze else [False, True]:
                    dest = ref / name if args.freeze else work / name
                    cmd = [
                        cli,
                        "extract",
                        "--models",
                        models,
                        "--input",
                        source,
                        "--output",
                        dest,
                        "--profile",
                        profile,
                        "--threads",
                        "4" if indexed else "2",
                    ]
                    if indexed:
                        cmd += [
                            "--index",
                            index,
                            "--batch-size",
                            "5",
                            "--prefetch",
                            "1",
                        ]
                    subprocess.run(cmd, check=True)
                    count, diff = compare(source, ref / name, dest, metrics=metrics)
                    if diff:
                        raise ValueError((name, indexed, diff))
                    if not args.freeze:
                        print(
                            name,
                            "indexed" if indexed else "plain",
                            count * len(metrics),
                            "matched",
                        )
                        dest.unlink()
        if args.freeze:
            (ref / "hashes.json").write_text(
                json.dumps(hashes, indent=2, sort_keys=True)
            )


if __name__ == "__main__":
    main()
