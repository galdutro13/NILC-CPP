"""Change small copies of lexical resources, leaving all production files intact."""

import json
import math
import os
import statistics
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

    def test_operator_prefix(self):
        # Isolate length from POS assignment. Leave punctuation intact.
        config = json.loads((self.models / "config.json").read_text())
        config["tags"] = ["PU" if t == "PU" else "KS" for t in config["tags"]]
        self.replace("config.json", json.dumps(config))
        patterns = json.loads((self.models / "patterns.json").read_text())["patterns"]
        patterns["logic_operators"] = [
            [["desde", "KS"], ["que", "KS"]],
            [["a", "KS"], ["não", "KS"], ["ser", "KS"], ["que", "KS"]],
            [["caso", "KC"]],
            [["se", "KS"]],
        ]
        self.patterns(patterns=patterns)
        rows = self.scores(
            [
                "desde",
                "desde que",
                "desde.",
                "Eu desde que",
                "a",
                "a não",
                "a não ser",
                "a não ser que",
                "desde. Que",
                "caso",
                "se",
                "se desde",
            ]
        )
        self.assertEqual(
            [r["logic_operators"] for r in rows],
            [0, 0.5, 0, 0.33333, 0, 0, 0, 0.25, 0, 0, 1, 0.5],
        )

    def test_all_tagged_operator_prefixes(self):
        # Keep the real inventory. Only control the POS labels. The two
        # expressions starting with "a" share one incomplete prefix.
        config = json.loads((self.models / "config.json").read_text())
        config["tags"] = ["PU" if t == "PU" else "KS" for t in config["tags"]]
        self.replace("config.json", json.dumps(config))
        entries = json.loads((self.models / "patterns.json").read_text())["patterns"]
        rules = [p for p in entries["logic_operators"] if len(p) > 1]
        self.assertTrue(all(tag == "KS" for rule in rules for _, tag in rule))
        phrases = [tuple(w for w, _ in rule) for rule in rules]
        prefixes = sorted({p[:i] for p in phrases for i in range(1, len(p))})
        self.assertEqual((len(phrases), len(prefixes)), (11, 15))
        rows = self.scores([" ".join(p) for p in prefixes + phrases])
        for p, row in zip(prefixes + phrases, rows, strict=True):
            # "salvo se" and "exceto se" also contain the single operator "se".
            hits = int(p in phrases) + p.count("se")
            with self.subTest(expression=p):
                self.assertEqual(row["logic_operators"], round(hits / len(p), 5))
                self.assertEqual(row["negation_ratio"], 0)

    def test_none_tag(self):
        patterns = json.loads((self.models / "patterns.json").read_text())["patterns"]
        for first in ("PROAJD", "PROADJ"):
            patterns["logic_operators"] = [[["nenhum", [first, "PROSUB"]]]]
            self.patterns(patterns=patterns)
            rows = self.scores(["Nenhum aluno veio.", "Nenhum."])
            self.assertEqual([r["logic_operators"] for r in rows], [0.33333, 1])
        # Give the same network output a noun label to check the POS guard.
        config = json.loads((self.models / "config.json").read_text())
        tags = config["tags"]
        i, j = tags.index("N"), tags.index("PROADJ")
        tags[i], tags[j] = tags[j], tags[i]
        self.replace("config.json", json.dumps(config))
        self.assertEqual(self.scores(["Nenhum aluno veio."])[0]["logic_operators"], 0)

    def test_demonstrative_classes(self):
        rules = json.loads((self.models / "rules.json").read_text())
        for codes in [("sm", "sm", "sp"), ("ms", "as", "ap")]:
            for word, code in zip(("naquilo", "tal", "tais"), codes):
                rules["refs"][1][f"^{word}$"] = code
            self.replace("rules.json", json.dumps(rules))
            out = self.scores(
                [
                    "O gato. Naquilo.",
                    "A casa. Naquilo.",
                    "A casa e o gato. Tal.",
                    "As casas e os gatos. Tais.",
                ]
            )
            self.assertEqual(
                [r["demonstrative_pronoun_ratio"] for r in out], [1, 0, 2, 2]
            )

    def test_inventory(self):
        for easy, hard in [
            (
                ["\ufeffcomo", "ao passo que", "mas", "mas", "ao\tpasso que"],
                ["\ufeffmas", "como", "como"],
            ),
            (["mas", "ao passo que", "como"], ["como", "mas"]),
            ([" COMO ", "ao\u00a0passo que", "mas"], ["MAS", "como"]),
        ]:
            self.patterns(easy=easy, hard=hard)
            rows = self.scores(["como", "mas", "Ao passo que."])
            self.assertEqual(
                [
                    (r["easy_conjunctions_ratio"], r["hard_conjunctions_ratio"])
                    for r in rows
                ],
                [(1, 1), (1, 1), (0.33333, 0)],
            )

    def test_boundaries(self):
        self.patterns(easy=["mas", "antes que", "que"], hard=["desde que", "mas mas"])
        rows = self.scores(
            [
                "mas mas",
                "mas mas mas",
                "mas, mas",
                "antes. Que sim.",
                "antes que sim",
                "desde. Que ele veio.",
                "desde que ele veio.",
            ]
        )
        self.assertEqual(
            [
                (r["easy_conjunctions_ratio"], r["hard_conjunctions_ratio"])
                for r in rows
            ],
            [
                (1, 0.5),
                (1, 0.66667),
                (1, 0.5),
                (0.33333, 0),
                (0.66667, 0),
                (0.25, 0),
                (0.25, 0.25),
            ],
        )

    def test_degree(self):
        with (self.models / "nouns.tsv").open(encoding="utf8") as f:
            header = next(f)
        cases = [
            ("casa", "Afs", "A casa. Ela caiu.", 1),
            ("gato", "Dms", "O gato. Ele dorme.", 1),
            ("gatos", "Amp", "Os gatos. Eles dormem.", 1),
            ("casas", "Dfp", "As casas. Elas caíram.", 1),
            ("pai", "Xms", "O pai. Ele dorme.", 0),
            ("dia", "DAms", "O dia. Ele veio.", 0),
            ("livro", "Dsm", "O livro. Ele veio.", 0),
            ("carro", "ms", "O carro. Ele veio.", 1),
        ]
        self.replace(
            "nouns.tsv", header + "".join(f"{w}\t{code}\n" for w, code, _, _ in cases)
        )
        rows = self.scores([c[2] for c in cases])
        for col in ("adjacent_refs", "coreference_pronoun_ratio", "anaphoric_refs"):
            self.assertEqual([r[col] for r in rows], [c[-1] for c in cases])

    def test_hypernyms(self):
        with (self.models / "hyp.tsv").open(encoding="utf8") as f:
            header = next(f)
        self.replace("hyp.tsv", header + "dorme\t2\ndormir\t2\nquero\t0\ndormido\t3\n")
        # Zero participates in the mean. The missing verb does not.
        rows = self.scores(
            [
                "Dorme cedo.",
                "DORME cedo.",
                "Quero dormir.",
                "Procuro dormir.",
                "Ele tem dormido.",
            ]
        )
        self.assertEqual([r["hypernyms_verbs"] for r in rows], [2, 2, 1, 2, 3])

    def test_ambiguity(self):
        policy = (self.models / "delaf.tsv").open(encoding="utf8")
        with policy:
            header = next(policy)
        covered = {
            "V": ("Verbo", "canta"),
            "N": ("Substantivo", "gato"),
            "A": ("Adjetivo", "bonito"),
            "ADV": ("Advérbio", "ontem"),
        }
        forms = [("N", "ana"), ("ADV", "daí"), ("ADV", "também"), ("V", "chamado")]
        # The extra senses make an erroneous inclusion observable.
        self.replace(
            "tep.tsv",
            "".join(f"{w}\t{pos}\t4\n" for pos, w in covered.values())
            + "".join(f"{w}\t{covered[tag][0]}\t10\n" for tag, w in forms),
        )
        cases = [
            ("Ele canta e corre.", "verbs", 2, 4),
            ("O gato e o pai.", "nouns", 2, 4),
            ("O gato é bonito e feliz.", "adjectives", 2, 4),
            ("Ele chegou ontem e hoje.", "adverbs", 2, 4),
            ("Ana e Pedro.", "nouns", 5, 10),
            ("Daí ele saiu.", "adverbs", 10, 10),
            ("Ele também saiu.", "adverbs", 0, 0),
            ("Ele foi chamado.", "verbs", 0, 0),
            ("Ana e Pedro. Ele canta e corre. Ele canta e corre.", "verbs", 2, 6),
        ]
        for missing in (True, False):
            lemmas = [(tag, w) for tag, (_, w) in covered.items()] + forms
            if not missing:
                lemmas += [
                    ("V", "corre"),
                    ("N", "pai"),
                    ("A", "feliz"),
                    ("ADV", "hoje"),
                    ("N", "pedro"),
                ]
            self.replace(
                "delaf.tsv",
                header + "".join(f"{w}\t{tag}\t{w}\t1\n" for tag, w in lemmas),
            )
            results = self.scores([c[0] for c in cases])
            for (text, name, by_class, overall), row in zip(
                cases, results, strict=True
            ):
                with self.subTest(text=text, missing=missing):
                    self.assertEqual(row[name + "_ambiguity"], by_class)
                    self.assertEqual(row["content_words_ambiguity"], overall)

    def test_scores(self):
        names = "casa gato escola livro mesa janela mãe lua sol árvore cavalo pai flor".split()
        values = [-1, 2.5, 4, 5.5, 7, 10, 1]
        for limit in (2.5, 4, 5.5):
            values.extend([math.nextafter(limit, 0), math.nextafter(limit, 7)])
        self.replace(
            "psy.tsv",
            "".join(
                name + ("\t" + repr(x)) * 4 + "\n"
                for name, x in zip(names, values, strict=True)
            ),
        )
        batches = [list(range(6)), [0, 0, 5], *[[i] for i in range(len(names))], []]
        texts = [
            "\n".join("O " + names[i] + "." for i in batch) or "Um peixe."
            for batch in batches
        ]
        for row, batch in zip(self.scores(texts), batches, strict=True):
            xs = [min(7, max(1, values[i])) for i in batch]
            bounds = [1, 2.5, 4, 5.5, math.inf]
            counts = [
                sum(lo <= x < hi for x in xs) for lo, hi in zip(bounds, bounds[1:])
            ]
            self.assertEqual(sum(counts), len(xs))
            if len(xs) == 6:
                self.assertEqual(counts, [1, 1, 1, 3])
            for dim in (
                "idade_aquisicao",
                "concretude",
                "familiaridade",
                "imageabilidade",
            ):
                with self.subTest(dim=dim, batch=batch):
                    self.assertEqual(
                        row[dim + "_mean"], round(statistics.mean(xs), 5) if xs else 0
                    )
                    self.assertEqual(
                        row[dim + "_std"], round(statistics.pstdev(xs), 5) if xs else 0
                    )
                    for label, count in zip(("1_25", "25_4", "4_55", "55_7"), counts):
                        self.assertEqual(
                            row[f"{dim}_{label}_ratio"],
                            round(count / len(xs), 5) if xs else 0,
                        )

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
