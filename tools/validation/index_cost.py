"""Mac diagnostic. Isolate parsing from hashing, serialization and inference.

Run in the repository root. Only compile the project's own published sources.
The caller supplies separate A and B model directories and a fresh workspace.
"""

import argparse
import csv
import hashlib
import os
import statistics
import subprocess
from pathlib import Path

# The source for the final probe comes from the working checkout. Preserve its
# exact contents in the manifest, even for a locally built candidate.
versions = [
    ("9982d77", []),
    ("b40fe79", ["freq.tsv"]),
    ("9320276", ["brwac.tsv"]),
    ("f21826e", ["delaf.tsv", "hyp.tsv", "nouns.tsv"]),
    ("738c77c", []),
    ("d8523be", []),
    ("a3865ce", ["patterns.json"]),
    ("blocks", []),
]
tables = ["bra", "freq", "hyp", "brwac", "tep", "delaf", "nouns", "psy", "lsa"]
fields = ["total", *tables]
prefix = r"""
#include <chrono>
#include <cstdlib>
#include <iostream>
using Timer = std::chrono::steady_clock;
long long ticks[9]{};
int table = 0;
struct Probe {
  Timer::time_point start = Timer::now();
  ~Probe() {
    if (table >= 9) std::abort();
    ticks[table++] = std::chrono::duration_cast<std::chrono::nanoseconds>(
                       Timer::now() - start).count();
  }
};
"""
main = r"""
int main(int argc, char **argv) {
  using namespace nilc::lexical;
  if (argc != 2) return 2;
  auto start = Timer::now();
  Data data(argv[1]);
  auto t = std::chrono::duration_cast<std::chrono::nanoseconds>(
             Timer::now() - start).count();
  if (table != 9) return 1;
  std::cout << t;
  for (auto v: ticks) std::cout << ' ' << v;
  std::cout << ' ' << checksum(data.words) << ' ' << checksum(data.slots)
            << ' ' << checksum(data.frequencies) << ' ' << checksum(data.scores)
            << ' ' << checksum(data.strings) << '\n';
}
"""


def prepare(label, out, models):
    dest = out / label
    dest.mkdir()
    (dest / "models").mkdir()
    for key, path in models.items():
        (dest / "models" / key).symlink_to(path)
    files = ["src/index.cpp", "src/index.hpp", "include/nilc/engine.hpp"]
    if label == "blocks":
        files.append("src/lexical_lines.hpp")
    hashes = hashlib.sha256()
    for name in files:
        if label == "blocks":
            source = Path(name).read_bytes()
        else:
            source = subprocess.check_output(["git", "show", f"{label}:{name}"])
        hashes.update(hashlib.sha256(source).digest())
        if name == "src/index.cpp":
            text = source.decode()
            tag = "void lines(const string &file, F process) {"
            assert text.count(tag) == 1
            source = (
                prefix + text.replace(tag, tag + "\n  Probe probe;") + main
            ).encode()
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(source)
    brew = Path(subprocess.check_output(["brew", "--prefix"], text=True).strip())
    subprocess.run(
        [
            "clang++",
            "-std=gnu++2b",
            "-O3",
            "-DNDEBUG",
            "-ffp-contract=off",
            "-Xclang",
            "-fopenmp",
            "-Iinclude",
            f"-I{brew}/include",
            "src/index.cpp",
            "-o",
            "probe",
            f"-L{brew}/lib",
            "-ljson-c",
            f"-L{brew}/opt/libomp/lib",
            "-lomp",
        ],
        cwd=dest,
        check=True,
    )
    return hashes.hexdigest()


def study(a, b, out):
    out.mkdir(mode=0o700)
    models = {p.name: p for p in a.iterdir() if p.is_file()}
    manifest = {}
    for label, updates in versions:
        models.update({key: b / key for key in updates})
        manifest[label] = prepare(label, out, models)
    for key in (
        "config.json",
        "lsa.words",
        "patterns.json",
        *[k + ".tsv" for k in tables[:-1]],
    ):
        assert models[key].read_bytes() == (b / key).read_bytes(), key
    # Each measured version occupies each position once. Alternating offsets
    # balance carryover between consecutive versions (Williams design).
    n = len(versions)
    order = [0, 1, 7, 2, 6, 3, 5, 4]
    assert n == len(set(order)) == 8
    sums = {}
    rows = []
    with (out / "timings.csv").open("x") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["rep", "position", "version", "source", *fields, "sections"])
        for rep in range(-1, n):
            for position, base in enumerate(order):
                k = versions[(base + rep) % n][0]
                values = list(
                    map(
                        int,
                        subprocess.check_output(
                            ["./probe", "models"], cwd=out / k
                        ).split(),
                    )
                )
                elapsed, sections = values[: len(fields)], values[len(fields) :]
                assert len(sections) == 5 and sum(elapsed[1:]) <= elapsed[0]
                assert sums.setdefault(k, sections) == sections
                digest = hashlib.sha256(str(sections).encode()).hexdigest()
                writer.writerow([rep, position, k, manifest[k], *elapsed, digest])
                f.flush()
                if rep >= 0:
                    rows.append((k, elapsed))
    assert sums["a3865ce"] == sums["blocks"]
    print("version", *fields, "(ms)")
    for label, _ in versions:
        data = [times for k, times in rows if k == label]
        print(label, *(round(statistics.median(item) / 1e6, 2) for item in zip(*data)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("a", "b", "out"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    study(args.a.resolve(), args.b.resolve(), args.out.resolve())
