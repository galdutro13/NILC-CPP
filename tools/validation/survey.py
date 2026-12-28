"""Paired design estimators for the fixed Carolina panels.

Weights are expansion factors. No interpolation, imputation or rerounding
of individual published scores is performed by these functions.
"""

from collections import defaultdict

import numpy as np

QUANTILES = (5, 25, 50, 75, 95, 99)


def group(row):
    return row["genre"], row["source"], row["band"]


class Design:
    def __init__(self, rows):
        self.rows = rows
        self.w = np.asarray([r["weight"] for r in rows], dtype=float)
        self.N = sum(self.w)
        if len({r["uid"] for r in rows}) != len(rows) or not rows:
            raise ValueError("empty or repeated sample")
        indices = defaultdict(list)
        for i, r in enumerate(rows):
            indices[group(r)].append(i)
        self.strata = []
        for key, idx in sorted(indices.items()):
            n = len(idx)
            N = rows[idx[0]]["N"]
            if not isinstance(N, int) or N < n or (n == 1 and N != 1):
                raise ValueError(f"unidentifiable variance in {key}")
            if not all(
                rows[i]["n"] == n and rows[i]["N"] == N and self.w[i] == N / n
                for i in idx
            ):
                raise ValueError(f"wrong stratum size or expansion factor in {key}")
            self.strata.append((np.array(idx), N))
        self.N = sum(N for _, N in self.strata)

    def variance(self, data, weights=None):
        """Variance of a mean under independent SRSWOR in each stratum.

        Supports several columns in one pass. A subpopulation must consist
        of whole strata. Changing their relative total weights is allowed.
        """
        y = np.asarray(data, dtype=float)
        w = self.w if weights is None else np.asarray(weights, dtype=float)
        if (
            y.shape[0] != len(self.rows)
            or w.shape != self.w.shape
            or not np.isfinite(y).all()
        ):
            raise ValueError("incomplete sample")
        if not np.isfinite(w).all() or np.any(w < 0) or not np.any(w > 0):
            raise ValueError("invalid weights")
        mass = w.sum()
        var = np.zeros(y.shape[1:])
        for idx, N in self.strata:
            n = len(idx)
            if not np.all(w[idx] == w[idx[0]]):
                raise ValueError("weights differ within stratum")
            if n == N or not w[idx[0]]:
                continue
            var += (
                (n * w[idx[0]] / mass) ** 2
                * (1 - n / N)
                * np.var(y[idx], axis=0, ddof=1)
                / n
            )
        return var

    def replicates(self, count=2000, seed=20261227):
        """Rescaled within-stratum bootstrap, n_h-1 draws with replacement."""
        rng = np.random.default_rng(seed)
        if count < 2:
            raise ValueError("need at least two replicates")
        w = np.tile(self.w, (count, 1))
        for idx, N in self.strata:
            n = len(idx)
            if n == N:
                continue
            multiplicity = rng.multinomial(n - 1, np.full(n, 1 / n), size=count)
            w[:, idx] *= 1 + np.sqrt(1 - n / N) * (multiplicity * (n / (n - 1)) - 1)
        if np.any(w < 0) or not np.allclose(w.sum(1), self.N, rtol=1e-12):
            raise ValueError("replicates changed the total")
        return w

    def genre_weights(self):
        """Equal mass per identified genre, proportional within each."""
        totals = defaultdict(int)
        for idx, N in self.strata:
            totals[self.rows[idx[0]]["genre"]] += N
        return np.asarray(
            [
                r["weight"] / totals[r["genre"]] if r["genre"] != "?" else 0.0
                for r in self.rows
            ]
        )

    def intervals(self, data, *, binary=False, weights=None):
        """Point estimates and Wald intervals, suppressing unsupported tails."""
        y = np.asarray(data, dtype=float)
        w = self.w if weights is None else np.asarray(weights, dtype=float)
        if y.ndim != 2 or (binary and not np.all((y == 0) | (y == 1))):
            raise ValueError("invalid matrix")
        se = np.sqrt(self.variance(y, w))
        if binary:
            est = np.array([proportion(column, w) for column in y.T])
        else:
            est = np.average(y, axis=0, weights=w)
        lo, hi = est - 1.95996398454 * se, est + 1.95996398454 * se
        good = (se > 0) & (effective_size(w) >= 30)
        if binary:
            counts = y[w > 0].sum(0)
            good &= np.minimum(counts, np.count_nonzero(w) - counts) >= 5
            good &= np.minimum(est, 1 - est) * effective_size(w) >= 5
            lo, hi = np.maximum(0.0, lo), np.minimum(1.0, hi)
        return [
            {
                "mean": float(x),
                "se": float(s) if ok else None,
                "lo": float(a) if ok else None,
                "hi": float(b) if ok else None,
            }
            for x, s, a, b, ok in zip(est, se, lo, hi, good, strict=True)
        ]


