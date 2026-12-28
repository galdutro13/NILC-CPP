"""Check the two registered confirmation plans against all measured Mac trials."""

import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime
from itertools import pairwise
from pathlib import Path

from check_performance import audit, require, rows

SETTINGS = [
    "mode",
    "host",
    "os",
    "arch",
    "devices",
    "input",
    "n",
    "bytes",
    "profile",
    "kind",
    "indexed",
    "shared",
    "threads",
    "calls",
]
COMMON = ("source_A", "runner", "environment", "platform", "flags")
REVISIONS = (
    "6aff89b1a5511c6986b7dd728c353f0b1b250914",
    "6a15be29ca78c7ed45408cf3d10ab47f9cb7164a",
)


# Public registrations in commits e668bb5 and a0a57d2, before their follow-ups.
PLANS = (
    "370ae1a96426ae6b5e059d395d9814d4b5bfc1cddb080338ba3a3aa6cf35ce02",
    "57b3b050054e802cbf1850d3caa8a6de1314586ece29cc608d6cdf43c6feac45",
)


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def signature(r):
    return tuple(r[k] for k in SETTINGS)


def decision(r):
    field = {"api": "loaded_rate", "cli": "rate", "index": "wall"}[r["kind"]]
    return r[field + "_verdict"], r["rss_mib_verdict"]


def slot(r):
    name = ("shared-" if r["shared"] == "True" else "") + r["input"]
    return [
        r["run"],
        name,
        r["kind"],
        r["profile"],
        r["pairs"],
        r["threads"],
        r["mode"],
        "index" if r["indexed"] == "True" else "plain",
        r["calls"],
    ]


def selection(first, repeat, final):
    keys = {
        key
        for key, r in first.items()
        if (("inconclusive" in decision(r)) if final else r["pressure"] != "normal")
    }
    require(keys == repeat.keys(), "incorrect replication choices")
    if not final:
        return {
            key
            for key, r in first.items()
            if r["pressure"] == "normal" and "inconclusive" in decision(r)
        }
    return {
        key
        for key in keys
        if any(
            a == b == "inconclusive"
            for a, b in zip(decision(first[key]), decision(repeat[key]), strict=True)
        )
    }


def load(folder):
    return json.loads(folder.read_text())


