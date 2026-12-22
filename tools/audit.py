"""Count documents by the longest LX input and cross-check omissions with divergences."""

import json, pathlib, os, sys, csv, collections
import pyarrow.parquet as pq

data = pathlib.Path(os.environ["D"]) / "data"
file, label = sys.argv[1:]
bad = {r[0] for r in map(json.loads, (data / (label + ".diff")).open())}
table = pq.read_table(
    data / file,
    columns=["document_id", "lx_max_tokens", "lx_omitted", "lx_trees"],
    use_threads=False,
)
counts = collections.defaultdict(lambda: [0] * 5)
for row in table.to_pylist():
    n = row["lx_max_tokens"]
    upper = next(x for x in [0, 63, 127, 179, 197, 299, 699, float("inf")] if n <= x)
    cell = counts[upper]
    for i, value in enumerate(
        [
            1,
            row["lx_trees"],
            row["lx_omitted"],
            row["lx_omitted"] > 0,
            row["document_id"] in bad,
        ]
    ):
        cell[i] += value
with open("reports/" + label + "-audit.csv", "w") as dest:
    w = csv.writer(dest, lineterminator="\n")
    w.writerow(
        [
            "max_tokens_upper_bound",
            "docs",
            "trees",
            "omitted",
            "docs_with_omission",
            "docs_with_divergence",
        ]
    )
    for bound, cell in sorted(counts.items()):
        w.writerow([bound, *cell])
