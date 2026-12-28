"""Regressions for the LSA history transition after 300 sentences."""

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
        from controls import samples

        precision = examples()
        inputs = pa.concat_tables([precision, samples()])
        pq.write_table(inputs, source, row_group_size=2)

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
                env={
                    **os.environ,
                    "NILC_RANK_TRACE": "1",
                    "NILC_SPAN_REPORT": "1",
                    "NILC_VERIFY_QR": "1",
                },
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
        assert actual[0].equals(inputs[0]) and strict[0].equals(inputs[0])
        assert actual.num_columns == 146 and actual.column_names == strict.column_names
        for name in actual.column_names:
            assert actual[name][: len(precision)].equals(
                strict[name][: len(precision)]
            ), name
        for table in (actual, strict):
            cases = {row["document_id"]: row for row in table.to_pylist()}
            for sep in range(28, 32):
                row = cases[f"sep_{sep}_1"]
                assert row["words"] == 4 and row["sentences"] == 1
                assert row["cw_freq"] is not None
            # One and three sentences. Preserve the text and only propagate
            # the exception to metrics depending on the failed lookup.
            for key, count in [("nul_2", 4), ("nul_23", 7)]:
                row = cases[key]
                assert row["words"] == count and row["syllables_per_content_word"] > 0
                assert row["cw_freq"] is None and row["dalechall_adapted"] is None
                assert (row["stem_ovl"] is None) == (key == "nul_23")
        assert actual["sentences"][0].as_py() == 306
        # Independent outputs from NILC-Metrix a0d1f26 on examples().
        assert actual["lsa_span_mean"][:5].to_pylist() == [
            0.96927, 0.96615, 0.96650, 0.96712, 0.51383
        ]
        assert actual["lsa_span_std"][:5].to_pylist() == [
            0.14486, 0.15474, 0.15256, 0.15060, 0.21808
        ]
        # The all-known suffix now keeps the double QR result. It used to
        # schedule five SVD calls to reproduce the float32 reconstruction.
        assert "qr 306 1 1 " in trace and "checked 306 0 5" not in trace, trace
        print("core double projection, ordered batch and reference ok")


if __name__ == "__main__":
    main()