def campaign(root, final):
    stem = "revalidacao-" if final else ""
    suffix = "-lx" if final else ""
    base = load(root / (stem + "principal") / "session.json")
    require(
        base["source_A"] == "9982d77cf2c366c6fd95d9073779aee178b00011"
        and base["source_B"] == REVISIONS[final],
        "wrong endpoints",
    )
    spec = root / f"confirmacao{suffix}.json"
    require(digest(spec) == PLANS[final], "registration changed")
    plan = load(spec)
    sealed = datetime.fromisoformat(plan["sealed_utc"])
    trials = []
    totals = Counter()

    def series(name, count, confirm=False):
        path = root / name
        stats = audit(path)
        s = load(path / "session.json")
        require(
            all(s[k] == base[k] for k in (*COMMON, "source_B", "files")),
            "environment or binaries changed",
        )
        require(
            digest(path / "manifest.json") == s["manifest"],
            "receipt",
        )
        require(
            s["pairs"] == stats["pairs"] == count * 10
            and s["configurations"] == stats["configurations"] == count
            and s["warm_ups"] == count * 2
            and s["measurements"] == count * 20
            and not s["discarded"],
            "missing trials",
        )
        first, last = map(datetime.fromisoformat, (s["first"], s["last"]))
        require(
            (first > sealed if confirm else last < sealed) and first < last,
            "wrong side of registration",
        )
        data = list(rows(path / "results.csv"))
        table = {signature(r): r for r in data}
        require(
            len(table) == count
            and all(r["pairs"] == "10" and r["mode"] == "confirm" for r in data),
            "duplicate or different configuration",
        )
        cells = sum(
            2
            * int(r["pairs"])
            * int(r["n"])
            * int(r["calls"])
            * {"core": 145, "full": 152}[r["profile"]]
            for r in data
            if r["kind"] != "index"
        )
        require(
            cells == s["linguistic_cells_across_calls"]
            and s["scaling"] == stats["scaling"]
            and Counter(r["pressure"] for r in data) == s["pressure"],
            "inconsistent measurements",
        )
        require(
            set(s["readings"]) == {"low_power", "supply", "thermals"}
            and all(
                sum(counter.values()) == s["measurements"] * 2
                for counter in s["readings"].values()
            ),
            "incomplete power or thermal records",
        )
        for file in ("components.csv", "workers.csv"):
            if any(row["kind"] == "cli" for row in data):
                stage = root / "etapas" / name / file
                require(
                    digest(stage) == s[file],
                    "wrong stage digest",
                )
        start = {}
        for t in rows(path / "trials.csv"):
            stamp = datetime.fromisoformat(t["start"])
            require(first <= stamp <= last, "out of session")
            trials.append((stamp, float(t["wall"])))
            start[t["run"]] = min(stamp, start.get(t["run"], stamp))
        for k in ("measurements", "pairs", "warm_ups", "linguistic_cells_across_calls"):
            totals[k] += s[k]
        return dict(sorted(table.items(), key=lambda x: start[x[1]["run"]]))

    original = series(stem + "principal", 40)
    sensitivity = series(stem + "sensibilidade", 15)
    require(original.keys().isdisjoint(sensitivity), "repeated conditions")
    original.update(sensitivity)
    repeat = series(stem + "replica", 6 if final else 1)
    chosen = selection(original, repeat, final)
    if final:
        require(
            plan["comparison"] == ["9982d77", "6a15be2"]
            and plan["primary"] == "loaded_rate"
            and plan["secondary"] == "rss_mib"
            and set(plan["evidence"]) == {"principal", "sensibilidade", "replica"},
            "missing source",
        )
        for key, h in plan["evidence"].items():
            require(
                digest(root / (stem + key) / "results.csv") == h,
                "drift before confirmation",
            )
        pairs = [[original[k]["run"], repeat[k]["run"]] for k in chosen]
        require(
            sorted(pairs) == sorted(plan["selection"]),
            "not all eligible conditions selected",
        )
        jobs = [b["jobs"] for b in plan["batches"]]
        require(
            len(jobs) == 2
            and [x[1:] for x in jobs[0]] == [x[1:] for x in reversed(jobs[1])],
            "order",
        )
    else:
        require(
            [plan["A"], plan["B"]] == ["9982d77", "6aff89b"]
            and [original[k]["run"] for k in chosen] == [plan["original"]]
            and [original[k]["receipt"] for k in chosen] == [plan["original_receipt"]]
            and plan["pilot"] == digest(root / "counts.json")
            and plan["panels"] == ["principal", "sensibilidade", "replica"],
            "different selection",
        )
        jobs = [[j["run"]] for j in plan["replications"]]
        require(len(jobs) == 3, "number of series")
    for label, expected in zip("ab" if final else "abc", jobs, strict=True):
        out = series(f"confirmacao{suffix}-{label}", len(chosen), True)
        require(
            out.keys() == chosen and [slot(r) for r in out.values()] == expected,
            "series did not follow the registered order",
        )
    require(len(trials) == totals["measurements"], "incomplete trial log")
    return original, base, totals, trials


def compare(root):
    a, b = [campaign(root, final) for final in (False, True)]
    require(
        a[0].keys() == b[0].keys() and all(a[1][k] == b[1][k] for k in COMMON),
        "different workload or platform",
    )

    def same_files(session):
        return {k: v for k, v in session["files"].items() if not k.startswith("B/")}

    require(same_files(a[1]) == same_files(b[1]), "baseline or driver drift")
    runs = sorted(a[3] + b[3])
    require(
        all(
            (after - before).total_seconds() >= wall
            for (before, wall), (after, _) in pairwise(runs)
        ),
        "overlap between measured processes",
    )
    require(len(runs) == 2520, "unexpected sample size")
    print("Matched conditions", len(a[0]), "separate processes", len(runs))
    for result in (a, b):
        print(result[1]["source_B"][:7], dict(result[2]))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    compare(p.parse_args().root)
