"""Ordering of two distinct Carolina documents at published precision.

Each document pair appears once. Pair totals use inverse second-order
inclusion probabilities. Columns condition on availability. Pairs share
documents, so no independent-pair standard errors are reported.
"""

import argparse
from pathlib import Path

import numpy as np
from impact import Study, write
from panel import FULL, require

KINDS = ("steady", "reversed", "split", "joined", "tied")
# Row = previous order, column = later order, each from {-1, 0, +1}.
KINDS_BY_ORDER = np.array([[0, 3, 1], [2, 4, 2], [1, 3, 0]], dtype=np.int8)


class Comparisons:
    def __init__(self, design):
        n = len(design.rows)
        require(n >= 2, "at least two documents")
        self.left, self.right = np.triu_indices(n, k=1)
        self.N = design.N * (design.N - 1) // 2
        group = np.empty(n, dtype=int)
        within = np.empty(n)
        for g, (idx, size) in enumerate(design.strata):
            group[idx] = g
            m = len(idx)
            within[idx] = size * (size - 1) / (m * (m - 1)) if m > 1 else 0
        a, b = self.left, self.right
        self.weight = np.where(
            group[a] == group[b], within[a], design.w[a] * design.w[b]
        )
        require(
            self.weight.min() > 0
            and np.isclose(self.weight.sum(), self.N, rtol=1e-12, atol=0),
            "inconsistent second-order weights",
        )

    def orientation(self, scores):
        a, b = scores[self.left], scores[self.right]
        return (a > b).astype(np.int8) - (a < b).astype(np.int8)

    def count(self, a, b, valid):
        # Missing scores have no orientation, even if both sides lack a result.
        usable = valid[self.left] & valid[self.right]
        kind = KINDS_BY_ORDER[a + 1, b + 1]
        kind[~usable] = 5
        counts = np.bincount(kind, minlength=6)[:5]
        # Accumulate by category with pairwise summation, including fractional
        # factors and domains with very different expansion weights.
        mass = [float(self.weight[kind == i].sum()) for i in range(len(KINDS))]
        docs = int(valid.sum())
        n = int(counts.sum())
        N = sum(mass)
        require(n == docs * (docs - 1) // 2, "lost or extra comparisons")
        return {
            "n_documents": docs,
            "n_pairs": n,
            "coverage": 1.0 if usable.all() else N / self.N,
            **{"n_" + k: int(v) for k, v in zip(KINDS, counts, strict=True)},
            **{k: v / N if N else None for k, v in zip(KINDS, mass, strict=True)},
            "reversed_if_strict": mass[1] / (mass[0] + mass[1])
            if mass[0] + mass[1]
            else None,
        }


def summarize(study):
    pairs = Comparisons(study.design)
    rows = []
    for j, name in enumerate(FULL):
        order = {}
        for k in "abr":
            values = study.v[k][:, j]
            require(np.isfinite(values[study.ok[k][:, j]]).all(), "invalid number")
            order[k] = pairs.orientation(values)
        both = study.valid[:, j]
        three = both & study.ok["r"][:, j]
        ab = pairs.count(order["a"], order["b"], both)
        rows.append({"metric": name, "universe": "AB", "pair": "AB", **ab})
        for x, y in ("ab", "ar", "br"):
            if (x, y) == ("a", "b") and np.array_equal(both, three):
                summary = ab
            else:
                summary = pairs.count(order[x], order[y], three)
            rows.append(
                {"metric": name, "universe": "ABR", "pair": (x + y).upper(), **summary}
            )
    return rows


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for field in ["data", "matrix", "output"]:
        cli.add_argument(field, type=Path)
    args = cli.parse_args()
    write(args.output, summarize(Study(args.data, args.matrix)))
