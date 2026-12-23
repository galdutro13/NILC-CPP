"""Synthetic regressions for the change in the first LSA column at n=300."""

import argparse
import os
import subprocess
import tempfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq


def examples():
    # Mixed lengths, a zero sentence, a promoted prefix, and later all-known
    # rows. Use the same deterministic documents in Python and C++.
    words = [
        "Casa",
        "Livro",
        "Vento",
        "Gato",
        "Escola",
        "Rua",
        "Cidade",
        "Água",
        "Terra",
        "Lago",
        "Mundo",
        "Escola",
    ]
    line = [words[i % len(words)] + "." for i in range(312)]
    tail = ["Casa livro.", "Rua terra.", "Tempo.", "Flor.", "Noite.", "Vida."]
    samples = {
        "switch": line[:300] + tail,
        "empty-first": ["Eu."] + line[1:301] + tail,
        "unknown": ["Qzxøwçzy."] + line[1:301] + tail,
        "known": line[:303] + ["Qzxøwçzy."] + tail,
        "short": ["A casa e o livro.", "Uma cidade.", "Casa!"],
    }
    return pa.table(
        {"document_id": list(samples), "text": [" ".join(v) for v in samples.values()]}
    )


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--emit", type=Path)
    args = cli.parse_args()
    if args.emit:
        with args.emit.open("xb") as f:
            pq.write_table(examples(), f)
        return
    root = Path(os.environ["D"])
    exe = Path(os.environ["NILC_CLI"])
    with tempfile.TemporaryDirectory(dir=root / "state") as work:
        work = Path(work)
        source = work / "source.parquet"
        pq.write_table(examples(), source, row_group_size=2)

        def extract(name, *flags):
            dest = work / name
            run = subprocess.run(
                [
                    exe,
                    "extract",
                    "--input",
                    source,
                    "--output",
                    dest,
                    "--profile",
                    "core",
                    "--models",
                    root / "models",
                    "--threads",
                    "4",
                    *flags,
                ],
                text=True,
                capture_output=True,
                env={**os.environ, "NILC_RANK_TRACE": "1"},
                check=True,
            )
            return pq.read_table(dest), run.stderr

        actual, trace = extract("adaptive", "--prefetch", "1")
        strict, _ = extract(
            "reference",
            "--span-solver",
            "reference",
            "--batch-size",
            "1",
            "--prefetch",
            "0",
        )
        assert actual[0].equals(examples()[0])
        assert actual.num_columns == 146 and actual.column_names == strict.column_names
        for name in actual.column_names:
            assert actual[name].equals(strict[name]), name
        assert actual["sentences"][0].as_py() == 306
        assert "checked 306 0 5" in trace, trace
        print("core dynamic single precision, ordered batch and reference ok")


if __name__ == "__main__":
    main()
