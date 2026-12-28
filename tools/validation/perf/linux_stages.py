"""Build each historical CPU control from its own revision on the target Linux host.

Separate Git export and compilation so the host can be offline without Git.
The receipt on the export host must be transferred independently of the trees.
The resulting binaries are for controls.py, never for timing.
"""

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pyarrow
from signature import check, sha

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from panel import REV, TOOLS
from trajectory import STAGES

REVISIONS = [REV["A"], *(s["revision"] for s in STAGES)]
PREFIXES = [rev[:7] for rev in REVISIONS]


def save(path, data):
    with path.open("x") as out:
        json.dump(data, out, indent=2, sort_keys=True)
        out.write("\n")


def inventory(directory):
    files = {}
    for path in sorted(directory.rglob("*")):
        check(not path.is_symlink(), "unexpected symlink in export")
        if path.is_file():
            files[str(path.relative_to(directory))] = sha(path)
    check("CMakeLists.txt" in files and "src/engine.cpp" in files, "incomplete export")
    return files


def export(root):
    root.mkdir(mode=0o700)
    manifest = {}
    for rev in REVISIONS:
        dest = root / rev[:7]
        dest.mkdir()
        archive = subprocess.check_output(
            [
                "git",
                "archive",
                "--format=tar",
                rev,
                "--",
                "CMakeLists.txt",
                "cmake",
                "examples",
                "include",
                "src",
            ],
            cwd=TOOLS.parent,
        )
        actual = (
            subprocess.check_output(["git", "get-tar-commit-id"], input=archive)
            .decode()
            .strip()
        )
        check(actual == rev, "archive revision")
        subprocess.run(["tar", "xf", "-", "-C", dest], input=archive, check=True)
        manifest[rev] = inventory(dest)
    receipt = root / "sources.json"
    save(receipt, manifest)
    print(sha(receipt))


def verify(root, digest):
    receipt = root / "sources.json"
    check(sha(receipt) == digest, "source manifest")
    entries = json.loads(receipt.read_text())
    check(set(entries) == set(REVISIONS), "wrong revisions")
    for rev in REVISIONS:
        check(inventory(root / rev[:7]) == entries[rev], f"changed source {rev}")
    return entries


def build(a):
    check(platform.system() == "Linux" and a.jobs > 0, "Linux build required")
    check((a.kenlm / "lm/model.hh").is_file(), "KenLM not found")
    for name in ("blas", "lapack"):
        check((a.netlib / f"lib{name}.so.3").is_file(), "netlib not found")
    entries = verify(a.source, a.seal)
    a.out.mkdir(mode=0o700, exist_ok=True)
    flags = [
        "-G",
        "Ninja",
        "-DCMAKE_BUILD_TYPE=Release",
        "-DBUILD_TESTING=OFF",
        "-DNILC_CUDA=OFF",
        "-DNILC_ORDERED_BLAS=ON",
        f"-DNETLIB={a.netlib.resolve()}",
        f"-DKENLM={a.kenlm.resolve()}",
        f"-DARROW_HOME={pyarrow.get_library_dirs()[0]}",
    ]
    for i, rev in enumerate(REVISIONS, 1):
        key = rev[:7]
        if a.only and key not in a.only:
            continue
        result = a.out / key
        receipt = result.with_suffix(".json")
        expected = {
            "revision": rev,
            "sources": a.seal,
            "options": flags,
            "arch": platform.machine(),
        }
        if receipt.exists():
            stored = json.loads(receipt.read_text())
            check(
                stored["inputs"] == expected
                and stored["binary"] == sha(result)
                and stored["config"] == sha(result.with_suffix(".cmake"))
                and stored["log"] == sha(result.with_suffix(".log")),
                "stale control",
            )
            print("checked", key, flush=True)
            continue
        check(not result.exists(), "unsealed binary")
        with (
            tempfile.TemporaryDirectory() as tmp,
            result.with_suffix(".log").open("wb") as log,
        ):
            work = Path(tmp)
            for cmd in [
                ["cmake", "-S", str(a.source / key), "-B", tmp, *flags],
                [
                    "cmake",
                    "--build",
                    tmp,
                    "--target",
                    "nilc-cpp",
                    "--parallel",
                    str(a.jobs),
                ],
            ]:
                subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True)
            check(
                entries[rev] == inventory(a.source / key),
                "source changed during compilation",
            )
            shutil.copy2(work / "CMakeCache.txt", result.with_suffix(".cmake"))
            shutil.copy2(work / "nilc-cpp", result)
        save(
            receipt,
            {
                "inputs": expected,
                "binary": sha(result),
                "config": sha(result.with_suffix(".cmake")),
                "log": sha(result.with_suffix(".log")),
            },
        )
        print(i, len(REVISIONS), key, sha(result), flush=True)
    verify(a.source, a.seal)


if __name__ == "__main__":
    os.umask(0o077)
    check(
        len(PREFIXES) == len(set(PREFIXES)) and REVISIONS[-1] == REV["B"],
        "unexpected stages",
    )
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="mode", required=True)
    for name in ("export", "check", "build"):
        cmd = sub.add_parser(name)
        cmd.add_argument("source", type=Path)
        if name != "export":
            cmd.add_argument("seal")
        if name == "build":
            cmd.add_argument("out", type=Path)
            cmd.add_argument("--kenlm", type=Path, required=True)
            cmd.add_argument("--netlib", type=Path, required=True)
            cmd.add_argument("--jobs", type=int, default=1)
            cmd.add_argument("--only", nargs="+", choices=PREFIXES)
    args = p.parse_args()
    if args.mode == "export":
        export(args.source)
    elif args.mode == "build":
        build(args)
    else:
        print(len(verify(args.source, args.seal)), "verified")
