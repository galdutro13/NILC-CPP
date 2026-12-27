"""Independent controls for the numerical stability of LSA projections (#12).

Only a temporary 300-dimensional embedding is substituted. The expected
cosines are computed in decimal arithmetic without a least-squares solver.
Each input value is exactly representable as both float32 and float64.
"""

import argparse
import itertools
import json
import os
import subprocess
from decimal import Decimal as D
from decimal import localcontext
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from boundaries import sha
from panel import require


def cosine(a, b):
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def cases():
    with localcontext() as ctx:
        ctx.prec = 90
        for exponent, power in itertools.product((6, 12, 20, 23), (-10, 0, 10)):
            scale = D(2) ** power
            delta = D(2) ** -exponent
            c = 2 / delta
            matrix = [[scale, scale], [scale, scale * (1 + delta)], [D(0), D(0)]]
            exact = [x * (1 + c) - y * c for x, y in matrix]
            require(exact == [scale, -scale, 0], "analytical identity")
            first = (2 + delta) / (2 * (1 + (1 + delta) ** 2)).sqrt()
            for height in range(4):
                v = [scale, -scale, scale * height]
                last = (D(2) / (2 + height**2)).sqrt()
                expected = {
                    "lsa_span_mean": round(float((first + last) / 2), 5),
                    "lsa_span_std": round(float(abs(first - last) / 2), 5),
                }
                yield (exponent, power, height), matrix, v, float(last), expected


def independent(matrix, vector, ref, dtype):
    a = np.zeros((300, 2))
    a[:3] = np.asarray(matrix, dtype=dtype)
    v = np.zeros(300)
    v[:3] = np.asarray(vector, dtype=dtype)
    q, _ = np.linalg.qr(a)
    coef, _, rank, s = np.linalg.lstsq(a, v, rcond=None)
    require(rank == 2, "lost independent direction")
    p = a @ coef
    pp = a @ np.linalg.lstsq(a, p, rcond=None)[0]
    qr = q @ (q.T @ v)
    cond = float(s[0] / s[1])
    err = float(np.linalg.norm(a.T @ (v - p)) / (np.linalg.norm(a) * np.linalg.norm(v)))
    idem = float(np.linalg.norm(pp - p) / np.linalg.norm(v))
    require(max(err, idem) <= 64 * np.finfo(float).eps * cond, "unstable projection")
    require(
        round(ref, 5) == round(cosine(p, v), 5) == round(cosine(qr, v), 5),
        "decimal disagreement",
    )
    previous = (a.astype(np.float32) @ coef.astype(np.float32)).astype(float)
    return {
        "storage": dtype.__name__,
        "rank": int(rank),
        "singular": s.tolist(),
        "condition": cond,
        "orthogonality": err,
        "idempotence": idem,
        "residual": float(np.linalg.norm(v - p)),
        "qr": cosine(v, qr),
        "direct": cosine(v, p),
        "exact": ref,
        "legacy": cosine(previous, v),
    }


def native(tmp, models, exe):
    private = tmp / "models"
    private.mkdir()
    for path in models.iterdir():
        if path.name not in {"lsa.vec", "lsa.words"}:
            (private / path.name).symlink_to(path.resolve())
    words = {}
    entries = {}
    for i, (_, matrix, v, _, expected) in enumerate(cases()):
        suffix = chr(97 + i // 26) + chr(97 + i % 26)
        keys = [k + suffix for k in ("azul", "verde", "rosa")]
        words.update(
            zip(keys, [[row[j] for row in matrix] for j in (0, 1)] + [v], strict=True)
        )
        entries[suffix] = (" ".join(k.title() + "." for k in keys), expected)
    data = np.zeros((len(words), 300), dtype="<f8")
    data[:, :3] = np.array(list(words.values()), dtype="<f8")
    require(np.array_equal(data, data.astype(np.float32)), "rounding at input")
    data.tofile(private / "lsa.vec")
    (private / "lsa.words").write_text("\n".join(words) + "\n")
    src = tmp / "in.parquet"
    pq.write_table(
        pa.table(
            {"document_id": list(entries), "text": [v[0] for v in entries.values()]}
        ),
        src,
    )
    results = {}
    for profile, solver in itertools.product(
        ("core", "full"), ("adaptive", "reference")
    ):
        key = profile + "-" + solver
        dst = tmp / (key + ".parquet")
        subprocess.run(
            [
                exe,
                "extract",
                "--models",
                private,
                "--threads",
                "2",
                "--input",
                src,
                "--output",
                dst,
                "--profile",
                profile,
                "--span-solver",
                solver,
            ],
            env={k: v for k, v in os.environ.items() if not k.startswith("NILC_")},
            check=True,
        )
        output = pq.read_table(
            dst, columns=["document_id", "sentences", "lsa_span_mean", "lsa_span_std"]
        ).to_pylist()
        discrepancies = []
        require(
            [x["document_id"] for x in output] == list(entries),
            "incomplete native result",
        )
        for row in output:
            uid = row["document_id"]
            require(row["sentences"] == 3, "unexpected segmentation")
            for metric, expected in entries[uid][1].items():
                if row[metric] != expected:
                    discrepancies.append([uid, metric, row[metric], expected])
        results[key] = {"compared": 2 * len(entries), "differences": discrepancies}
    return results


def main(args):
    controls = []
    for (e, p, h), m, v, ref, _ in cases():
        for dtype in (np.float32, np.float64):
            controls.append(
                {
                    "exponent": e,
                    "power": p,
                    "height": h,
                    **independent(m, v, ref, dtype),
                }
            )
    with TemporaryDirectory() as d:
        tests = native(Path(d), args.models, args.exe)
    summary = {
        "n": len(controls),
        "max_condition": max(r["condition"] for r in controls),
        "max_error": max(abs(r["direct"] - r["exact"]) for r in controls),
        "prior_disagreements": sum(
            round(r["legacy"], 5) != round(r["exact"], 5) for r in controls
        ),
        "native": sum(r["compared"] for r in tests.values()),
        "disagreements": sum(len(r["differences"]) for r in tests.values()),
    }
    print(summary)
    with args.output.open("x") as f:
        json.dump(
            {
                "exe": sha(args.exe),
                "summary": summary,
                "native": tests,
                "controls": controls,
            },
            f,
            indent=2,
            allow_nan=False,
        )
    require(not summary["disagreements"], "published values differ")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for k in ("exe", "models", "output"):
        cli.add_argument(k, type=Path)
    main(cli.parse_args())
