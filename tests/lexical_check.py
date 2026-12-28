"""Recounts with hand-solvable cases and no production data."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/validation"))

from cohesion import overlap
from lexical_check import affect, lemmas, lexicon, matches, scores, tally


class LexicalChecks(unittest.TestCase):
    def test_overlap(self):
        import itertools
        import random

        gen = random.Random(13)
        self.assertEqual(overlap([["a", "a"], [], ["a"]]), (0.66667, 0))
        self.assertEqual(overlap([["a", "a"], ["a", "a"]]), (4, 4))
        for n in range(14):
            data = [gen.choices("aáb", k=gen.randrange(9)) for _ in range(n)]

            def direct(pairs):
                values = [sum(l == r for l in a for r in b) for a, b in pairs]
                return round(sum(values) / len(values), 5) if values else 0

            self.assertEqual(
                overlap(data),
                (
                    direct(itertools.combinations(data, 2)),
                    direct(itertools.pairwise(data)),
                ),
            )

    def test_anchors(self):
        entries = lexicon([r"bem\-estar", "feliz", r"amor[^\W\d_]*"])
        for x in ("bem-estar", "feliz", "amor", "amorável", "amorà"):
            self.assertTrue(affect(entries, x))
        for x in (
            "infeliz",
            "felizmente",
            "amor5",
            "amor²",
            "amor_a",
            "amoroso!",
            "xamor",
        ):
            self.assertFalse(affect(entries, x))

    def test_lemmas(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "delaf.tsv"
            path.write_text(
                "#nilc-delaf-v2\tpreferred\nfoi\tV\tser\t1\nfoi\tV\tir\t0\n"
            )
            choices = {("foi", "V"): "ser"}
            self.assertEqual(lemmas(path, choices), (choices, {"foi": "ir"}))
            self.assertRaises(ValueError, lemmas, path, {})
            self.assertRaises(ValueError, lemmas, path, {("foi", "V"): "ver"})

    def test_bins(self):
        result, n = scores([[x] * 4 for x in (0, 2.5, 4, 5.5, 8)])
        self.assertEqual(n, 8)
        self.assertEqual(result["concretude_mean"], 4.0)
        self.assertEqual(result["idade_aquisicao_55_7_ratio"], 0.4)
        self.assertEqual(result["imageabilidade_1_25_ratio"], 0.2)
        self.assertEqual(result["familiaridade_25_4_ratio"], 0.2)
        self.assertEqual(result["familiaridade_4_55_ratio"], 0.2)

    def test_psycholinguistic_midpoints(self):
        mean, _ = scores([[x] * 4 for x in (3.76169043376, 2.91343956624)])
        std, _ = scores([[x] * 4 for x in (6.52870269801, 5.97413269801)])
        self.assertEqual(round(mean["familiaridade_mean"], 5), 3.33756)
        self.assertEqual(round(std["idade_aquisicao_std"], 5), 0.27728)

    def test_count(self):
        model = {
            "selected": {("vão", "V"): "ir"},
            "default": {"vão": "ir", "natal": "natal"},
            "choices": {},
            "simple": {"vocês", "Natal", "ir"},
            "psy": {},
            "positive": lexicon(["natal"]),
            "negative": lexicon([]),
            "tep": {("ir", "Verbo"): 3},
            "hyp": {"vão": 0, "diz": 2},
            "freq": {"diz": 6, "vão": 2},
            "brwac": {"vão_v": 2, "natal_n": 4},
            "phrases": {"easy": {("e",)}, "hard": {("e", "e")}},
            "rules": {"logic_operators": [[["e", "KC"]]]},
        }
        sample = [
            [
                ("Vocês", "PROPESS"),
                ("vão", "V"),
                ("a", "PREP"),
                ("Natal", "N"),
                (".", "PU"),
            ],
            [("!", "PU")],
            [("E", "KC"), ("e", "KC"), ("diz", "V")],
        ]
        x, s = tally(sample, model)
        self.assertTrue(matches([["a", "PREP"]], [("a", "PREP")]))
        self.assertFalse(matches([["desde", "KS"], ["que", "KS"]], [("desde", "KS")]))
        self.assertEqual(s["words"], 7)
        self.assertEqual(s["case_sensitive"], 1)
        self.assertEqual(x["positive_words"], round(1 / 7, 5))
        self.assertEqual(x["simple_word_ratio"], round(2 / 3, 5))
        self.assertEqual(x["cw_freq_brwac"], 2)
        self.assertEqual(x["min_cw_freq_brwac"], 1)
        self.assertEqual(x["cw_freq"], round(8 / 3, 5))
        self.assertEqual(x["min_cw_freq"], 3)
        self.assertEqual(x["verbs_ambiguity"], 1.5)
        self.assertEqual(x["content_words_ambiguity"], 3)
        self.assertEqual(x["hypernyms_verbs"], 1)
        self.assertEqual(x["second_person_pronouns"], 1)
        self.assertEqual(x["logic_operators"], round(2 / 7, 5))
        self.assertEqual(x["easy_conjunctions_ratio"], round(2 / 7, 5))
        self.assertEqual(x["hard_conjunctions_ratio"], round(1 / 7, 5))
        self.assertEqual(
            x["dalechall_adapted"], round(0.1579 * 400 / 7 + 0.0496 * 7 / 3 + 3.6365, 5)
        )


if __name__ == "__main__":
    unittest.main()
