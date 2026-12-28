"""Validate all three opt-in variants of #17. Quantify #17-19 sensitivities.

A score change in an unannotated text measures exposure, not accuracy.
"""

import argparse
import json
from pathlib import Path

import numpy as np
from boundaries import sha
from collect import command, execute, model_hashes
from impact import prefixed, write
from panel import (
    CORE,
    DEMO,
    check_inputs,
    draw,
    inventory,
    native,
    parts,
    require,
    same,
    table,
)
from survey import Design

MODES = {"meso": "mesoclisis", "inf": "infinitive", "inf+meso": "both"}
OBLIQUE = "oblique_pronouns_ratio"


def validate(args):
    w = args.root
    path = w / "analysis/language"
    dest = w / "analysis/variants"
    dest.mkdir(mode=0o700, exist_ok=True)
    proof = json.loads((path / "receipt.json").read_text())
    data = draw(w / "data")
    scores, _, executables = native(w, data)
    expected = inventory("B")
    require(
        model_hashes(args.models) == expected and executables["B"] == sha(args.exe),
        "candidate changed",
    )
    observed = {}
    for panel, group in parts(data):
        trace = path / (panel + ".json")
        src = w / "data" / (panel + ".parquet")
        ids = check_inputs(src, group)
        check = proof[panel]
        require(
            check["output"] == sha(trace)
            and check["candidate"] == sha(w / "results" / (panel + "-B-core.parquet")),
            "stale counts",
        )
        rows = json.loads(trace.read_text())
        require([v["id"] for v in rows] == ids, "counts out of order")
        for v in rows:
            uid = v["id"]
            base = scores["B"][uid]
            require(
                v["base"]["ratio"] == base[OBLIQUE]
                and v["M_filter"]["ratio"] == base[DEMO],
                "inconsistent baseline",
            )
            observed[uid] = v
        for key, opt in MODES.items():
            dst = dest / (panel + "-" + opt + ".parquet")
            log = dst.with_suffix(".log")
            save = dst.with_suffix(".json")
            cmd = command(args.exe, args.models, src, dst, "core", True) + [
                "--experimental-obliques",
                opt,
            ]
            config = {
                "src": sha(src),
                "exe": sha(args.exe),
                "models": expected,
                "counts": sha(trace),
                "cmd": cmd,
            }
            if save.exists():
                prior = json.loads(save.read_text())
                require(
                    all(prior[k] == v for k, v in config.items())
                    and prior["log"] == sha(log)
                    and prior["out"] == sha(dst),
                    "invalid previous result",
                )
            else:
                seconds = execute(cmd, log, False)
                require(
                    sha(args.exe) == config["exe"] and sha(src) == config["src"],
                    "changed inputs",
                )
            require(
                f"experimental oblique_pronouns_ratio: {opt}" in log.read_text(),
                "variant not marked",
            )
            total = 0
            for uid, row in zip(ids, table(dst, ids, "core"), strict=True):
                b = scores["B"][uid]
                require(
                    row[OBLIQUE] == observed[uid][key]["ratio"]
                    and 0 <= row[OBLIQUE] <= 1,
                    "oblique recount",
                )
                require(
                    all(same(b[k], row[k]) for k in CORE if k != OBLIQUE),
                    "unrelated metric affected",
                )
                total += b[OBLIQUE] != row[OBLIQUE]
            if not save.exists():
                config.update(
                    log=sha(log),
                    out=sha(dst),
                    seconds=seconds,
                    n=len(ids),
                    changed=total,
                )
                with save.open("x") as f:
                    json.dump(config, f, indent=2)
            print(panel, opt, len(ids), total, flush=True)
    require(model_hashes(args.models) == expected, "models changed")
    return data, [observed[r["uid"]] for r in data]


def metrics(meta, rows):
    design = Design(meta)
    contrasts = [("17", "base", v) for v in MODES] + [
        ("18", "M_filter", "MF_filter"),
        ("19", "M_filter", "M_all"),
        ("18+19", "M_filter", "MF_all"),
    ]
    result = []
    for issue, source, target in contrasts:

        def counts(label, key):
            return sum(r[label].get("counts", r[label]).get(key, 0) for r in rows)

        x, y = [np.asarray([r[k]["ratio"] for r in rows]) for k in (source, target)]
        diff = y - x
        event = x != y
        result.append(
            {
                "issue": issue,
                "base": source,
                "alternative": target,
                "changed": int(event.sum()),
                "increase": int((diff > 0).sum()),
                "decrease": int((diff < 0).sum()),
                **prefixed("p", design.intervals(event[:, None], binary=True)[0]),
                "absolute": float(np.average(np.abs(diff), weights=design.w)),
                "signed": float(np.average(diff, weights=design.w)),
                "max_absolute": float(abs(diff).max()),
                **{
                    f"{k}_{v}": counts(label, k)
                    for k in ("num", "den", "pair", "filtered")
                    for v, label in (("base", source), ("alternative", target))
                },
            }
        )
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("root", "exe", "models", "output"):
        cli.add_argument(arg, type=Path)
    args = cli.parse_args()
    meta, rows = validate(args)
    write(args.output, metrics(meta, rows))
