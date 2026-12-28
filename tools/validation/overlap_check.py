"""Reconcile independent reference-side counts with the paired matrix.

This check never writes any output in the reference ledger.
"""

import argparse
import json
import math
from collections import Counter
from pathlib import Path

from impact import Study
from panel import FULL, require


def compute(study, paths):
    rows = {}
    for path in paths:
        with path.open(encoding="utf8") as f:
            for line in f:
                uid, digest, results = json.loads(line)
                require(
                    uid not in rows and results.keys() == {"arg_ovl", "stem_ovl"},
                    "duplicate or incomplete row",
                )
                rows[uid] = digest, results
    require(rows.keys() == set(study.ids), "wrong documents")
    stats = {
        k: Counter() for k in ["arg_ovl", "adj_arg_ovl", "stem_ovl", "adj_stem_ovl"]
    }
    omissions = Counter()
    for i, item in enumerate(study.meta):
        digest, counts = rows[item["uid"]]
        require(digest == item["text_sha"], "changed text")
        for k, (n, total, adj, products) in counts.items():
            require(
                all(type(t) is int and t >= 0 for t in (n, total, adj, products))
                and adj <= total <= products,
                "bad counts",
            )
            require(
                n == study.v["b"][i, FULL.index("sentences")], "sentence count mismatch"
            )
            for name, num, den in [
                (k, total, math.comb(n, 2)),
                ("adj_" + k, adj, max(n - 1, 0)),
            ]:
                j = FULL.index(name)
                value = round(num / den, 5) if den else 0.0
                require(
                    study.v["control"][i, j] == value, "control mismatch in " + name
                )
                good = bool(study.ok["r"][i, j])
                if good:
                    require(
                        study.v["r"][i, j] == value, "reference mismatch in " + name
                    )
                elif name == k:
                    omissions[name] += products
                stats[name].update(
                    documents=1,
                    control_equal=1,
                    direct_equal=int(good),
                    without_direct=int(not good),
                    default_equal=int(study.v["b"][i, j] == value),
                    matches=num,
                    denominator=den,
                )
                if name == k:
                    stats[name]["word_pairs"] += products
    return {"metrics": stats, "word_pairs_without_direct": omissions}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data", type=Path)
    p.add_argument("matrix", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("counts", nargs="+", type=Path)
    a = p.parse_args()
    results = compute(Study(a.data, a.matrix), a.counts)
    with a.out.open("x") as f:
        json.dump(results, f, indent=2, sort_keys=True)
        f.write("\n")
    print(results)