def effective_size(w):
    return float(w.sum() ** 2 / (w @ w)) if w.size and w.sum() else 0.0


def proportion(events, weights):
    """Preserve exact endpoints even with fractional or zero domain weights."""
    active = weights > 0
    return float(weights[active & events.astype(bool)].sum() / weights[active].sum())


def quantiles(x, w):
    order = np.argsort(x, kind="stable")
    cum = np.cumsum(w[order], dtype=np.longdouble)
    # Left inverse of the empirical distribution. Long-double accumulation
    # reduces dependence on the order of summation with fractional weights.
    return {
        f"p{q}": float(x[order[np.searchsorted(cum, cum[-1] * q / 100)]])
        for q in QUANTILES
    }


def distribution(x, w):
    if not len(x):
        return {}
    if not np.isfinite(x).all() or np.any(w <= 0):
        raise ValueError("non-finite or missing observations")
    mean = np.average(x, weights=w)
    return {
        "mean": float(mean),
        "sd": float(np.sqrt(np.average((x - mean) ** 2, weights=w))),
        "min": float(x.min()),
        "max": float(x.max()),
        "zero": float(w[x == 0].sum() / w.sum()),
        **quantiles(x, w),
    }


def ranks(x, w):
    """Weighted mid-distribution, in [0,1], with ties kept together."""
    _, inverse = np.unique(x, return_inverse=True)
    totals = np.bincount(inverse, weights=w)
    return ((np.cumsum(totals) - totals / 2) / totals.sum())[inverse]


def pair_stats(x, y, w):
    """Inputs contain only comparable finite pairs with positive weight."""
    if not len(x):
        return {}
    if not np.isfinite(x).all() or not np.isfinite(y).all() or np.any(w <= 0):
        raise ValueError("invalid pairs")
    a, b = ranks(x, w), ranks(y, w)
    da, db = a - 0.5, b - 0.5
    scale = np.sqrt((w @ (da * da)) * (w @ (db * db)))
    diff = y - x
    rel = x != 0
    return {
        "n": len(x),
        "mass": float(w.sum()),
        "effective": effective_size(w),
        "n_up": int((diff > 0).sum()),
        "n_down": int((diff < 0).sum()),
        "up": float(w[diff > 0].sum() / w.sum()),
        "down": float(w[diff < 0].sum() / w.sum()),
        "relative_n": int(rel.sum()),
        "small_base_n": int((rel & (np.abs(x) < 0.001)).sum()),
        "rank_mad": float(np.average(abs(a - b), weights=w)),
        "rank_corr": float(np.clip((w @ (da * db)) / scale, -1.0, 1.0))
        if scale > 0
        else None,
        **{
            prefix + "_" + k: v
            for prefix, u, p in [
                ("before", x, w),
                ("after", y, w),
                ("delta", diff, w),
                ("absolute", abs(diff), w),
                ("relative", diff[rel] / abs(x[rel]), w[rel]),
                ("conditional_abs", abs(diff[diff != 0]), w[diff != 0]),
            ]
            for k, v in distribution(u, p).items()
        },
    }


def paired_spread(x, y, replicates):
    """Percentile intervals on paired differences of empirical SD and median."""
    if (
        len(x) != len(y)
        or x.shape != (replicates.shape[1],)
        or not np.isfinite(x + y).all()
    ):
        raise ValueError("requires complete pairs")

    def compute(data):
        order = np.argsort(data, kind="stable")
        mass = replicates.sum(1)
        d = data - float(data.mean())
        means = (replicates @ d) / mass
        sd = np.sqrt(np.maximum(0, (replicates @ (d * d)) / mass - means * means))
        cum = np.cumsum(replicates[:, order], axis=1)
        median = data[order[(cum >= mass[:, None] / 2).argmax(axis=1)]]
        return np.array([sd, median])

    changes = compute(y) - compute(x)
    return {
        f"{stat}_{tail}": float(v)
        for stat, values in zip(("sd", "median"), changes, strict=True)
        if not np.allclose(values, values[0], rtol=1e-12, atol=1e-15)
        for tail, v in zip(
            ("lo", "hi"), np.quantile(values, [0.025, 0.975]), strict=True
        )
    }
