"""Synthetic parser edge cases for the offline reference and native CLI."""

import pathlib, os
import pyarrow as pa
import pyarrow.parquet as pq

cases = [
    "Hoje € dez.",
    "Amanhã € € vinte.",
    "Ontem € € € trinta.",
    "Hoje € e € de novo.",
    "€ cinco.",
    "Era ¼, ½, ¾, ⅓ ou ⅔ do total?",
    "Foram usados 7 01/09 na tabela.",
    "De 7 01/09/2015 até agora.",
    "Modelos 700/\xad800/\xad900 novos.",
    "Hoje 10 ¤ e 5 ₠.",
    "Conta ¤ ₠ fim. Outra sentença.",
    "São 12 de agosto de 2022, segunda-feira.",
]
data = pa.table(dict(document_id=[f"case{i}" for i in range(len(cases))], text=cases))
pq.write_table(
    data, pathlib.Path(os.environ["D"]) / "data" / "unicode.parquet", compression="zstd"
)
