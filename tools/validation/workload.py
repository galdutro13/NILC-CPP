"""Describe the work actually done by each product on the timed panels."""

import argparse
import sys
from pathlib import Path

import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parent / "perf"))
from bench import controls
from impact import write
from signature import check


def describe(data, workspace, name):
    shared = name.startswith("shared-")
    panel = name.removeprefix("shared-")
    folder = (workspace / "shared" if shared else workspace) / panel
    digest = (workspace / "seals" / (name + ".sha")).read_text().strip()
    ids, info, _, status, meta = controls(
        folder, digest, data / (panel + ".parquet"), shared
    )
    result = {
        "panel": name,
        **{k: info[k] for k in ("n", "characters", "bytes", "paragraphs")},
    }
    totals = ("paragraphs", "sentences", "words", "lx_trees", "lx_omitted")
    for side in ("A", "B"):
        rows = pq.read_table(
            folder / (side + "-full.parquet"), columns=list(totals)
        ).to_pylist()
        check(len(rows) == len(ids), "missing rows")
        for k in totals:
            check(
                all(v[k] is not None and v[k] >= 0 and int(v[k]) == v[k] for v in rows),
                f"invalid {k}",
            )
            result[side + "_" + k] = sum(int(v[k]) for v in rows)
        result[side + "_incomplete"] = len(status[side]["failed_rows"])
    for profile, values in meta["cross"].items():
        result[profile + "_documents"] = values["n_documents"]
        result[profile + "_changed"] = values["n_changed"]
    result["input_sha256"] = info["sha256"]
    result["control_sha256"] = digest
    return set(ids), result


def inventory(data, workspace, shared):
    panels = ["bench", "bench-long", "bench-ordinary", "bench-tail"]
    if shared:
        panels += ["shared-bench", "shared-bench-long"]
    ids, report = {}, {}
    for name in panels:
        ids[name], report[name] = describe(data, workspace, name)
        check(len(ids[name]) == report[name]["n"], "duplicate document")
        if name.startswith("shared-"):
            source = name.removeprefix("shared-")
            check(
                ids[name] == ids[source]
                and all(
                    value == report[source][k]
                    for k, value in report[name].items()
                    if k.startswith("B_") or k == "input_sha256"
                ),
                "different candidate or panel",
            )
    check(ids["bench"].isdisjoint(ids["bench-long"]), "panels overlap")
    check(
        ids["bench-ordinary"].isdisjoint(ids["bench-tail"])
        and ids["bench-ordinary"] | ids["bench-tail"] == ids["bench"],
        "invalid subpanels",
    )
    for k, v in report["bench"].items():
        if isinstance(v, int):
            check(
                report["bench-ordinary"][k] + report["bench-tail"][k] == v,
                f"nonadditive {k}",
            )
    return list(report.values())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for label in ("data", "workspace", "out"):
        cli.add_argument(label, type=Path)
    cli.add_argument("--shared", action="store_true")
    args = cli.parse_args()
    write(args.out, inventory(args.data, args.workspace, args.shared))
