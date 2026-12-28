"""Exercise full model loading, token alignment, document-local and strict failures."""

import math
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

    def test_lx_format_separators(self):
        # The shared tokenizer keeps the word. The pinned Java LX tokenizer
        # splits it once more before escaping and building the tree.
        marks = "\u180e\u200b\u2060"
        forms = [f"Casa{mark}escola." for mark in [*marks, marks]]
        texts = forms + ["Casa escola.", "Casa \u200b escola.", *reversed(forms)]
        rows, _ = self.run_cli(texts)
        uncached, _ = self.run_cli(texts, NILC_NO_CACHE="1")
        core, _ = self.run_cli(texts, profile="core")
        for i, (row, raw, common) in enumerate(zip(rows, uncached, core, strict=True)):
            with self.subTest(index=i):
                self.assertEqual(row["lx_max_tokens"], 3)
                self.assertEqual(row["lx_trees"], 1)
                self.assertEqual([row[k] for k in LX], [1, 3.5, 2, 2, 2, 0])
                self.assertEqual([raw[k] for k in LX], [row[k] for k in LX])
                for k in ("words", "sentences", "punctuation_ratio"):
                    self.assertEqual(row[k], common[k])
                if texts[i] in forms:
                    self.assertEqual(row["words"], 1)
                    self.assertEqual(row["punctuation_ratio"], 0.5)
                    # Malt sees one word and the original punctuation.
                    self.assertEqual(row["dep_distance"], 0)

    def test_lx_soft_hyphen_retains_leaf(self):
        # U+00AD survives the reader used in the reference. In contrast
        # to U+180E, U+200B and U+2060, it is not a word boundary in LX.
        plain = "A escola."
        mark = "\u00ad"
        rows, err = self.run_cli(
            [plain, mark, mark * 4, "Casa.\n" + mark * 4 + "\n" + plain, plain]
        )
        self.assertNotIn("lx_incomplete", err)
        for row in rows[1:3]:
            self.assertEqual(row["words"], 1)
            self.assertEqual(row["lx_trees"], 1)
            self.assertEqual(row["lx_max_tokens"], 1)
            self.assertEqual([row[m] for m in LX], [0, 2.5, 1, 1, 1, 0])
            self.assertEqual(row["dep_distance"], 0)
        self.assertEqual(rows[3]["lx_trees"], 3)
        self.assertEqual([rows[3][m] for m in LX], [0.5, 2.5, 1, 2, 1.33333, 0.4714])
        self.assertEqual([rows[0][m] for m in LX], [rows[-1][m] for m in LX])

    def test_lx_repeated_symbol_is_one_terminal(self):
        # A repeated plus sign is a single input token even when it is
        # longer in characters than the LX limit in terminals.
        symbol = "+" * 1528
        rows, _ = self.run_cli([symbol, "Ana foi para a escola " + symbol])
        for row, size in zip(rows, [1, 6], strict=True):
            self.assertEqual(row["lx_max_tokens"], size)
            self.assertEqual(row["lx_trees"], 1)
            self.assertEqual(row["lx_omitted"], 0)
            self.assertTrue(all(math.isfinite(row[m]) for m in LX))
        self.assertEqual(rows[1]["yngve"], 0.83333)

    def test_lx_empty_after_split(self):
        plain = "A escola."
        rows, err = self.run_cli(
            [plain, "\u180e", "Casa.\n\u200b\nA escola.", "\u2060", plain]
        )
        for i in (1, 2, 3):
            self.assertEqual([rows[i][k] for k in LX], [None] * 6)
            self.assertEqual(rows[i]["lx_trees"], 2 if i == 2 else 0)
            self.assertEqual(rows[i]["lx_omitted"], 0)
            self.assertIsNotNone(rows[i]["dep_distance"])
            self.assertIn(f"row {i + 1} lx_limit=0 lx_incomplete=1", err)
        self.assertEqual([rows[0][k] for k in LX], [rows[-1][k] for k in LX])
        self.run_cli([plain, "\u2060", plain], success=False, NILC_STRICT_LX="1")

    def test_lx_limit_after_split(self):
        # A single Penn token with 699 Java leaves, plus the final period.
        text = "\u200b".join(["casa"] * 699) + "."
        rows, err = self.run_cli([text])
        self.assertEqual(rows[0]["words"], 1)
        self.assertEqual(rows[0]["lx_max_tokens"], 700)
        self.assertEqual(rows[0]["lx_omitted"], 1)
        self.assertEqual([rows[0][k] for k in LX], [None] * 6)
        self.assertIn("row 1 lx_limit=1 lx_incomplete=0", err)

    def test_incomplete(self):
        long = " ".join(["casa"] * 700) + "."
        plain = "A menina leu o livro."
        rows, err = self.run_cli([plain, "", plain + "\n" + long, long, plain])
        for i in (2, 3):
            self.assertEqual(rows[i]["lx_omitted"], 1)
            self.assertEqual(rows[i]["lx_trees"], int(i == 2))
            self.assertEqual(rows[i]["lx_max_tokens"], 701)
            self.assertEqual([rows[i][key] for key in LX], [None] * 6)
            self.assertIsNotNone(rows[i]["dep_distance"])
            self.assertEqual(rows[i]["words"], 700 + (5 if i == 2 else 0))
        self.assertEqual([rows[0][key] for key in LX], [rows[4][key] for key in LX])
        self.assertNotIn("casa", err)
        self.assertIn("row 3", err)
        self.assertIn("row 4", err)
        self.assertNotIn("row 2", err)
        self.run_cli([plain, plain, long], success=False, NILC_STRICT_LX="1")

    def test_truncated(self):
        target = self.models / "univ.tsv"
        with target.open("rb") as f:
            header = f.readline()
        target.unlink()
        target.write_bytes(header)
        self.run_cli(["O gato dorme."], success=False)
        rows, _ = self.run_cli(["O gato dorme."], profile="core")
        self.assertEqual(rows[0]["words"], 3)

    def damaged(self, name, change):
        target = self.models / name
        content = (ROOT / "models" / name).read_bytes()
        replacement = change(content)
        self.assertNotEqual(content, replacement)
        target.unlink()
        target.write_bytes(replacement)

    def test_malformed(self):
        def replace_part(data, field, value, row=1):
            lines = data.split(b"\n", row + 1)
            fields = lines[row].split(b" ")
            fields[field] = value
            lines[row] = b" ".join(fields)
            return b"\n".join(lines)

        for name, change in [
            ("univ.tsv", lambda data: replace_part(data, 1, b"NaN")),
            ("univ.tsv", lambda data: data.replace(b"\t0 ", b"\t19 ", 1)),
            ("malt.tsv", lambda data: replace_part(data, 3, b"inf")),
            ("malt.tsv", lambda data: replace_part(data, 0, b"23")),
            ("malt.tsv", lambda data: replace_part(data, 2, b"-1")),
            ("malt.tsv", lambda data: data.rsplit(b"\n", 2)[0] + b"\n"),
            ("malt.sym", lambda data: data.rsplit(b"\n", 3)[0] + b"\n"),
            ("lx.model", lambda data: data.rsplit(b"\n", 2)[0] + b"\n"),
            ("lx.model", lambda data: data.replace(b"-Infinity", b"NaN", 1)),
        ]:
            with self.subTest(name=name):
                self.damaged(name, change)
                try:
                    err = self.run_cli(["O gato dorme."], success=False)
                    self.assertIn(name, err)
                finally:
                    target = self.models / name
                    target.unlink()
                    target.symlink_to((ROOT / "models" / name).resolve())

    def test_local_dependency(self):
        # Inject a finite feature whose exponential overflows only for 'casa'.
        texts = ["A menina leu o livro.", "A casa.", "A casa.\n" + "casa " * 700 + "."]
        expected, _ = self.run_cli(texts)

        def overflow(data):
            import re

            return re.sub(rb"(?m)^(w=casa\t\d+ )[^ ]+", rb"\g<1>1e300", data)

        self.damaged("univ.tsv", overflow)
        actual, err = self.run_cli(texts)
        self.assertIn("row 2", err)
        self.assertNotIn("row 1", err)
        for i, (a, b) in enumerate(zip(actual, expected, strict=True)):
            if i:
                self.assertIsNone(a["dep_distance"])
                self.assertIsNotNone(b["dep_distance"])
                b["dep_distance"] = None
            for k, v in b.items():
                if isinstance(v, float) and math.isnan(v):
                    self.assertIsInstance(a[k], float, k)
                    self.assertTrue(math.isnan(a[k]), k)
                else:
                    self.assertEqual(a[k], v, k)
        self.assertTrue(all(actual[2][k] is None for k in LX))
        self.run_cli(texts, success=False, NILC_STRICT_LX="1")

    def test_limits(self):
        for limit, flags in [(699, {}), (729, {"NILC_EXTENDED_LX": "1"})]:
            texts = [" ".join(["casa"] * (n - 1)) + "." for n in (limit, limit + 1)]
            rows, err = self.run_cli(texts, **flags)
            self.assertEqual([r["lx_max_tokens"] for r in rows], [limit, limit + 1])
            self.assertEqual([r["lx_trees"] for r in rows], [1, 0])
            self.assertEqual([r["lx_omitted"] for r in rows], [0, 1])
            self.assertTrue(all(rows[0][k] is not None for k in LX))
            self.assertTrue(all(rows[1][k] is None for k in LX))
            self.assertIn("row 2", err)
            self.assertNotIn("row 1", err)


if __name__ == "__main__":
    unittest.main()
