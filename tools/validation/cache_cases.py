"""Emit or verify four deterministic controls for lsa_cache.py --compare."""

import argparse
import json
import math
import sys

from panel import require
from run_python import SLOW

EXAMPLES = {
    "test-crossing": " ".join(
        f"A casa tem {i} janelas e uma porta." for i in range(355)
    ),
    "test-repeat": " ".join("Meu gato olha o céu." for _ in range(364)),
    "test-length": "Meu gato olha a lua por muitas horas. "
    + "casas de madeira " * 120
    + " . A manhã chega.",
    "test-empty": "...",
}

EXPECTED = {
    "given": [(652, 3186), (642, 2178), (4, 370), (0, 0)],
    "span": [(26, 486), (21, 378), (2, 361), (0, 0)],
}


def check_cases(part, results):
    summary = {}
    for name, row, stats in zip(EXAMPLES, results, EXPECTED[part], strict=True):
        require(
            row["id"] == name
            and row["checked"] is True
            and row["test"] == "short_keys",
            "not a paired call",
        )
        require(
            row["limit"] == 256 and (row["skipped"], row["longest"]) == stats,
            "memoization not exercised as expected",
        )
        require(
            set(row["values"]) == SLOW[part]
            and all(
                math.isfinite(x) and x == round(x, 5) for x in row["values"].values()
            ),
            "missing scores",
        )
        summary[name] = {k: row[k] for k in ("values", "skipped", "slots", "longest")}
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["emit", "given", "span"])
    a = p.parse_args()
    if a.mode == "emit":
        for pair in EXAMPLES.items():
            print(json.dumps(pair, ensure_ascii=False))
    else:
        print(
            json.dumps(
                check_cases(a.mode, map(json.loads, sys.stdin)),
                sort_keys=True,
                indent=2,
            )
        )
