"""Measure changes in the original verb lexicon query after database maintenance."""

import json, os, pathlib, pyarrow.parquet as pq

root = pathlib.Path(os.environ["D"])
d = root / "data"
name = "hypernyms_verbs"
native = {
    r["document_id"]: r[name]
    for r in pq.read_table(
        (root / "state/holdout.out").read_text().strip(), columns=["document_id", name]
    ).to_pylist()
}


def values(label):
    return {
        r["id"]: r["values"][name]
        for r in map(json.loads, (d / (label + ".ref")).open())
        if "values" in r
    }


control = values("hypcontrol")
first = values("holdout")
assert set(control) == set(native) and len(native) == 5000
for label in ["lexrepeat", "lexstable", "hypcontrol"]:
    results = values(label)
    print(
        label,
        len(results),
        sum(v != native[k] for k, v in results.items()),
        sum(k in first and v != first[k] for k, v in results.items()),
    )
