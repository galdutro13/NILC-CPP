"""LSA controls with known geometry. Only a temporary model is replaced."""

import itertools
import math
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(os.environ["D"])
EXE = Path(os.environ.get("NILC_CLI", ROOT / "build/nilc-cpp"))


class Semantic(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.models = self.dir / "models"
        self.models.mkdir()
        for source in (ROOT / "models").iterdir():
            if source.name not in ("lsa.words", "lsa.vec"):
                (self.models / source.name).symlink_to(source.resolve())

    def vectors(self, words):
        matrix = np.zeros((len(words), 300), dtype="<f8")
        for i, vec in enumerate(words.values()):
            matrix[i, : len(vec)] = vec
        (self.models / "lsa.words").write_text("\n".join(words) + "\n", encoding="utf8")
        matrix.tofile(self.models / "lsa.vec")

    def runs(self, cases, solvers=("adaptive",)):
        src, out = self.dir / "sources", self.dir / "output"
        ids = [str(i) for i in range(len(cases))]
        pq.write_table(pa.table({"document_id": ids, "text": list(cases)}), src)
        for mode, solver in itertools.product(("core", "full"), solvers):
            with self.subTest(mode=mode, solver=solver):
                out.unlink(missing_ok=True)
                subprocess.run(
                    [
                        EXE,
                        "extract",
                        "--models",
                        self.models,
                        "--input",
                        src,
                        "--output",
                        out,
                        "--threads",
                        "2",
                        "--profile",
                        mode,
                        "--span-solver",
                        solver,
                    ],
                    check=True,
                    env=dict(os.environ, NILC_VERIFY_PAIRS="1"),
                )
                rows = pq.read_table(out).to_pylist()
                self.assertEqual([r["document_id"] for r in rows], ids)
                for row, (text, checks) in zip(rows, cases.items(), strict=True):
                    for metric, value in checks.items():
                        with self.subTest(text=text[:40], metric=metric):
                            self.assertEqual(row[metric], round(value, 5))

    def test_all_pairs(self):
        self.vectors({"azul": [1], "verde": [0, 1], "i\u0307x": [1], "zero": [0]})
        cases = {}
        for a, b in itertools.product((" ", "\n"), repeat=2):
            for first in ("Azul", "İx"):
                cases[f"{first}.{a}AZUL.{b}Verde."] = dict(
                    sentences=3,
                    lsa_all_mean=1 / 3,
                    lsa_all_std=math.sqrt(2) / 3,
                    lsa_adj_mean=0.5,
                    lsa_adj_std=0.5,
                )
        for n in (1, 2, 13, 14, 19):
            cases["\n".join(["Azul."] * n)] = dict(
                lsa_all_mean=int(n > 1),
                lsa_all_std=0,
            )
        cases["Azul.\nZero.\nAzul."] = dict(
            lsa_all_mean=1 / 3,
            lsa_all_std=math.sqrt(2) / 3,
        )
        self.runs(cases)


if __name__ == "__main__":
    unittest.main()
