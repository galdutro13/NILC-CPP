"""End-to-end numerical regressions. Run with D and NILC_CLI as in integration.py."""

import argparse
import os
import subprocess
import tempfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq


def fractions(**classes):
    return {
        f"{name}_{stat}": value
        for name, values in classes.items()
        for stat, value in zip(
            ("min", "max", "standard_deviation"), values, strict=True
        )
    }


LEXICAL = fractions(
    verbs=(0, 1 / 2, 1 / 4),
    pronouns=(0, 1 / 2, 1 / 4),
    nouns=(0, 1 / 3, 1 / 6),
    adjectives=(0, 1 / 3, 1 / 6),
    adverbs=(0, 1 / 3, 1 / 6),
    content_word=(1 / 2, 1, 1 / 4),
)

CASES = {
    24: [
        (s, dict(easy_conjunctions_ratio=easy, hard_conjunctions_ratio=hard))
        for s, easy, hard in [
            ("mas mas", 1, 0),
            ("mas mas mas", 1, 0),
            ("e e", 1, 0),
            ("antes. Que sim.", 1 / 3, 1 / 3),
            ("antes que sim", 2 / 3, 1 / 3),
            ("desde. Que ele veio.", 1 / 2, 0),
        ]
    ]
    + [
        ("Eu. " + "casa " * (n - 1), dict(personal_pronouns=ratio))
        for n, ratio in [(99, 1 / 99), (100, 1 / 100), (101, 1 / 200)]
    ],
    23: [
        (s, dict(easy_conjunctions_ratio=easy, hard_conjunctions_ratio=hard))
        for s, easy, hard in [
            ("como", 1, 1),
            ("Como", 1, 1),
            ("todavia", 0, 1),
            ("entretanto", 0, 1),
            ("ao passo que", 1 / 3, 1 / 3),
            ("uma vez que", 1 / 3, 2 / 3),
            ("sem que", 1, 0),
            ("tanto que", 1, 0),
            ("ademais", 0, 1),
            ("sem embargo", 0, 0.5),
            ("de forma que", 1 / 3, 1 / 3),
        ]
    ],
    19: [
        (s, dict(demonstrative_pronoun_ratio=value))
        for s, value in [
            ("O gato. O mesmo.", 1),
            ("A casa. A mesma.", 1),
            ("Os gatos. Os mesmos.", 1),
            ("As casas. As mesmas.", 1),
            ("O gato. O próprio.", 1),
            ("A casa. A própria.", 1),
            ("Os gatos. Os próprios.", 1),
            ("As casas. As próprias.", 1),
            ("A casa. A MESMA.", 1),
            ("A casa. A mesma e este.", 0.5),
            ("A casa. A mesma casa.", 0),
            ("A casa. A mesma Maria.", 0),
            ("O gato. O próprio gato.", 0),
            ("A casa. A mesma, então.", 1),
            ("A casa. A, mesma.", 0),
            ("A casa. A\nmesma.", 0),
            ("A casa. A.", 0),
            ("A casa. O mesma.", 0),
            ("A casa. A mesma rua e este.", 0),
            ("A casa. A mesma rua e esta.", 1),
            ("A casa e a casa. A mesma e o mesmo.", 1),
            ("A mesma.", 0),
        ]
    ],
    18: [
        (s, dict(demonstrative_pronoun_ratio=value))
        for s, value in [
            ("A casa. Tal.", 1),
            ("O gato. Tal gato.", 1),
            ("A casa e o gato. Tal.", 2),
            ("A casa e o gato. Tais.", 0),
            ("As casas e os gatos. Tais.", 2),
            ("O gato. Naquilo.", 1),
            ("A casa. Naquilo.", 0),
            ("O gato. Aquilo.", 1),
            ("A casa. Aquilo.", 0),
            ("A casa e o gato. NAQUILO.", 1),
            ("O gato. Tais e tal.", 0.5),
            ("Tal. O gato.", 0),
            ("A reunião terminou. Pensei naquilo.", 0),
        ]
    ],
    17: [
        (s, dict(oblique_pronouns_ratio=value))
        for s, value in [
            ("Ela viu-o.", 0.5),
            ("Ela viu-o ontem.", 0.5),
            ("Ela viu-o e chamou-o ontem.", 2 / 3),
            ("Ela viu-o. Chegou.", 0.5),
            ("Ela viu-o e chamou-o.", 2 / 3),
            ("Ela viu a casa.", 0),
            ("O homem saiu.", 0),
            ("Ele me viu.", 0.5),
            ("Ele se viu.", 0.5),
            ("Dizem que se vende.", 1),
            ("Se chover, vou.", 0),
            ("Falou com ele.", 1),
            ("Falou com, ele.", 0),
            ("Falou com.\nEle voltou.", 0),
            ("É hora de ele sair.", 1),
            ("É hora de eles saírem.", 1),
            ("Ela contar-lhe-á.", 0),
            ("Ela dir-lhe-ia.", 0),
            ("Far-se-á justiça.", 0),
            ("Ela mostrou-lhe.", 0.5),
            ("Ela viu-O.", 0.5),
            ("Ela dançou.", 0),
            ("A casa.", 0),
            ("Ele lembrou-se.", 0.5),
            ("Ouvi-o.", 1),
            ("Ontem vi-o.", 1),
            ("Ele se machucou.", 0.5),
            ("Ela disse: viu-o!", 0.5),
            ("Ele não me viu.", 0.5),
            ("Ela veio comigo.", 0),
            ("Nós nos vimos.", 0.5),
            ("Ele o viu.", 0.5),
            ("Ela ouviu-o.", 0.5),
            ("O ex-noivo chegou.", 0),
            ("Ela disse-me toda a verdade.", 1 / 3),
            ("Ele viu-me e chamou-a.", 2 / 3),
            ("Podem vê-lo agora.", 1),
            ("Ela pode vê-lo.", 0.5),
            ("Eles viram-no.", 0.5),
            ("Ele se feriu.", 0.5),
            ("É o momento de ela falar.", 1),
        ]
    ],
    13: [
        (s, dict(logic_operators=value, negation_ratio=0))
        for s, value in [
            ("desde", 0),
            ("desde que", 0.5),
            ("Desde que ele veio.", 0.25),
            ("desde\nQue sim.", 0),
            ("contanto", 0),
            ("a menos", 0),
            ("Se", 1),
            ("Ele veio desde", 0),
        ]
    ],
    9: [
        (text, dict(logic_operators=x, negation_ratio=0))
        for text, x in [
            ("Nenhum aluno veio.", 1 / 3),
            ("Nenhum.", 1),
            ("Nenhuma aluna veio.", 1 / 3),
            ("Nenhum homem.", 1 / 2),
            ("nenhum aluno veio", 1 / 3),
        ]
    ],
    22: [
        *[
            (s, dict(abstract_nouns_ratio=0.5, noun_ratio=0.5))
            for s in [
                "O PENSAMENTO.",
                "A CRIAÇÃO.",
                "A GARAGEM.",
                "A LEITURA.",
                "A DECISÃO.",
                "A INFÂNCIA.",
                "A RISADELA.",
                "A ALEGRIA.",
                "O pensamento.",
                "A criação.",
                "A alegria.",
                "A RISAdela.",
            ]
        ],
        ("Eles SÃO felizes.", dict(abstract_nouns_ratio=0, noun_ratio=0)),
        ("Ele dormiria.", dict(abstract_nouns_ratio=0, noun_ratio=0)),
        ("A BELEZA.", dict(abstract_nouns_ratio=0, noun_ratio=0.5)),
        (
            "O PENSAMENTO e a criação.",
            dict(abstract_nouns_ratio=2 / 5, noun_ratio=2 / 5),
        ),
    ],
    8: [
        (
            s,
            dict(
                first_person_pronouns=a,
                second_person_pronouns=b,
                third_person_pronouns=c,
                dialog_pronoun_ratio=d,
            ),
        )
        for s, a, b, c, d in [
            ("Eu você VOCÊS eles", 0.25, 0.5, 0.25, 0.75),
            ("você", 0, 1, 0, 1),
            ("vocês", 0, 1, 0, 1),
            ("Vocês chegaram.", 0, 1, 0, 1),
            ("VOCÊS", 0, 1, 0, 1),
            ("Tu e vós.", 0, 1, 0, 0.5),
            ("Ele e ela.", 0, 0, 1, 0),
            ("Nós.", 1, 0, 0, 0),
            ("O pai chegou.", 0, 0, 0, 0),
        ]
    ],
    20: [
        *[
            (
                text,
                dict(
                    adjacent_refs=expected,
                    anaphoric_refs=expected,
                    coreference_pronoun_ratio=expected,
                ),
            )
            for text, expected in [
                ("O gato. Ele dorme.", 1),
                ("O gatinho. Ele dorme.", 1),
                ("O gatão. Ele dorme.", 1),
                ("A casinha. Ela caiu.", 1),
                ("Os gatinhos. Eles dormem.", 1),
                ("As casinhas. Elas caíram.", 1),
                ("O gatinho. Ela dorme.", 0),
                ("O gatinho. Eles dormem.", 0),
                ("O gatinho e o gatinho. Ele dorme.", 2),
                ("O gatinho. Ele e ela.", 0.5),
                ("Ele dorme.", 0),
            ]
        ],
        ("O gatinho. Este dorme.", dict(demonstrative_pronoun_ratio=1)),
        *[
            (
                "O gatinho. " + "Hoje. " * (distance - 1) + "Ele dorme.",
                dict(
                    adjacent_refs=int(distance == 1),
                    coreference_pronoun_ratio=int(distance == 1),
                    anaphoric_refs=int(distance <= 5),
                ),
            )
            for distance in (1, 2, 5, 6)
        ],
    ],
    21: [
        (s, dict(hypernyms_verbs=score))
        for s, score in [
            ("Dorme cedo.", 2),
            ("dorme cedo.", 2),
            ("DORME cedo.", 2),
            ("Quero dormir.", 1),
            ("quero dormir.", 1),
            ("Procuro dormir.", 1.5),
            ("Quero.", 0),
            ("Ele tem dormido.", 1),
            ("Ele foi amado.", 0.5),
            ("O pai.", 0),
        ]
    ],
    16: [
        (s, dict(nouns_ambiguity=by_noun, content_words_ambiguity=covered))
        for s, by_noun, covered in [
            ("casa", 4, 4),
            ("casa e gatinho", 2, 4),
            ("casa casa florpz", 8 / 3, 4),
            ("dia e zxy", 1, 2),
            ("O dia e o florpz.", 1, 2),
            ("O gato e o gatinho.", 0, 0),
            ("zxy", 0, 0),
            ("...", 0, 0),
        ]
    ],
    7: [
        # np.nan_to_num returns float64 for the psychological scores.
        # Each pair exercises an actual decimal midpoint in psy.tsv.
        ("agudo e convulsivo.", {"familiaridade_mean": 3.33756}),
        ("entusiasmado e artrite.", {"familiaridade_std": 0.71560}),
        ("extraordinário e revel.", {"imageabilidade_mean": 3.82432}),
        ("enroscado e herético.", {"imageabilidade_std": 0.85666}),
        ("imenso e típico.", {"concretude_mean": 3.79342}),
        ("articulatório e modesto.", {"concretude_std": 0.18774}),
        ("borrachudo e poeirento.", {"idade_aquisicao_mean": 6.66150}),
        ("classificação e omoplata.", {"idade_aquisicao_std": 0.27728}),
        (
            "mamãe abafador",
            dict(
                idade_aquisicao_mean=4,
                idade_aquisicao_std=3,
                idade_aquisicao_1_25_ratio=0.5,
                idade_aquisicao_55_7_ratio=0.5,
            ),
        ),
        ("abafador", dict(idade_aquisicao_mean=7, idade_aquisicao_55_7_ratio=1)),
        ("mamãe", dict(idade_aquisicao_mean=1, idade_aquisicao_1_25_ratio=1)),
        (
            "...",
            dict(
                idade_aquisicao_mean=0,
                idade_aquisicao_std=0,
                idade_aquisicao_1_25_ratio=0,
                idade_aquisicao_55_7_ratio=0,
            ),
        ),
    ],
    5: [
        *[
            (text, fractions(content_word=(2 / 3, 2 / 3, 0)))
            for text in ("O gato dorme", "O gato dorme.")
        ],
        *[
            (text, fractions(content_word=(0.5, 1, 0.25)))
            for text in ("Saiu. O pai.", "Saiu. O pai?!")
        ],
        ("Ele. Pai.", fractions(content_word=(0, 1, 0.5))),
        # Python min/max return a float. Multiplying by 1e5 before
        # rounding can create an artificial tie for 3/320.
        (
            "casa " * 3 + "de " * 317 + ".",
            fractions(content_word=(3 / 320, 3 / 320, 0)),
        ),
    ],
    6: [
        ("Ele veio.\nPai feliz hoje.", LEXICAL),
        *[
            (
                text,
                dict(
                    LEXICAL, sentences=3, sentence_length_min=0, sentence_length_max=3
                ),
            )
            for text in (
                "...\nEle veio.\nPai feliz hoje.",
                "Ele veio.\n...\nPai feliz hoje.",
                "Ele veio.\nPai feliz hoje.\n...",
            )
        ],
        *[(text, dict.fromkeys(LEXICAL)) for text in ("", "...", "!\n...")],
        (
            "Ele viu ontem uma casa bonita " + "de " * 314 + ".",
            {
                **fractions(
                    **dict.fromkeys(
                        ("adjectives", "verbs", "nouns", "adverbs", "pronouns"),
                        (1 / 320, 1 / 320, 0),
                    )
                ),
                "words": 320,
                "sentences": 1,
            },
        ),
        # NumPy std returns float64 and rounds the scaled product.
        (
            "Eu " + "casa " * 159 + ". " + "casa " * 160 + ".",
            fractions(pronouns=(0, 1 / 160, 0.00312)),
        ),
        ("Eu " + "casa " * 63 + ".", fractions(pronouns=(1 / 64, 1 / 64, 0))),
    ],
    3: [
        *[
            (s, dict(dalechall_adapted=0.0496))
            for s in ("de", "com", "em", "para", "ou", "se", "gatos", "gato")
        ],
        ("gato " * 19 + "xqzb", dict(dalechall_adapted=0.1579 * 5 + 0.0496 * 20)),
        (
            "gato " * 18 + "xqzb xqzb",
            dict(dalechall_adapted=0.1579 * 10 + 0.0496 * 20 + 3.6365),
        ),
    ],
    4: [
        *[
            (s, dict(dalechall_adapted=0.0496, simple_word_ratio=1))
            for s in ("Natal", "Páscoa", "Natal")
        ],
        *[
            (s, dict(dalechall_adapted=19.4761, simple_word_ratio=0))
            for s in ("natal", "NATAL", "tv")
        ],
        ("TV", dict(dalechall_adapted=0.0496, simple_word_ratio=0)),
        ("A terra natal.", dict(dalechall_adapted=9.04863, simple_word_ratio=0.5)),
        ("Feliz Natal!", dict(dalechall_adapted=0.0992, simple_word_ratio=1)),
    ],
    15: [
        ("O jogo. Eu jogo.", dict(stem_ovl=0, adj_stem_ovl=0)),
        ("Eu jogo. Ele joga.", dict(stem_ovl=1, adj_stem_ovl=1)),
        ("O jogo. O jogo.", dict(stem_ovl=1, adj_stem_ovl=1)),
        ("Eu jogo. Jogar.", dict(stem_ovl=1, adj_stem_ovl=1)),
        ("O jogo. Jogar.", dict(stem_ovl=0, adj_stem_ovl=0)),
    ],
    1: [
        (s, dict(positive_words=pos, negative_words=neg))
        for s, pos, neg in [
            ("jamais", 0, 0),
            ("descobriu", 0, 0),
            ("rapaz", 0, 0),
            ("feliz", 1, 0),
            ("feliz feliz", 1, 0),
            ("alegria", 1, 0),
            ("afronta", 1, 1),
            ("A paz!", 0.5, 0),
            ("A dor.", 0, 0.5),
            ("...", 0, 0),
            ("feliz2026", 0, 0),
            ("alegrou-se", 0, 0),
            ("alegrando-se", 1, 0),
            ("felizíssima", 1, 0),
        ]
    ],
    2: [
        (s, dict(positive_words=pos, negative_words=neg))
        for xs, pos, neg in [
            (("paz", "Paz", "PAZ"), 1, 0),
            (("dor", "Dor", "DOR"), 0, 1),
            (("emoção", "EMOÇÃO", "Emoção"), 1, 0),
        ]
        for s in xs
    ],
    14: [
        ("c", dict(cw_freq=552327, min_cw_freq=552327)),
        ("ex", dict(cw_freq=27, min_cw_freq=27)),
        ("casa", dict(cw_freq=350476, min_cw_freq=350476)),
        ("c c", dict(cw_freq=552327, min_cw_freq=552327)),
        ("ex ex", dict(cw_freq=27, min_cw_freq=27)),
    ],
    29: [
        (
            "Brasil",
            dict(
                cw_freq_brwac=6.001,
                freq_brwac=6.001,
                min_cw_freq_brwac=6.001,
                min_freq_brwac=6.001,
            ),
        ),
        (
            "brasil",
            dict(
                cw_freq_brwac=3.768,
                freq_brwac=3.768,
                min_cw_freq_brwac=3.768,
                min_freq_brwac=3.768,
            ),
        ),
        (
            "O Brasil.",
            dict(
                cw_freq_brwac=6.001,
                freq_brwac=6.7155,
                min_cw_freq_brwac=6.001,
                min_freq_brwac=6.001,
            ),
        ),
        (
            "zzzzzzzzyy",
            dict(cw_freq_brwac=0, freq_brwac=0, min_cw_freq_brwac=0, min_freq_brwac=0),
        ),
    ],
    25: [
        ("[ONU] chegou.", dict(words=2)),
        ("5 < 6 e 7 > 3.", dict(words=7)),
        ("x<y e z>1.", dict(words=7)),
        ("Parte[...]final", dict(words=2)),
        ("casa•escola", dict(words=2)),
        ("A[...]()B", dict(words=2)),
        ("<subtitle>duas\nlinhas</subtitle>Uma.", dict(words=1, subtitles=1)),
    ],
    26: [
        ("Veja a pág. 26.", dict(sentences=1, words=4, punctuation_ratio=2 / 5)),
        ("Oi!", dict(sentences=1, words=1, punctuation_ratio=1 / 2)),
    ],
    27: [
        ("1.234.567,89", dict(punctuation_ratio=0)),
        (
            "Custou 1.000,50 reais.",
            dict(punctuation_ratio=1 / 4, punctuation_diversity=1),
        ),
        ("Em 2020, acabou.", dict(punctuation_ratio=2 / 5)),
    ],
    28: [
        ("- Oi - disse.", dict(punctuation_diversity=2 / 3)),
        ("— Oi — disse.", dict(punctuation_diversity=2 / 3)),
        ("- -", dict(punctuation_diversity=1 / 2, punctuation_ratio=1)),
        ("! " * 99, dict(punctuation_diversity=1 / 99)),
        ("! " * 100, dict(punctuation_diversity=1 / 100)),
        ("! " * 100 + "?", dict(punctuation_diversity=0.015)),
        ("Casa\u180e-escola.", dict(words=1, punctuation_ratio=1 / 2)),
        ("Casa-\u180eescola.", dict(words=1, punctuation_ratio=1 / 2)),
        (
            "Casa\u180e-\u180e-\u180eescola.",
            dict(words=1, punctuation_ratio=1 / 2, punctuation_diversity=1),
        ),
        ("Casa\u180e-escola\u180ecasa.", dict(words=1)),
        ("Casa\u180eescola.", dict(words=1, punctuation_ratio=1 / 2)),
        (
            "Saí de casa.\u180eCheguei à escola.",
            dict(sentences=1, words=5, punctuation_ratio=1 / 3),
        ),
        ("Casa!\u180eEscola?", dict(sentences=1)),
        (
            "De casa.\u180eaté a escola.",
            dict(sentences=1, words=4, punctuation_ratio=2 / 5),
        ),
        (
            "Saí de casa.\u180e\u180eCheguei à escola.",
            dict(sentences=1, words=5, punctuation_ratio=1 / 3),
        ),
        ("Dois casos\u180e100,00.", dict(words=2, punctuation_ratio=1 / 3)),
    ],
}


