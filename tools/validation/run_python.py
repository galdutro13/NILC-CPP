"""Collect pinned NILC-Metrix results without changing the reference source.

Run with the reference PostgreSQL service on the specified Docker network.
Run individual groups in a fresh private campaign, then combine them. A
timeout retains completed calls and never pretends an unattempted call
succeeded. A new pass can target just the missing fields.
"""

import argparse
import hashlib
import json
import os
import subprocess
import time
import uuid
from pathlib import Path

import pyarrow.parquet as pq
from boundaries import sha
from panel import CORE, FULL, REV, check_inputs, draw, require
from reference import Ledger, events

IMAGE = "sidleal/nilcmetrix@sha256:b0d2e46834ee8fb56200648aa69f881f1e63f9cc7168de22617cd566bf456f65"
DATABASE = "f89794028231a3374414c0695be377d901090e579221b2a45d996fba7d15ab83"
ORACLE = Path(__file__).with_name("oracle_progress.py").resolve()
EAGER_V1 = "7427a8cbe9942a3209331ba080a356f1537a8826ba6faab196db3709a6b121bb"
SLOW = {
    "overlap": {"arg_ovl", "stem_ovl"},
    "all": {"lsa_all_mean", "lsa_all_std"},
    "given": {"lsa_givenness_mean", "lsa_givenness_std"},
    "span": {"lsa_span_mean", "lsa_span_std"},
}
GROUPS = {
    "full": set(FULL),
    "core": set(CORE),
    "linear": set(CORE) - set.union(*SLOW.values()),
    "dep": {"dep_distance"},
    "syntax": set(FULL) - set(CORE) - {"dep_distance"},
    **SLOW,
}


def verify(repo):
    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()

    require(
        git("rev-parse", "HEAD") == REV["R"]
        and not git("status", "--porcelain", "--", "text_metrics"),
        "reference code changed",
    )
    require(
        sha(repo / "env/cohmetrix_pt_br") == DATABASE,
        "unrecognized reference database dump",
    )
    return {"ref": REV["R"], "db": DATABASE, "image": IMAGE, "oracle": sha(ORACLE)}


def run(args, identity, sample_id, text, text_sha, metrics, index):
    path = args.run / f"doc-{index:04d}"
    target = path.with_suffix(".log")
    receipt = path.with_suffix(".json")
    config = {
        **identity,
        "id": sample_id,
        "sha": text_sha,
        "timeout": args.timeout,
        "memory": args.memory,
        "eager": not args.lazy,
        "names": sorted(metrics),
        "network": args.network,
    }
    if receipt.exists():
        stored = json.loads(receipt.read_text())
        require(
            all(stored[k] == v for k, v in config.items())
            and stored["output"] == sha(target),
            "different prior call",
        )
        return
    require(
        hashlib.sha256(text.encode()).hexdigest() == text_sha, "source text changed"
    )
    name = "nilc-validation-" + uuid.uuid4().hex
    command = [
        "docker",
        "run",
        "--rm",
        "--name",
        name,
        "--network",
        args.network,
        "--platform",
        "linux/amd64",
        "-i",
        "--memory",
        args.memory,
        "--memory-swap",
        args.memory,
        "-e",
        "OPENBLAS_NUM_THREADS=1",
        "-e",
        "OMP_NUM_THREADS=1",
        "-e",
        "PYTHONHASHSEED=42",
        "-e",
        f"NILC_REFERENCE_EAGER={int(not args.lazy)}",
        "-e",
        "PYTHONPATH=/opt/text_metrics",
        "-e",
        "PYTHONDONTWRITEBYTECODE=1",
        "-e",
        "PYTHONWARNINGS=ignore",
        "-v",
        f"{args.reference.resolve()}/text_metrics:/opt/text_metrics/text_metrics:ro",
        "-v",
        f"{ORACLE}:/audit.py:ro",
        "--entrypoint",
        "python3",
        IMAGE,
        "/audit.py",
        ",".join(sorted(metrics)),
    ]
    start = time.monotonic()
    with target.open("xb") as stream, path.with_suffix(".err").open("xb") as err:
        try:
            result = subprocess.run(
                command,
                input=(
                    json.dumps([sample_id, text], ensure_ascii=False) + "\n"
                ).encode(),
                stdout=stream,
                stderr=err,
                timeout=args.timeout,
                check=False,
            )
            rc = result.returncode
        except subprocess.TimeoutExpired:
            subprocess.run(
                ["docker", "stop", "-t", "4", name], capture_output=True, check=False
            )
            rc = 124
    completed = events(target, metrics, {sample_id})
    n = len(completed.get(sample_id, {}).get("values", {}))
    config.update(status=rc, output=sha(target), elapsed=time.monotonic() - start, n=n)
    with receipt.open("x") as out:
        json.dump(config, out, indent=2)
    print(index, rc, n, len(metrics), round(config["elapsed"], 1), flush=True)
    require(rc != 0 or sample_id in completed, "reference failed to start")


