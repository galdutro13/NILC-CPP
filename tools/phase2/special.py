"""Synthetic regression controls. No text or IDs from the measured corpora."""

from pathlib import Path
import os
import pyarrow as pa
import pyarrow.parquet as pq

words = [
    "İ",
    "İa",
    "BİS",
    "aİá",
    "aİİana",
    "AÇÚCAR",
    "Ã",
    "SOS",
    "€",
    "Ética",
    "Às",
    "A\u0301guas",
    "ΚΌΣΜΟΣ",
    "١٢٣٤٥٦٧٨٩",
    "💡",
    "ä",
    "—",
    "&",
    "Ç",
]
cases = [f"O nome {w} está na notícia." for w in words]
cases.extend(
    [
        "A defesa estava pronta. Defesa do estado.",
        "Ele bebe água. Ela bebe água. Bebem água.",
        "E e e e, se se se. Ao passo que ao passo que.",
        "Por isso que ele irá. Até que ela volte.",
        "A vida é bela! Vou para casa... Sim?",
        " ".join(words),
        "O gato correu. " * 34 + "Os gatos correm.",
        "O gato correu. " * 16 + "Ana gosta de gatos. " * 16,
        "O dia é lindo. O dia é lindo! O dia é lindo?",
        "Doc. 32, 12/04/2020. Às 13h30, 57,00%.",
        "O sol. A lua. " * 8 + "No céu.",
    ]
)
dst = Path(os.environ["D"]) / "data/p2special.parquet"
pq.write_table(
    pa.table(dict(document_id=[str(i) for i in range(len(cases))], text=cases)),
    dst,
    row_group_size=11,
)
