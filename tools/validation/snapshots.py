"""Build frozen macOS executables from Git objects without switching branches.

Each snapshot is independent, with one exception for each half of the #25
and #26 commit. Paths must be private. Pre-install the build dependencies
documented in docs/MACOS.md and supply the same local KenLM source tree.
"""

import argparse
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from boundaries import sha
from panel import REV, TOOLS, require
from trajectory import STAGES

ROOT = TOOLS.parent
ISOLATE = {"only25": "src/markup.hpp", "only26": "src/engine.cpp"}
COMBINED = STAGES[0]["revision"]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def targets():
    yield REV["A"][:7], REV["A"]
    for s in STAGES:
        yield s["revision"][:7], s["revision"]
    for name in ISOLATE:
        yield name, REV["A"]


def export(name, ref, directory):
    require(
        git("rev-parse", ref + "^{commit}").decode().strip() == ref, "wrong revision"
    )
    subprocess.run(
        ["tar", "xf", "-", "-C", directory], input=git("archive", ref), check=True
    )
    if name in ISOLATE:
        files = (
            git(
                "diff",
                "--name-only",
                ref,
                COMBINED,
                "--",
                "src",
                "include",
                "cmake",
                "CMakeLists.txt",
            )
            .decode()
            .splitlines()
        )
        # The only build change links ICU into the test executable.
        cmake = git("show", ref + ":CMakeLists.txt")
        filtered = cmake.replace(
            b"target_link_libraries(test-markup PRIVATE ${nilc_pcre})",
            b"target_link_libraries(test-markup PRIVATE ${nilc_pcre} ${nilc_icu})",
        )
        require(
            set(files) == set(ISOLATE.values()) | {"CMakeLists.txt"}
            and filtered == git("show", COMBINED + ":CMakeLists.txt"),
            "unexpected change in combined commit",
        )
        f = ISOLATE[name]
        (directory / f).write_bytes(git("show", COMBINED + ":" + f))
        require(
            git("hash-object", directory / f).strip()
            == git("rev-parse", COMBINED + ":" + f).strip(),
            "incomplete substitution",
        )


def build(args, name, ref):
    dest = args.out / name
    receipt = dest.with_suffix(".json")
    requested = {
        "rev": ref,
        "override": ISOLATE.get(name),
        "combined": COMBINED if name in ISOLATE else None,
    }
    if receipt.exists():
        saved = json.loads(receipt.read_text())
        require(
            saved["source"] == requested
            and all(sha(args.out / k) == v for k, v in saved["artifacts"].items())
            and name in saved["artifacts"],
            "stale binary",
        )
        return
    with tempfile.TemporaryDirectory(dir=args.out) as tmp:
        source = Path(tmp)
        export(name, ref, source)
        if args.check_only:
            print("verified", name)
            return
        side = next((s for s in ("A", "B") if name == REV[s][:7]), None)
        build = source / "build"
        env = dict(
            os.environ,
            D=str(source / "work"),
            BUILD_DIR=str(build),
            KENLM=str(args.kenlm.resolve()),
            PY=os.sys.executable,
        )
        cmd = [
            "bash",
            "tools/build_macos.sh",
            "-DBUILD_TESTING=" + ("ON" if side else "OFF"),
        ]
        with dest.with_suffix(".log").open("wb") as out:
            subprocess.run(
                cmd,
                cwd=source,
                env=env,
                stdout=out,
                stderr=subprocess.STDOUT,
                check=True,
            )
        files = {name: "nilc-cpp"}
        if side:
            files["markup-" + side] = "test-markup"
        for target, artifact in files.items():
            require(not (args.out / target).exists(), "unexpected existing file")
            shutil.copy2(build / artifact, args.out / target)
        saved = {
            "source": requested,
            "artifacts": {k: sha(args.out / k) for k in files},
        }
        with receipt.open("x") as out:
            json.dump(saved, out, indent=2)
        print("built", name, flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    cli.add_argument("--kenlm", type=Path)
    cli.add_argument("--check-only", action="store_true")
    cli.add_argument("--only", nargs="+", choices=[name for name, _ in targets()])
    args = cli.parse_args()
    os.umask(0o077)
    require(
        args.check_only or (args.kenlm and (args.kenlm / "lm/model.hh").is_file()),
        "missing --kenlm",
    )
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    for name, ref in targets():
        if not args.only or name in args.only:
            build(args, name, ref)
