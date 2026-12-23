"""Separate raw and lowercased LSA length filters in the trusted reference."""

import os
import pathlib

import pyarrow as pa
import pyarrow.parquet as pq

texts = []
for token in ["İa", "aİ", "İİ", "İ", "Áİ", "İé", "𐌀İ", "AİA", "i̇a", "AA"]:
    for sep in [" ", "\n", "\n\n"]:
        texts.append(
            sep.join(
                [
                    f"O barco {token} chegou.",
                    "A casa caiu.",
                    f"A luz {token} acendeu.",
                    "Ele viu o sol.",
                ]
            )
        )
    texts.append(f"Amor. Amor {token}. Vida.\nEsperança {token}. Mar. Luz.")
    texts.append(
        f"Mar {token}. Mais {token}. Menos {token}.\nCéu.\nRios.\nOutra cidade."
    )
    texts.append(f"Mar {token}.\nÁgua.\n{token} sol.")
pq.write_table(
    pa.table({"document_id": [str(i) for i in range(len(texts))], "text": texts}),
    pathlib.Path(os.environ["D"]) / "data/p2length.parquet",
)
