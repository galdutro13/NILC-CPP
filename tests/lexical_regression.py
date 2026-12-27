"""Change small copies of lexical resources, leaving all production files intact."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(os.environ["D"])
EXE = Path(os.environ.get("NILC_CLI", ROOT / "build/nilc-cpp"))


class Lexical(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.models = self.dir / "models"
        self.models.mkdir()
        for source in (ROOT / "models").iterdir():
            (self.models / source.name).symlink_to(source.resolve())

    def replace(self, name, text):
        target = self.models / name
        target.unlink()
        target.write_text(text, encoding="utf8")

    def patterns(self, **changes):
        data = json.loads((self.models / "patterns.json").read_text(encoding="utf8"))
        data.update(changes)
        self.replace("patterns.json", json.dumps(data, ensure_ascii=False))

    def scores(self, texts):
        source = self.dir / "cases"
        dest = self.dir / "values"
        names = list(map(str, range(len(texts))))
        pq.write_table(pa.table({"document_id": names, "text": texts}), source)
        subprocess.run(
            [
                EXE,
                "extract",
                "--input",
                source,
                "--output",
                dest,
                "--models",
                self.models,
                "--profile",
                "core",
                "--threads",
                "1",
                "--batch-size",
                "4",
            ],
            check=True,
            env=dict(os.environ, NILC_VERIFY_RULES="1", NILC_VERIFY_WORDS="1"),
        )
        rows = pq.read_table(dest).to_pylist()
        self.assertEqual([row["document_id"] for row in rows], names)
        dest.unlink()
        return rows

    def test_direct_form(self):
        self.patterns(simple=["eu", "jogo"])
        rows = self.scores(["Eu jogo.", "O jogo.", "Eu jogo."])
        for i in (0, 2):
            self.assertEqual(rows[i]["dalechall_adapted"], 0.0992)
            self.assertEqual(rows[i]["simple_word_ratio"], 0)
        self.assertEqual(rows[1]["simple_word_ratio"], 1)

    def test_capital(self):
        self.patterns(simple=["Natal", "TV", "Jogo"])
        texts = ["Natal", "natal", "NATAL", "TV", "tv", "Eu Jogo."]
        rows = self.scores(texts + texts[::-1])
        expected = [
            (0.0496, 1),
            (19.4761, 0),
            (19.4761, 0),
            (0.0496, 0),
            (19.4761, 0),
            (11.6307, 0),
        ]
        self.assertEqual(
            [(r["dalechall_adapted"], r["simple_word_ratio"]) for r in rows],
            expected + expected[::-1],
        )

    def test_affect(self):
        for wildcard, literal in [
            ("[A-Za-z]*", "bem-estar"),
            (r"[^\W\d_]*", r"bem\-estar"),
        ]:
            self.patterns(
                positive=["a", "feliz", "feliz" + wildcard, "fel" + wildcard, literal],
                negative=["feliz", "a", "a"],
            )
            texts = [
                "a casa.",
                "feliz",
                "felizíssima",
                "feliz2",
                "bem-estar",
                "infeliz",
                "feliz-se",
                "a casa.",
                "A casa.",
                "BEM-ESTAR",
                "FELIZ",
            ]
            actual = self.scores(texts)
            self.assertEqual(
                [(row["positive_words"], row["negative_words"]) for row in actual],
                [
                    (0.5, 0.5),
                    (1, 1),
                    (1, 0),
                    (0, 0),
                    (1, 0),
                    (0, 0),
                    (0, 0),
                    (0.5, 0.5),
                    (0.5, 0.5),
                    (1, 0),
                    (1, 1),
                ],
            )


if __name__ == "__main__":
    unittest.main()
