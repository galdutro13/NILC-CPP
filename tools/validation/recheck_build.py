"""Build temporary A/B executables with nested thread-CPU timers.

The historical sources and the executables used in benchmarks stay untouched.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from panel import REV, require, sha
from snapshots import export

HEADER = Path(__file__).resolve().with_name("recheck_probe.hpp")


def instrument(source, side):
    src = source / "src"
    require(side in ("A", "B"), "unknown instrumented revision")

    def replace(filename, pattern, replacement):
        file = src / filename
        s = file.read_text()
        require(
            s.count(pattern) == 1,
            f"unexpected instrumentation site in {filename}: {pattern}",
        )
        file.write_text(s.replace(pattern, replacement))

    def enter(filename, pattern, kind):
        replace(
            filename,
            pattern,
            pattern + f"\n    RecheckProbe::Timer guard{kind}(RecheckProbe::{kind});",
        )

    shutil.copy(HEADER, src / HEADER.name)
    replace(
        "engine.cpp",
        '#include "profile.hpp"',
        '#include "profile.hpp"\n#include "recheck_probe.hpp"',
    )
    replace(
        "engine.cpp",
        "  checks.finish(write);",
        "  checks.finish(write);\n  rechecks.write(texts.size());",
    )
    enter(
        "projection.hpp",
        "void solve(std::span<const Embedding> cols, const Embedding &current,\n             const Embedding *first = nullptr) {",
        "Solve",
    )
    enter("lsa.hpp", "  void exact(const Lexicon &l) {", "Rebuild")
    enter(
        "lsa.hpp",
        "  void project(const Lexicon &l, optional<bool> gpu = nullopt) {",
        "SpanTotal",
    )
    enter("lsa.hpp", "              bool deferChecks = true) {", "Stable")
    enter(
        "lsa.hpp", '    if (fast && (repeat || getenv("NILC_VERIFY_QR"))) {', "Replay"
    )
    replace(
        "lsa.hpp",
        "    bool fast =",
        "    bool fast;\n    {\n    RecheckProbe::Timer guardQuick(RecheckProbe::Quick);\n    fast =",
    )
    replace(
        "lsa.hpp",
        "                                                    endings, span, saved));",
        "                                                    endings, span, saved));\n    }\n    rechecks.attempted += use;\n    rechecks.accepted += fast;",
    )
    replace(
        "lsa.hpp", "    lap.mark(Detail::Pairs);", "    }\n    lap.mark(Detail::Pairs);"
    )
    anchor = (
        "    if (differentLengths) {"
        if side == "A"
        else "    auto [mean, sigma] = cosineStats(sentences, pairDevice);"
    )
    # Keep 'mean' and 'sigma' in scope for their publication.
    if side == "B":
        text = (src / "lsa.hpp").read_text()
        start = text.index(anchor)
        end = text.index("    lap.mark(Detail::Pairs);", start)
        require(text[start:end].endswith("    }\n"), "pair end")
    replace(
        "lsa.hpp",
        anchor,
        "    rechecks.sentences = sentences.size();\n    {\n    RecheckProbe::Timer guardPairs(RecheckProbe::AllPairs);\n"
        + anchor,
    )
    replace(
        "pairs.hpp",
        "inline double referenceMean(const vector<Embedding> &v) {",
        "inline double referenceMean(const vector<Embedding> &v) {\n  std::optional<RecheckProbe::Timer> replayTime;\n  if (v.size() >= 14) replayTime.emplace(RecheckProbe::MeanReplay);",
    )
    enter(
        "run_checks.hpp", "               const Embedding *replacement) {", "Deferred"
    )
    if side == "A":
        enter(
            "within.hpp",
            "  double stream(const vector<Embedding> &v) const {",
            "StdReplay",
        )
        enter("lsa.hpp", "        if (allSingle && v.single) {", "Single")
    else:
        enter(
            "pair_moments.hpp",
            "inline double referenceDeviation(const vector<Embedding> &v) {",
            "StdReplay",
        )


def build(kenlm, output, side, check):
    exe = output / side
    revision = REV[side]
    receipt = output / (side + ".json")
    inputs = {
        "revision": revision,
        "header": sha(HEADER),
        "script": sha(Path(__file__)),
    }
    if receipt.is_file():
        require(
            json.loads(receipt.read_text()) == {**inputs, "sha": sha(exe)},
            "instrumented binary changed",
        )
        return
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        source = Path(tmp)
        export(revision[:7], revision, source)
        instrument(source, side)
        if check:
            print("patch verified", side)
            return
        env = {
            **os.environ,
            "KENLM": str(kenlm.resolve()),
            "JOBS": "1",
            "D": str(source / "work"),
            "BUILD_DIR": str(source / "build"),
            "PY": sys.executable,
        }
        with (output / (side + ".log")).open("xb") as stream:
            subprocess.run(
                ["bash", "tools/build_macos.sh", "-DBUILD_TESTING=OFF"],
                cwd=source,
                env=env,
                check=True,
                stdout=stream,
                stderr=subprocess.STDOUT,
            )
        require(not exe.exists(), "unexpected binary")
        shutil.copy2(source / "build/nilc-cpp", exe)
        with receipt.open("x") as stream:
            json.dump({**inputs, "sha": sha(exe)}, stream, indent=2)
    print("built", side, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("kenlm", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--check-only", action="store_true")
    a = p.parse_args()
    a.output.mkdir(mode=0o700, exist_ok=True, parents=True)
    for side in ("B", "A"):
        build(a.kenlm, a.output, side, a.check_only)
