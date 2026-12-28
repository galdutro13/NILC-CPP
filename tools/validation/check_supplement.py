"""Recheck and summarize private LSA experiments. Keep them outside reference counts."""

import argparse
import csv
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

from panel import LABELS, REV, require, sha
from run_python import DATABASE, IMAGE, verify

CHECKER = Path(__file__).with_name("lsa_supplement.py")
SUMMARY_FIELDS = (
    "documents",
    "sentences",
    "pairs",
    "inspected",
    "dd",
    "ds",
    "sd",
    "ss",
    "skipped",
    "slots",
    "B",
    "R",
)
SIZES = {"official": 12, "main-standard": 1134, "main-large": 42, "main-extreme": 24}
PROGRAMS = ("lsa_enumerate.py", "lsa_cache.py", "lsa_supplement.py")


def combine(results, partial=False):
    positions = defaultdict(set)
    panels = defaultdict(Counter)
    totals = defaultdict(Counter)
    ranges = []
    for row in results:
        part, panel = row["part"], row["panel"]
        require(panel in SIZES and part in {"all", "given", "span"}, "unknown control")
        lo, hi = row["first"], row["stop"]
        expected = set(SUMMARY_FIELDS)
        if part == "all":
            expected -= {"skipped", "slots"}
        else:
            expected = {"documents", "skipped", "slots", "B", "R"}
        require(
            row.keys() == expected | {"part", "panel", "first", "stop"}
            and all(
                type(row[k]) is int and row[k] >= 0
                for k in expected | {"first", "stop"}
            ),
            "invalid or missing count",
        )
        require(
            0 <= lo < hi <= SIZES[panel] and hi - lo == row["documents"], "wrong range"
        )
        require(0 <= row["R"] <= row["B"] == 2 * row["documents"], "wrong paired count")
        if part == "all":
            require(
                row["pairs"] == sum(row[k] for k in ("dd", "ds", "sd", "ss"))
                and 0 <= row["inspected"] <= row["pairs"],
                "wrong pair count",
            )
        else:
            require(
                row["skipped"] * 257 <= row["slots"]
                and bool(row["skipped"]) == bool(row["slots"]),
                "short key skipped",
            )
        idx = (panel, part)
        batch = set(range(lo, hi))
        require(positions[idx].isdisjoint(batch), "overlapping receipts")
        positions[idx].update(batch)
        values = {k: row[k] for k in SUMMARY_FIELDS if k in row}
        panels[idx].update(values)
        if panel != "official":
            totals[part].update(values)
        ranges.append([panel, part, lo, hi])
    if not partial:
        for panel in LABELS:
            require(
                positions[panel, "all"] == set(range(SIZES[panel])),
                "incomplete enumeration",
            )
        for part in ("all", "given", "span"):
            require(
                positions["official", part] == set(range(12)),
                "missing official controls",
            )
            require(
                panels["official", part]["R"] == 24, "incomplete official reference"
            )
        require(totals["all"]["documents"] == 1200, "invalid panel size")
    return {
        "complete_enumeration": not partial,
        "groups": {
            p: {k: dict(v) for (n, k), v in sorted(panels.items()) if n == p}
            for p in SIZES
        },
        "carolina": {k: dict(v) for k, v in totals.items()},
        "ranges": sorted(ranges),
    }


