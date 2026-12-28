"""Recheck trial receipts and compute disjoint per-configuration estimates."""

import argparse
import json
from pathlib import Path

import numpy as np
from bench import SIDES, schedule, valid_pair, write
from impact import prefixed
from impact import write as csv
from signature import check, sha


def median(values):
    return float(np.median(np.asarray(values, dtype=float))) if len(values) else None


def ratio(pairs, *, reverse=False, confirm=False):
    x = np.asarray(pairs, dtype=float)
    check(
        x.ndim == 2
        and x.shape[1] == 2
        and len(x) > 0
        and np.isfinite(x).all()
        and (x > 0).all(),
        "expected positive pairs",
    )
    r = x[:, 1] / x[:, 0]
    bootstrap = np.random.default_rng(2026).choice(r, (10000, len(x)))
    lo, hi = map(float, np.quantile(np.median(bootstrap, axis=1), [0.025, 0.975]))
    verdict = "inconclusive"
    if confirm and len(x) >= 10:
        if lo > 1 if reverse else hi < 1:
            verdict = "regression"
        elif hi <= 1 if reverse else lo >= 1:
            verdict = "preserved"
    half = len(r) // 2
    return {
        "A": median(x[:, 0]),
        "B": median(x[:, 1]),
        "median": median(r),
        "lo": lo,
        "hi": hi,
        "AB": median(r[::2]),
        "BA": median(r[1::2]),
        "first": median(r[:half]),
        "last": median(r[half:]),
        "verdict": verdict,
    }


def log(path, digest):
    check(sha(path) == digest, f"changed receipt {path.name}")
    return json.loads(path.read_text())


def read(folder, digest):
    end = log(folder / "complete.json", digest)
    config = log(folder / "config.json", end["config"])
    opts = config["options"]
    table = end["accepted"]
    check(
        list(schedule(opts["pairs"])) == [(v["rep"], v["order"]) for v in table],
        "invalid order, missing trial or warm-up",
    )
    check(
        len({x["location"] for x in table + end["discarded"]})
        == len(table) + len(end["discarded"]),
        "duplicate attempt",
    )
    values = []
    for row in table + end["discarded"]:
        target = folder / row["location"]
        check(
            target.parent == folder
            and json.loads((target / "pair.json").read_text()) == row,
            "wrong pair receipt",
        )
        pair = {}
        for side in SIDES:
            d = target / side
            trial = log(d / "record.json", row["receipts"][side])
            check(
                trial["side"] == side
                and trial["stdout"] == sha(d / "stdout")
                and trial["stderr"] == sha(d / "stderr"),
                "changed trial",
            )
            if opts["kind"] != "index":
                check(
                    trial["fingerprint"] == config["cross"][opts["profile"]][side]
                    and trial["calls"] == opts["calls"],
                    "invalid comparison",
                )
                if opts["kind"] == "cli":
                    check(sha(d / "out") == trial["parquet"], "changed output")
            pair[side] = trial
        first, second = row["order"]
        check(
            pair[first]["end"]["utc"] <= pair[second]["start"]["utc"],
            "overlap or bad order",
        )
        check(
            valid_pair(pair) == row["invalid"]
            and (row["invalid"] is None) == (row in table),
            "discard reason",
        )
        if row in table and row["rep"] >= 0:
            values.append(pair)
    return config, values, len(end["discarded"])


def interference(platform, values):
    """Evaluate CPU pressure without seeing which side completed faster."""
    background = [p[side].get("background_cores") for p in values for side in SIDES]
    busy = [x for x in background if x is not None]
    info = {
        "background_median": median(busy),
        "background_max": max(busy, default=None),
    }
    # A machine-wide reading cannot identify work on a pinned Linux CPU set.
    if platform["system"] != "Darwin":
        return {**info, "pressure": "unclassified"}
    if len(busy) != len(background):
        return {**info, "pressure": "unknown"}
    cores = platform["cpus"]
    heavy = sum(x >= 0.3 * cores for x in busy)
    excess = median(busy) >= 0.2 * cores or 4 * heavy >= len(busy)
    return {**info, "pressure": "high" if excess else "normal"}


