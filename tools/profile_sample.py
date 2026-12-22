"""Fixed random subsample of distinct token sequences from the dev trace."""

import os, json, pathlib, random

d = pathlib.Path(os.environ["D"])
items = list(
    dict.fromkeys(
        " ".join(a for a, b in s)
        for doc in map(json.loads, (d / "data/dev.trace").open())
        for s in doc
        if s
    )
)
with (d / "state/devsubset.in").open("w") as f:
    for i in random.Random(42).sample(items, 5000):
        print(i, file=f)
