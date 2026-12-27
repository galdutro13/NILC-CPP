"""Opt-in variants change just one ratio, including for repeated cache keys."""

import math
import os
import subprocess
import tempfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

D = Path(os.environ["D"])
exe = Path(os.environ.get("NILC_CLI", D / "build/nilc-cpp"))
sentences = [
    "Ela contar-lhe-á.",
    "Ela dir-lhe-ia.",
    "É hora de ele sair.",
    "É hora de eles saírem.",
    "Falou com ele.",
    "Ela viu-o e chamou-o ontem.",
    "Ele se viu.",
    "Ela viu-o.",
    "É hora de ele sair. Ela contar-lhe-á.",
    "O ex-noivo chegou.",
    "Falou com. Ele voltou.",
]
cases = {
    None: [0, 0, 1, 1, 1, 0.66667, 0.5, 0.5, 0.5, 0, 0],
    "mesoclisis": [0.5, 0.5, 1, 1, 1, 0.66667, 0.5, 0.5, 0.66667, 0, 0],
    "infinitive": [0, 0, 0, 0, 1, 0.66667, 0.5, 0.5, 0, 0, 0],
    "both": [0.5, 0.5, 0, 0, 1, 0.66667, 0.5, 0.5, 0.33333, 0, 0],
}
metric = "oblique_pronouns_ratio"
with tempfile.TemporaryDirectory() as temp:
    directory = Path(temp)
    source = directory / "in"
    texts = sentences + sentences[::-1]
    pq.write_table(
        pa.table({"document_id": list(map(str, range(len(texts)))), "text": texts}),
        source,
    )
    for mode, expected in cases.items():
        dest = directory / str(mode)
        command = [
            exe,
            "extract",
            "--input",
            source,
            "--output",
            dest,
            "--models",
            D / "models",
            "--profile",
            "core",
            "--threads",
            "2",
            "--batch-size",
            "5",
        ]
        if mode:
            command += ["--experimental-obliques", mode]
        subprocess.run(command, check=True, env=dict(os.environ, NILC_VERIFY_WORDS="1"))
        rows = pq.read_table(dest).to_pylist()
        actual = [r[metric] for r in rows]
        assert actual == expected + expected[::-1], (mode, actual)
        if mode is None:
            baseline = rows
        for row, control in zip(rows, baseline, strict=True):
            for k, x in control.items():
                if k == metric:
                    continue
                y = row[k]
                assert x == y or (
                    isinstance(x, float) and math.isnan(x) and math.isnan(y)
                ), (mode, k, x, y)
    command[-1] = "unknown"
    command[5] = directory / "invalid"
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    assert result.returncode and "oblique" in result.stderr and not command[5].exists()
print("oblique variants ok")