def summarize(config, values, discarded, digest, run):
    options = config["options"]
    confirm = options["mode"] == "confirm" and options["host"] == "native"
    check(
        len(values) == options["pairs"]
        and (not confirm or len(values) >= 10 and len(values) % 2 == 0),
        "incomplete study",
    )
    kind = options["kind"]
    load = interference(config["platform"], values)
    header = {
        "run": run,
        "mode": options["mode"],
        "host": options["host"],
        "os": config["platform"]["system"],
        "arch": config["platform"]["machine"],
        "devices": options["devices"] or "cpu",
        "input": Path(options["input"]).stem,
        "n": config["input"]["n"],
        "bytes": config["input"]["bytes"],
        "profile": options["profile"],
        "kind": kind,
        "indexed": bool(options["index_a"]),
        "shared": bool(options.get("shared")),
        "threads": options["threads"],
        "calls": options["calls"],
        "pairs": len(values),
        "discarded": discarded,
        **load,
        "receipt": digest,
    }
    measures = ["wall", "cpu", "rss_mib"]
    if kind != "index":
        measures += [
            "startup",
            "loaded",
            "loaded_rate",
            "loaded_mib_s",
            "loaded_complete_rate",
        ]
        if kind == "cli":
            measures += ["rate", "mib_s", "complete_rate", "batch"]
        else:
            measures += ["api_cpu"]
    stats = {**header}
    for k in measures:
        x = [[v[s][k] for s in SIDES] for v in values]
        if k in ("complete_rate", "loaded_complete_rate") and np.min(x) == 0:
            continue
        high_cost = not (k.endswith(("rate", "mib_s")))
        summary = ratio(x, reverse=high_cost, confirm=confirm)
        summary["statistical_verdict"] = summary["verdict"]
        if load["pressure"] in ("high", "unknown"):
            summary["verdict"] = "inconclusive"
        stats.update(prefixed(k, summary))
    raw = []
    cards = []
    for side in SIDES:
        stats["peak_" + side] = max(v[side]["rss_mib"] for v in values)
        if kind != "index":
            stats["complete_" + side] = values[0][side]["eligible"]
        for r, v in enumerate(values):
            t = v[side]
            raw.append(
                {
                    "run": run,
                    "rep": r,
                    "order": "BA" if r % 2 else "AB",
                    "side": side,
                    "start": t["start"]["utc"],
                    "background_cores": t.get("background_cores"),
                    **{
                        k: t[k]
                        for k in measures
                        + [
                            "user",
                            "system",
                            "major_faults",
                            "minor_faults",
                            "involuntary_switches",
                        ]
                    },
                }
            )
            for device, meta in t["gpu"].items():
                cards.append(
                    {
                        "run": run,
                        "rep": r,
                        "side": side,
                        "device": device,
                        **{
                            k: v
                            for k, v in meta.items()
                            if k not in ("uuid", "pci_bus")
                        },
                    }
                )
    return stats, raw, cards


def scaling(summary, identity):
    ordered = {}
    for row in summary:
        if row["kind"] == "index":
            continue
        base = tuple(
            row[k]
            for k in (
                "mode",
                "host",
                "os",
                "arch",
                "devices",
                "input",
                "profile",
                "kind",
                "indexed",
                "shared",
                "calls",
            )
        ) + (identity[row["run"]],)
        group = ordered.setdefault(base, {})
        check(row["threads"] not in group, "duplicate setting")
        group[row["threads"]] = row
    result = []
    for group in ordered.values():
        if 1 not in group:
            continue
        for t, row in sorted(group.items()):
            for side in SIDES:
                for key in (
                    ["rate", "loaded_rate"] if row["kind"] == "cli" else ["loaded_rate"]
                ):
                    speed = row[f"{key}_{side}"] / group[1][f"{key}_{side}"]
                    result.append(
                        {
                            "run": row["run"],
                            "base": group[1]["run"],
                            "side": side,
                            "threads": t,
                            "measure": key,
                            "speedup": speed,
                            "efficiency": speed / t,
                        }
                    )
    return result


def report(root, seals, output):
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    summary = []
    raw = []
    cards = []
    identity = {}
    check(seals, "provide a map of runs to externally recorded checksums")
    for run, digest in seals.items():
        check(Path(run).name == run and run not in (".", ".."), "invalid run directory")
        config, values, n = read(root / run, digest)
        row, trials, device = summarize(config, values, n, digest, run)
        identity[run] = json.dumps(
            [
                config["manifest"]["hashes"],
                config["manifest"]["flags"],
                {
                    k: v
                    for k, v in config["platform"].items()
                    if k not in ("affinity", "cpu")
                },
            ],
            sort_keys=True,
        )
        summary.append(row)
        raw.extend(trials)
        cards.extend(device)
    curves = scaling(summary, identity)
    for name, rows in (
        ("results", summary),
        ("trials", raw),
        ("scaling", curves),
        ("devices", cards),
    ):
        if rows:
            csv(output / (name + ".csv"), rows)
    write(
        output / "manifest.json",
        {
            "checksums": seals,
            "reports": {p.name: sha(p) for p in sorted(output.glob("*.csv"))},
        },
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for k in ("root", "seals", "output"):
        cli.add_argument(k, type=Path)
    args = cli.parse_args()
    report(args.root, json.loads(args.seals.read_text()), args.output)
