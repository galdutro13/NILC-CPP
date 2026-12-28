"""Run one sealed, balanced AB/BA comparison per fresh directory.

Only a complete confirmatory series can produce a verdict. Controls must be
prepared independently of both warm-up and timing, including the AB mask.
"""

import argparse
import json
import os
import platform
import re
import sys
from pathlib import Path

import pyarrow.parquet as pq
from signature import PROFILES, api, check, parquet, sha, source
from timing import MIB, cli_times, measure, platform_info, utc, validate_cards

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from panel import REV, parse_log
from resources import equivalent_inventory
from trajectory import ALLOWED, STAGES

SIDES = "AB"
TOOLS = Path(__file__).resolve().parent


def schedule(n):
    yield -1, "AB"
    for i in range(n):
        yield i, "BA" if i % 2 else "AB"


def write(path, data):
    with path.open("x") as stream:
        json.dump(data, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def controls(path, digest, src, shared=False):
    seal = path / "seal.json"
    check(sha(seal) == digest, "unrecognized control seal")
    meta = json.loads(seal.read_text())
    check(("shared" in meta) == shared, "resource experiment differs from seal")
    ids, info = source(src)
    check(
        meta["revs"] == REV
        and info == meta["input"]
        and sha(path / "input.bin") == info["content"],
        "input or revisions changed",
    )
    check(len(meta["stages"]) == len(STAGES), "missing transition")
    for step, delta in zip(STAGES, meta["stages"], strict=True):
        issue = step["issue"]
        check(
            delta["issue"] == issue and set(delta["columns"]) <= ALLOWED[issue],
            "unexpected change",
        )
    base = {}
    completeness = {}
    for side in SIDES:
        values = {}
        for profile in PROFILES:
            f = path / f"{side}-{profile}.parquet"
            record = f.with_suffix(".json")
            saved = json.loads(record.read_text())
            check(
                meta["receipts"][record.name] == sha(record)
                and saved["src"] == info["sha256"]
                and saved["rev"] == REV[side]
                and saved["models"] == equivalent_inventory(side, shared)
                and saved["output"] == sha(f)
                and saved["log"] == sha(f.with_suffix(".log")),
                "stale control",
            )
            values[profile] = parquet(f, profile, ids, profile == "full")
        check(
            not values["full"].subset(PROFILES["core"]).delta(values["core"]).any(),
            "bad profile intersection",
        )
        base[side] = values
        f = path / f"{side}-full.parquet"
        fails = parse_log(f.with_suffix(".log"), len(ids)) if side == "B" else {}
        skipped = {
            i
            for i, x in enumerate(
                pq.read_table(f, columns=["lx_omitted"])[0].to_pylist(), 1
            )
            if x
        }
        completeness[side] = {
            "failed_rows": sorted(set(fails) | skipped),
            "failures": fails,
        }
    for profile, cross in meta["cross"].items():
        check(
            base["A"][profile].cross(base["B"][profile]) == cross,
            "unapproved difference",
        )
    check(set(meta["cross"]) == set(PROFILES), "incomplete approvals")
    return ids, info, base, completeness, meta


def env(args):
    ignored = (
        "NILC_",
        "OMP_",
        "KMP_",
        "GOMP_",
        "MKL_",
        "BLIS_",
        "OPENBLAS_",
        "VECLIB_",
    )
    data = {k: v for k, v in os.environ.items() if not k.startswith(ignored)}
    data.update(
        OMP_NUM_THREADS=str(args.threads),
        OMP_DYNAMIC="FALSE",
        OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        VECLIB_MAXIMUM_THREADS="1",
        BLIS_NUM_THREADS="1",
    )
    if args.kind == "cli":
        data["NILC_TIMING"] = "1"
    if args.devices:
        data["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
        if args.verify_gpu:
            data.update(NILC_CUDA_STATS="1", NILC_VERIFY_CUDA="1", NILC_VERIFY_GRAM="1")
    return data


def config(args, side):
    suffix = side.lower()
    return tuple(getattr(args, k + "_" + suffix) for k in ["build", "models", "index"])


def files(args):
    current = {
        "source": args.input,
        "seal": args.controls / "seal.json",
        "binary": args.controls / "input.bin",
    }
    for k in (
        "api.cpp",
        "api.cmake",
        "signature.py",
        "bench.py",
        "timing.py",
        "resources.py",
    ):
        current[k] = TOOLS / k
    for side in SIDES:
        build, models, index = config(args, side)
        for f in ("nilc-cpp", "bench-api", "CMakeCache.txt"):
            current[side + "/" + f] = build / f
        if index:
            current[side + "/index"] = index
        for path in sorted(models.iterdir()):
            if path.is_file():
                current[side + "/models/" + path.name] = path
        for profile in PROFILES:
            for suff in ("log", "parquet", "json"):
                name = f"{side}-{profile}.{suff}"
                current["controls/" + name] = args.controls / name
    return current


def flags(cache):
    keys = (
        "CMAKE_BUILD_TYPE",
        "CMAKE_CXX_COMPILER",
        "CMAKE_C_COMPILER",
        "CMAKE_CXX_FLAGS",
        "CMAKE_CXX_FLAGS_RELEASE",
        "CMAKE_OSX_ARCHITECTURES",
        "NILC_IPO",
        "NILC_ORDERED_BLAS",
        "NILC_CUDA",
        "NILC_GPU_ARCHS",
        "NILC_PGO",
        "ARROW_HOME",
        "NETLIB",
        "KENLM",
    )
    parsed = {}
    for line in cache.read_text().splitlines():
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        name = k.split(":")[0]
        if name in keys:
            parsed[name] = v
    return parsed


def stat(args):
    def identify(p):
        s = p.stat()
        return (
            str(p.resolve()),
            s.st_dev,
            s.st_ino,
            s.st_size,
            s.st_mtime_ns,
            s.st_ctime_ns,
        )

    return {k: identify(p) for k, p in files(args).items()}


def check_stat(args, expected, when):
    current = stat(args)
    if current != expected:
        fields = ("path", "device", "inode", "size", "mtime", "ctime")
        changes = {}
        for key in sorted(expected.keys() | current.keys()):
            if key not in expected or key not in current:
                changes[key] = ["file set"]
            elif current[key] != expected[key]:
                changes[key] = [
                    f
                    for i, f in enumerate(fields)
                    if expected[key][i] != current[key][i]
                ]
        raise ValueError(f"input changed {when}: {changes}")


def manifest(args):
    listed = files(args)
    hashes = {k: sha(v) for k, v in listed.items()}
    compare = None
    paths = {}
    for side in SIDES:
        build, models, index = config(args, side)
        opts = flags(build / "CMakeCache.txt")
        check(
            opts["CMAKE_BUILD_TYPE"] == "Release"
            and "CMAKE_CXX_COMPILER" in opts
            and (not args.devices or opts["NILC_CUDA"] == "ON"),
            "wrong build",
        )
        check(compare is None or compare == opts, "unequal build flags")
        compare = opts
        prefix = side + "/models/"
        check(
            {k[len(prefix) :]: v for k, v in hashes.items() if k.startswith(prefix)}
            == equivalent_inventory(side, args.shared),
            "wrong models",
        )
        paths[side] = {
            "build": str(build),
            "models": str(models),
            "index": str(index) if index else None,
        }
    check(hashes["seal"] == args.seal, "control changed")
    return {"hashes": hashes, "flags": compare, "paths": paths}


def commands(args, side, output):
    build, models, index = config(args, side)
    cli = build / "nilc-cpp"
    if args.kind == "index":
        return [str(cli), "index", "--models", str(models), "--output", str(output)]
    if args.kind == "api":
        return [
            str(build / "bench-api"),
            str(args.controls / "input.bin"),
            str(models),
            args.profile,
            str(index or "-"),
            str(args.threads),
            args.devices or "-",
            str(args.calls),
        ]
    core = args.profile == "core"
    return (
        [
            str(cli),
            "extract",
            "--models",
            str(models),
            "--threads",
            str(args.threads),
            "--profile",
            args.profile,
            "--batch-size",
            "8192" if core else "2048",
            "--prefetch",
            "1" if core else "0",
            "--audit",
            "0",
            "--input",
            str(args.input),
            "--output",
            str(output),
        ]
        + (["--index", str(index)] if index else [])
        + (["--devices", args.devices] if args.devices else [])
    )


def compare_output(actual, reference):
    check(
        not reference.delta(actual).any()
        and reference.fingerprint() == actual.fingerprint(),
        "different metric, order or null mask",
    )


def trial(args, side, path, expected, data, environment):
    ids, info, base, complete, _ = data
    path.mkdir()
    stdout = path / "stdout"
    stderr = path / "stderr"
    target = path / "out"
    check_stat(args, expected, "before measurement")
    command = commands(args, side, target)
    metrics = measure(command, environment, stdout, stderr, args.devices)
    check_stat(args, expected, "during measurement")
    extra = {"cmd": command, "side": side, "stdout": sha(stdout), "stderr": sha(stderr)}
    if args.kind == "index":
        check(target.is_file() and target.stat().st_size > 0, "invalid index")
        extra.update(index=sha(target), bytes=target.stat().st_size)
        target.unlink()
    else:
        ref = base[side][args.profile]
        if args.kind == "api":
            values, info_time = api(stdout, args.profile, ids, args.calls)
            check(
                info_time["loaded"] + info_time["startup"] <= metrics["wall"],
                "inconsistent API timer",
            )
        else:
            values = parquet(target, args.profile, ids)
            info_time = cli_times(stdout, stderr, len(ids), metrics["wall"])
            if side == "B" and args.profile == "full":
                check(
                    parse_log(stderr, len(ids)) == complete[side]["failures"],
                    "failure state or position changed",
                )
            extra["parquet"] = sha(target)
        compare_output(values, ref)
        extra.update(fingerprint=values.fingerprint(), **info_time)
        eligible = info["n"] - (
            len(complete[side]["failed_rows"]) if args.profile == "full" else 0
        )
        calls = info_time["calls"]
        extra.update(
            eligible=eligible,
            rate=info["n"] * calls / metrics["wall"],
            loaded_rate=info["n"] * calls / info_time["loaded"],
            complete_rate=eligible * calls / metrics["wall"],
            loaded_complete_rate=eligible * calls / info_time["loaded"],
            mib_s=info["bytes"] * calls / MIB / metrics["wall"],
            loaded_mib_s=info["bytes"] * calls / MIB / info_time["loaded"],
        )
    result = {**metrics, **extra}
    write(path / "record.json", result)
    return result


def valid_pair(pair):
    measures = [pair[s][k] for s in SIDES for k in ("start", "end")]
    if len({r.get("supply") for r in measures}) != 1:
        return "power source changed"
    if any(pair[s]["swaps"] for s in SIDES):
        return "swapping in process"
    for r in measures:
        if any(
            int(x) < 100
            for x in re.findall(
                r"CPU_(?:Speed|Scheduler)_Limit\s*=\s*(\d+)", r.get("thermal", "")
            )
        ):
            return "thermal or scheduling limit"
    return None


def validate(args):
    check(args.threads > 0 and args.pairs >= 1 and args.calls >= 1, "nonpositive count")
    check(args.calls == 1 or args.kind == "api", "calls apply only to the API")
    check(
        args.mode != "confirm"
        or (args.pairs >= 10 and args.pairs % 2 == 0 and args.host == "native"),
        "balanced native series required",
    )
    check(
        args.mode == "check" or not args.verify_gpu,
        "verification work must be separate",
    )
    check(bool(args.index_a) == bool(args.index_b), "one-sided index")
    check(
        not args.index_a or not args.index_a.samefile(args.index_b),
        "different index required on each side",
    )
    check(not args.build_a.samefile(args.build_b), "different builds required")
    if args.kind == "index":
        check(
            not args.devices and not args.index_a and args.threads == 1, "index setup"
        )
    if args.devices:
        check(
            platform.system() == "Linux" and validate_cards(args.devices),
            "CUDA requires Linux",
        )
    else:
        check(not args.verify_gpu, "no devices")
    if platform.system() == "Linux":
        check(len(os.sched_getaffinity(0)) >= args.threads, "not enough allocated CPUs")
    else:
        check(args.threads <= os.cpu_count(), "thread oversubscription")


def main(args):
    validate(args)
    root = args.output
    root.mkdir(exist_ok=False, parents=True, mode=0o700)
    expected = stat(args)
    integrity = manifest(args)
    data = controls(args.controls, args.seal, args.input, args.shared)
    ids, info, _, _, meta = data
    configuration = {
        k: str(v) if isinstance(v, Path) else v for k, v in vars(args).items()
    }
    environment = env(args)
    purpose = {
        "created": utc(),
        "platform": platform_info(),
        "options": configuration,
        "manifest": integrity,
        "input": info,
        "cross": meta["cross"],
        "artifacts": meta["artifacts"],
        "profile": args.profile,
        "environment": {
            k: v
            for k, v in environment.items()
            if k.startswith(
                ("OMP_", "NILC_", "OPENBLAS_", "VECLIB_", "BLIS_", "MKL_", "CUDA_")
            )
        },
    }
    write(root / "config.json", purpose)
    committed = sha(root / "config.json")
    ledger = []
    payload = {}
    discarded = []
    for rep, order in schedule(args.pairs):
        for attempt in range(3):
            d = root / f"pair{rep:03d}-{attempt}"
            d.mkdir()
            pair = {}
            for side in order:
                check(sha(root / "config.json") == committed, "configuration changed")
                print(
                    utc(),
                    args.kind,
                    args.profile,
                    args.threads,
                    rep,
                    attempt,
                    side,
                    flush=True,
                )
                v = trial(args, side, d / side, expected, data, environment)
                if args.kind == "api":
                    check(
                        v["payload"] == payload.setdefault(side, v["payload"]),
                        "API values or status payloads changed between runs",
                    )
                if args.kind == "index":
                    check(
                        v["index"] == payload.setdefault(side, v["index"]),
                        "inconsistent index",
                    )
                pair[side] = v
            reason = valid_pair(pair)
            row = {
                "rep": rep,
                "order": order,
                "location": d.name,
                "invalid": reason,
                "receipts": {s: sha(d / s / "record.json") for s in SIDES},
            }
            write(d / "pair.json", row)
            if reason:
                discarded.append(row)
                continue
            ledger.append(row)
            break
        else:
            raise RuntimeError("three consecutive invalid pairs")
    check_stat(args, expected, "after measurement")
    check(
        manifest(args) == integrity and sha(root / "config.json") == committed,
        "manifest changed during campaign",
    )
    controls(args.controls, args.seal, args.input, args.shared)
    write(
        root / "complete.json",
        {"end": utc(), "config": committed, "accepted": ledger, "discarded": discarded},
    )
    print(
        "verified",
        len(ids),
        len(ledger) - 1,
        "pairs",
        len(discarded),
        "discarded",
        sha(root / "complete.json"),
        flush=True,
    )


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--input", type=Path, required=True)
    cli.add_argument("--controls", type=Path, required=True)
    cli.add_argument("--seal", required=True)
    for side in SIDES.lower():
        for op in ("models", "build", "index"):
            cli.add_argument(f"--{op}-{side}", type=Path, required=op != "index")
    cli.add_argument("--kind", choices=["cli", "api", "index"], required=True)
    cli.add_argument("--profile", choices=sorted(PROFILES), required=True)
    cli.add_argument("--threads", type=int, required=True)
    cli.add_argument("--pairs", type=int, required=True)
    cli.add_argument("--calls", type=int, default=1)
    cli.add_argument("--devices")
    cli.add_argument("--verify-gpu", action="store_true")
    cli.add_argument(
        "--shared", action="store_true", help="sensitivity with equal lexical records"
    )
    cli.add_argument("--mode", required=True, choices=["check", "pilot", "confirm"])
    cli.add_argument("--host", required=True, choices=["native", "virtual"])
    return cli


if __name__ == "__main__":
    os.umask(0o077)
    main(parser().parse_args())
