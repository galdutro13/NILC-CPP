"""Generate regression texts for Python white space and embedded U+0000."""

import argparse
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq


def samples():
    items = {}
    for sep in map(chr, range(28, 32)):
        for i, t in enumerate(
            [
                "A casa é bo@a. Tudo passa.",
                "A@casa@fica@aqui.",
                "@A@casa.@\n@Depois veio a chuva.@",
                "Um.@Dois.@Três.",
            ]
        ):
            items[f"sep_{ord(sep)}_{i}"] = t.replace("@", sep)
    for i, t in enumerate(
        [
            "@",
            "O @.",
            "A ca@sa é boa.",
            "A casa é bo@a. Ela che@gou.",
            "O gato.\n@",
            "O gato.\nA casa@ existe.",
            "As crianças brincam alegremente@.",
            "Ontem, bonit@a e rapidamente@.",
            "Uma notícia!\\@",
            "Um texto normal.<x@> Valeu.",
            "Um texto. @?!",
            "Um teste.@ Outro teste.",
            "Vou falar@ agora.",
            "O @gato andou.\nO @gato ficou.",
            "O livro. @.",
            "@. O livro.",
            "A ca@sa. O gato. A casa.",
            "Uma casa. casas@ têm água.",
            "Ele anda@ devagar.",
            "Ela ficou feliz@.",
            "Um@ bom exemplo.",
            "a@ de e que",
            "Palav@ra",
            "Uma palavra. Um@ bom exemplo. Mais palavras.",
            "abc@ xyz@ sol@ de@ a@ e@.",
            "O texto anterior foi escrito. Aqui há um@ exemplo. Fim.",
        ]
    ):
        items[f"nul_{i}"] = t.replace("@", "\0")
    return pa.table({"document_id": list(items), "text": list(items.values())})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("output", type=Path)
    with p.parse_args().output.open("xb") as f:
        pq.write_table(samples(), f)