def public_counts(result):
    """Check totals and shard coverage without looking up private document IDs."""
    require(result["complete_enumeration"] is True, "partial result")
    ranges = result["ranges"]
    require(sorted(ranges) == ranges, "range order")
    seen = defaultdict(set)
    for panel, part, lo, hi in ranges:
        require(
            panel in SIZES
            and part in {"all", "given", "span"}
            and type(lo) is int
            and type(hi) is int
            and 0 <= lo < hi <= SIZES[panel],
            "range bounds",
        )
        used = seen[panel, part]
        require(used.isdisjoint(range(lo, hi)), "duplicate shard")
        used.update(range(lo, hi))
    # Counts are public by panel only. Test the actual ranges above and
    # use the number of distinct positions for the arithmetic below.
    rows = []
    for panel, groups in result["groups"].items():
        for part, counts in groups.items():
            n = len(seen.pop((panel, part), ()))
            require(n and set(counts) <= set(SUMMARY_FIELDS), "unexpected group")
            rows.append(dict(panel=panel, part=part, first=0, stop=n, **counts))
    require(not seen, "unreported shard")
    rebuilt = combine(rows)
    for k in ("groups", "carolina"):
        require(rebuilt[k] == result[k], "invalid totals " + k)
    return rebuilt["carolina"]["all"]


def published(path, agreement):
    """Check the public receipts and the overlap with direct Python calls."""
    result = json.loads(path.read_text())
    totals = public_counts(result)
    require(
        result["reference"] == {"ref": REV["R"], "db": DATABASE, "image": IMAGE},
        "different reference",
    )
    require(
        result["scripts"] == {k: sha(CHECKER.with_name(k)) for k in PROGRAMS},
        "different scripts",
    )
    receipts = result["receipts"]
    require(
        len(set(receipts)) == len(receipts) == len(result["ranges"])
        and all(re.fullmatch("[0-9a-f]{64}", h) for h in receipts),
        "invalid receipt list",
    )
    names = {"lsa_all_mean", "lsa_all_std"}
    with agreement.open(newline="") as stream:
        metrics = [
            r
            for r in csv.DictReader(stream)
            if r["level"] == "metric" and r["name"] in names
        ]
    require(
        len(metrics) == 2 and {r["name"] for r in metrics} == names, "agreement metrics"
    )
    for field in ("n_cells", "n_b_valid", "n_br_pair", "n_br_equal", "n_r_valid"):
        side = "B" if field in ("n_cells", "n_b_valid") else "R"
        require(
            sum(int(r[field]) for r in metrics) == totals[side], "agreement " + field
        )
    print(json.dumps(totals, sort_keys=True))


def main(a):
    configs = []
    counts = []
    files = sorted(a.output.glob("*.jsonl"))
    require(files, "no results")
    ref = verify(a.reference)
    del ref["oracle"]
    for path in files:
        config = json.loads(path.with_suffix(".json").read_text())["config"]
        lo, hi = config["first"], config["stop"]
        part, panel = config["part"], config["panel"]
        require(path.name == f"{part}-{panel}-{lo}-{hi}.jsonl", "unexpected file")
        require(all(config[k] == v for k, v in ref.items()), "changed reference")
        cmd = [
            sys.executable,
            str(CHECKER),
            str(a.root),
            str(a.reference),
            a.network,
            str(a.matrix),
            str(a.output),
            part,
            panel,
            "--first",
            str(lo),
            "--stop",
            str(hi),
            "--check",
        ]
        record = json.loads(subprocess.check_output(cmd, text=True))
        counts.append(record)
        configs.append(sha(path.with_suffix(".json")))
    result = combine(counts, a.partial)
    result.update(
        reference=ref,
        receipts=configs,
        scripts={s: sha(CHECKER.with_name(s)) for s in PROGRAMS},
    )
    with a.summary.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(result["carolina"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    if sys.argv[1:2] == ["--published"]:
        p.add_argument(
            "--published",
            nargs=2,
            type=Path,
            required=True,
            metavar=("JSON", "AGREEMENT"),
        )
        published(*p.parse_args().published)
        sys.exit(0)
    for k in ("root", "reference", "network", "matrix", "output", "summary"):
        p.add_argument(k, type=str if k == "network" else Path)
    p.add_argument(
        "--partial",
        action="store_true",
        help="exploratory check of the sealed subset only",
    )
    p.epilog = "For aggregate checks only, use --published JSON AGREEMENT."
    main(p.parse_args())
