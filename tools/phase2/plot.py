"""Optional presentation of measured medians and observed ranges (matplotlib)."""

import argparse
import csv
import math
import pathlib

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter

ROOT = pathlib.Path("reports/phase2")


def integer(x):
    return f"{x:,.0f}".replace(",", ".")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", type=pathlib.Path, default=ROOT / "benchmarks.csv")
    cli.add_argument("--output", type=pathlib.Path, default=ROOT / "throughput.png")
    options = cli.parse_args()
    groups = [
        ("initial", "Inicial · 20 threads"),
        ("final-cpu20", "CPU · 20 threads"),
        ("final-cpu64", "CPU · 64 threads"),
        ("final-gpu1t64", "64 threads + 1 GPU"),
        ("final-gpu2t64", "64 threads + 2 GPUs"),
        ("final-gpu4t64", "64 threads + 4 GPUs"),
    ]
    folds = [
        ("p2scale", "250 mil documentos", "#6389b1"),
        ("p2million", "1 milhão de documentos", "#056453"),
    ]
    with options.input.open() as f:
        data = {}
        for r in csv.DictReader(f):
            key = (r["tag"], r["fold"])
            if r["model_set"] != "historical" or r["fold"] not in (
                "p2scale",
                "p2million",
            ):
                continue
            if key in data:
                raise ValueError("ambiguous configuration")
            data[key] = r
    labels = [
        name for tag, name in groups if all((tag, fold) in data for fold, *_ in folds)
    ]
    if len(labels) != len(groups):
        raise ValueError("missing CPU or GPU comparison")
    fg = "#182f42"
    fig, ax = plt.subplots(figsize=(10.5, 5.9))
    fig.subplots_adjust(left=0.219, right=0.976, top=0.79, bottom=0.154)
    fig.text(
        0.023,
        0.934,
        "Vazão medida na estação de 32 núcleos",
        weight="bold",
        fontsize=17,
        color=fg,
    )
    fig.text(
        0.024,
        0.875,
        "Documentos integrais por segundo  ·  145 métricas  ·  léxico histórico",
        fontsize=11,
        color=fg,
    )
    fig.legend(
        handles=[Patch(color=color, label=name) for _, name, color in folds],
        loc="upper left",
        bbox_to_anchor=(0.016, 0.856),
        frameon=False,
        ncols=2,
        fontsize=10,
        labelcolor=fg,
    )
    high = max(
        float(data[tag, fold]["max_docs_s"]) for tag, _ in groups for fold, *_ in folds
    )
    step = 5000 if high > 12500 else 2500
    ax.set_xlim(0, step * math.ceil(1.14 * high / step))
    ax.set_xticks(range(0, int(ax.get_xlim()[1]) + 1, step))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda n, _: integer(n)))
    ax.set_yticks(range(len(groups)), labels, fontsize=10)
    ax.set_ylim(len(groups) - 0.5, -0.55)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#e0e9ec", linewidth=0.9)
    ax.tick_params(axis="both", length=0, pad=7, labelcolor=fg)
    ax.spines[:].set_visible(False)
    for j, (fold, _, color) in enumerate(folds):
        for i, (tag, _) in enumerate(groups):
            r = data[tag, fold]
            mid, lo, hi = [float(r[k]) for k in ("docs_s", "min_docs_s", "max_docs_s")]
            y = i + (-0.183 if j == 0 else 0.183)
            ax.barh(y, mid, height=0.312, color=color)
            if int(r["runs"]) > 1:
                ax.errorbar(
                    mid, y, xerr=[[mid - lo], [hi - mid]], color=fg, capsize=3, lw=1.3
                )
            ax.text(
                hi + 0.015 * high,
                y,
                integer(mid),
                ha="left",
                va="center",
                fontsize=9.5,
                color=fg,
                weight="bold" if j == 1 else "normal",
            )
    fig.text(
        0.024,
        0.037,
        "Barras mostram a mediana. Traços indicam mínimo e máximo. A versão inicial teve uma execução por conjunto.",
        fontsize=9,
        color=fg,
    )
    fig.savefig(options.output, dpi=160, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    main()
