"""Checks on small invented TEI records. No Carolina download required."""

import gzip
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/validation"))

import carolina
import overlap


class Panels(unittest.TestCase):
    def setUp(self):
        dst = tempfile.TemporaryDirectory()
        self.addCleanup(dst.cleanup)
        self.root = Path(dst.name)
        self.path = self.root / "corpus/synthetic/pt-BR/test.xml.gz"
        self.path.parent.mkdir(parents=True)
        self.relative = str(self.path.relative_to(self.root))

    def save(self, body):
        records = []
        for i, langs in enumerate((["pt-BR"], ["pt"], ["pt-BR", "pt"], [])):
            languages = "".join(f'<language ident="{lang}"/>' for lang in langs)
            records.append(f"""
                <TEI><teiHeader>
                 <fileDesc><titleStmt><title>d{i}</title></titleStmt>
                   <sourceDesc><biblFull><fileDesc><titleStmt>
                     <title><name>Obra</name><media url="https://www.github.com/lab/repo/dir"/></title>
                     <author>Equipe</author></titleStmt></fileDesc></biblFull></sourceDesc>
                 </fileDesc>
                 <profileDesc><langUsage>{languages}</langUsage>
                   <textClass><catRef scheme="#Domain" target="#other"/>
                      <catRef scheme="#Source_typology" target="#GENRE"/></textClass>
                 </profileDesc>
                </teiHeader><text><body>{body}</body></text></TEI>
            """)
        xml = (
            '<teiCorpus xmlns="http://www.tei-c.org/ns/1.0">'
            + "".join(records)
            + "</teiCorpus>"
        )
        self.path.write_bytes(gzip.compress(xml.encode()))
        return (
            self.root,
            self.relative,
            hashlib.sha256(self.path.read_bytes()).hexdigest(),
        )

    def test_read(self):
        job = self.save("<p>Nós <hi>e</hi> você &amp; eu.</p><p/><p>Oi!</p>")
        rows, counts = carolina.inventory(job)
        self.assertEqual(counts, {"pt-BR": 1, "pt": 1, "pt-BR,pt": 1, "?": 1})
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(
            (row["uid"], row["paras"], row["source"], row["genre"]),
            ("d0", 3, "github.com/lab/repo", "GENRE"),
        )
        text = "Nós e você & eu.\n\nOi!"
        self.assertEqual(row["length"], len(text))
        self.assertEqual(carolina.extract((self.path, {0: row})), {"d0": text})
        data = overlap.citation((self.path, {0: row}))
        self.assertEqual(data["d0"]["title"], overlap.digest("obra"))
        self.assertEqual(data["d0"]["bibliography"], overlap.digest("obra\0equipe"))
        self.assertRaises(
            ValueError, carolina.extract, (self.path, {0: {**row, "text_sha": "wrong"}})
        )
        self.assertRaises(ValueError, carolina.inventory, (*job[:2], "wrong"))
        self.assertRaises(ValueError, carolina.validate, "main", rows)

    def test_lost_text(self):
        for s in (
            "início<p>abc</p>",
            "<p>abc</p>resto",
            "<div><p>abc</p><p>x</p></div>",
            "<div>início<p>abc</p></div>",
        ):
            with self.subTest(s=s):
                self.assertRaises(ValueError, carolina.inventory, self.save(s))

    def test_repeated_text(self):
        texts = {
            "a": "a b",
            "b": overlap.fold(" A \nB "),
            "c": " ".join(str(i) for i in range(50)),
        }
        texts["d"] = texts["c"] + " final"
        texts["e"] = "totalmente diferente"
        rows = {
            k: {"folded": overlap.digest(v), "title": None, "bibliography": None}
            for k, v in texts.items()
        }
        results = list(overlap.pairs(rows, texts))
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["same"], ["folded"])
        self.assertTrue(results[1]["close"])


if __name__ == "__main__":
    unittest.main()
