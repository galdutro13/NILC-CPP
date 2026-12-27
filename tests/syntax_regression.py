"""Exercise full model loading, token alignment, document-local and strict failures."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(os.environ["D"])
EXE = Path(os.environ.get("NILC_CLI", ROOT / "build/nilc-cpp"))
LX = (
    "yngve",
    "frazier",
    "min_noun_phrase",
    "max_noun_phrase",
    "mean_noun_phrase",
    "std_noun_phrase",
)


class Syntax(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.models = self.path / "models"
        self.models.mkdir()
        for f in (ROOT / "models").iterdir():
            (self.models / f.name).symlink_to(f.resolve())

    def run_cli(self, texts, *, profile="full", success=True, **flags):
        src = self.path / "input"
        dest = self.path / "output"
        pq.write_table(
            pa.table({"document_id": list(map(str, range(len(texts)))), "text": texts}),
            src,
        )
        cmd = [
            EXE,
            "extract",
            "--models",
            self.models,
            "--profile",
            profile,
            "--threads",
            "2",
            "--batch-size",
            "2",
            "--prefetch",
            "1",
            "--input",
            src,
            "--output",
            dest,
        ]
        if profile == "full":
            cmd += ["--audit", "1"]
        job = subprocess.run(
            cmd,
            env=dict(os.environ, **flags),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(job.returncode == 0, success, job.stderr[:300])
        if not success:
            self.assertFalse(dest.exists())
            self.assertFalse(list(self.path.glob("output.tmp.*")))
            return job.stderr
        data = pq.read_table(dest)
        dest.unlink()
        self.assertEqual(data[0].to_pylist(), list(map(str, range(len(texts)))))
        return data.to_pylist(), job.stderr

    def test_alignment(self):
        normal = "Calcule a+b. Ana dorme."
        texts = [
            normal,
            "A menina leu o livro.",
            normal,
            "Aceito e/ou.",
            "Item fim\\ .",
        ]
        rows, _ = self.run_cli(texts)
        self.assertEqual(rows[0]["lx_max_tokens"], 3)
        self.assertEqual([rows[0][key] for key in LX], [1, 4.5, 1, 1, 1, 0])
        self.assertEqual(rows[0]["dep_distance"], 1)
        self.assertEqual([rows[1][key] for key in LX], [1.66667, 5, 2, 2, 2, 0])
        self.assertEqual([rows[4][key] for key in LX], [1, 5, 1, 1, 1, 0])
        self.assertEqual(rows[3]["lx_max_tokens"], 3)
        uncached, _ = self.run_cli(texts, NILC_NO_CACHE="1")
        for a, b in zip(rows, uncached, strict=True):
            self.assertEqual([a[key] for key in LX], [b[key] for key in LX])


if __name__ == "__main__":
    unittest.main()