def check(profile, selected, cli, models):
    cases = {
        f"{i}-{j}": (text, expect)
        for i in selected
        for j, (text, expect) in enumerate(CASES[i])
    }
    with tempfile.TemporaryDirectory() as temp:
        source = Path(temp) / "cases.parquet"
        target = Path(temp) / "output.parquet"
        pq.write_table(
            pa.table(
                {"document_id": list(cases), "text": [x for x, _ in cases.values()]}
            ),
            source,
        )
        subprocess.run(
            [
                cli,
                "extract",
                "--input",
                source,
                "--output",
                target,
                "--models",
                models,
                "--profile",
                profile,
                "--threads",
                "3",
                "--batch-size",
                "7",
            ],
            check=True,
        )
        table = pq.read_table(target)
    assert table[0].to_pylist() == list(cases)
    failed = []
    total = 0
    for row in table.to_pylist():
        key = row["document_id"]
        text, expect = cases[key]
        for metric, value in expect.items():
            if metric not in row and profile == "core" and metric in FULL_ONLY:
                continue
            total += 1
            expected = None if value is None else round(value, 5)
            if row[metric] != expected:
                failed.append(
                    f"#{key} {text[:60]!r} {metric} got {row[metric]} expected {expected}"
                )
    for message in failed:
        print(message)
    print(f"{profile}: {total - len(failed)}/{total} checks")
    return not failed


FULL_ONLY = set(
    "dep_distance yngve frazier min_noun_phrase max_noun_phrase mean_noun_phrase std_noun_phrase".split()
)
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("issues", nargs="*", type=int)
    parser.add_argument("--profile", choices=("full", "core", "both"), default="both")
    args = parser.parse_args()
    scratch = Path(os.environ["D"])
    exe = os.environ.get("NILC_CLI", scratch / "build/nilc-cpp")
    profiles = ("core", "full") if args.profile == "both" else (args.profile,)
    ok = [
        check(p, args.issues or list(CASES), exe, scratch / "models") for p in profiles
    ]
    raise SystemExit(0 if all(ok) else 1)