def supported(cfg):
    if cfg["oracle"] == EAGER_V1:
        return "eager" not in cfg
    return cfg["oracle"] == sha(ORACLE) and type(cfg.get("eager")) is bool


def merge(meta, directories):
    ledger = Ledger(meta)
    labels = set()
    for directory in directories:
        require(
            directory.name not in labels and directory.is_dir(),
            "invalid or duplicate pass",
        )
        labels.add(directory.name)
        for path in sorted(directory.glob("doc-*.json")):
            cfg = json.loads(path.read_text())
            uid = cfg["id"]
            output = path.with_suffix(".log")
            require(
                cfg["sha"] == ledger.ids[uid]
                and cfg["ref"] == REV["R"]
                and cfg["db"] == DATABASE
                and cfg["image"] == IMAGE
                and supported(cfg)
                and sha(output) == cfg["output"],
                "changed Python result or inputs",
            )
            names = set(cfg["names"])
            row = events(output, names, {uid}).get(uid, {})
            require(len(row.get("values", {})) == cfg["n"], "lost reference calls")
            ledger.add(uid, directory.name, row, names, cfg["status"])
    return ledger


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--reference", type=Path)
    cli.add_argument("--network")
    cli.add_argument("--run", type=Path, help="private directory for this pass")
    cli.add_argument("--prior", nargs="+", type=Path, default=[])
    cli.add_argument("--merge", action="store_true")
    cli.add_argument("--group", choices=sorted(GROUPS), default="full")
    cli.add_argument("--lazy", action="store_true", help="load only requested resources")
    cli.add_argument("--timeout", type=int, default=3600)
    cli.add_argument("--memory", default="5g")
    cli.add_argument("--begin", type=int, default=0)
    cli.add_argument("--end", type=int, default=1200)
    args = cli.parse_args()
    os.umask(0o077)
    src = args.root / "data/main.parquet"
    meta = draw(args.root / "data")
    check_inputs(src, meta)
    ledger = merge(meta, args.prior)
    if args.merge:
        require(args.prior and args.run is None, "provide --prior for a fresh merge")
        dest = args.root / "analysis/reference.jsonl"
        dest.parent.mkdir(exist_ok=True)
        summary = ledger.write(dest)
        with dest.with_suffix(".json").open("x") as out:
            json.dump({"ref": REV["R"], "output": sha(dest), **summary}, out, indent=2)
        print(summary)
        return
    require(
        args.run and args.reference and args.network,
        "need --run, --reference and --network",
    )
    require(
        0 <= args.begin < args.end <= len(meta) and args.timeout > 0,
        "invalid interval or timeout",
    )
    identity = verify(args.reference)
    args.run.mkdir(parents=True, exist_ok=True)
    table = pq.read_table(src)
    for i in range(args.begin, args.end):
        row = meta[i]
        uid = row["uid"]
        need = GROUPS[args.group] - {
            k for k, v in ledger.values[uid].items() if not isinstance(v, str)
        }
        if need:
            run(args, identity, uid, table["text"][i].as_py(), row["text_sha"], need, i)
    require(verify(args.reference) == identity, "reference changed during run")


if __name__ == "__main__":
    main()
