"""Exercise the Cholesky algorithm without testing AVX-512 instructions.

Compile a scratch copy of the guarded path, mapping its four intrinsics to
eight independent scalar operations. Do not enable any other x86 paths.
"""

import argparse
import os
import subprocess
import tempfile
from pathlib import Path

LANES = r"""
#include "span_data.hpp"
#include <array>
#include <cmath>
#include <iomanip>

using Lanes = std::array<double, 8>;
Lanes broadcast(double x) {
  Lanes v;
  v.fill(x);
  return v;
}
Lanes product(Lanes a, const Lanes& b) {
  for (size_t i=0; i<a.size(); i++) a[i] *= b[i];
  return a;
}
Lanes add_product(const Lanes& a, const Lanes& b, Lanes c) {
  for (size_t i=0; i<a.size(); i++) c[i] = std::fma(a[i], b[i], c[i]);
  return c;
}
Lanes subtract_product(const Lanes& a, const Lanes& b, Lanes c) {
  for (size_t i=0; i<a.size(); i++) c[i] = std::fma(-a[i], b[i], c[i]);
  return c;
}
"""

# Use the public test's own fixture builder for each revision. Position 1
# represents a single word. Its coordinates equal the first vector or a
# multiple of that vector. Both exact projections have cosine one.
CONTROL = r"""
int main(int argc, char** argv) {
  if (int rc = check_grid(argc, argv)) return rc;
  bool correct = true;
  for (int multiple : {1, 2}) {
    Series s(2, 0);
    for (int i=0; i<2; i++) {
      auto& e = s.v[i];
      e.x = {};
      e.x[0] = e.x[1] = i == 0 ? 1 : multiple;
      e.measure();
    }
    std::vector<double> out(1);
    if (!Cholesky{}.run(s.v, out)) return 3;
    std::cout << "multiple " << multiple << " score "
              << std::setprecision(17) << out.front() << std::endl;
    correct &= out.front() == 1.;
  }
  return correct ? 0 : 4;
}
"""


def generate(root, tmp):
    header = (root / "src/cholesky.hpp").read_text()
    replacements = {
        "#if defined(__AVX512F__)": "#if 1",
        "__m512d": "Lanes",
        "_mm512_fmadd_pd": "add_product",
        "_mm512_fnmadd_pd": "subtract_product",
        "_mm512_mul_pd": "product",
        "_mm512_set1_pd": "broadcast",
    }
    for old, new in replacements.items():
        if old not in header:
            raise ValueError(old)
        header = header.replace(old, new)
    if "512" in header:
        raise ValueError("unaudited instruction")
    (tmp / "cholesky.hpp").write_text(header)
    test = (root / "tests/cholesky.cpp").read_text()
    if test.count("#ifndef __AVX512F__") != 1 or test.count("int main(") != 1:
        raise ValueError("unexpected test")
    grid = test.replace("#ifndef __AVX512F__", "#if 0").replace(
        "int main(", "int check_grid("
    )
    src = tmp / "check.cpp"
    src.write_text(LANES + grid + CONTROL)
    return src


def run(root):
    with tempfile.TemporaryDirectory() as d:
        scratch = Path(d)
        src = generate(root, scratch)
        exe = scratch / "check"
        subprocess.run(
            [
                os.getenv("CXX", "c++"),
                "-std=c++23",
                "-O2",
                "-ffp-contract=off",
                "-I",
                root / "src",
                "-I",
                root / "tests",
                src,
                "-o",
                exe,
            ],
            check=True,
        )
        statuses = []
        for repair in (False, True):
            env = os.environ.copy()
            env.pop("NILC_CHOLESKY_REPAIR", None)
            if repair:
                env["NILC_CHOLESKY_REPAIR"] = "1"
            print("residual repair", repair, flush=True)
            statuses.append(subprocess.run([exe], env=env, check=False).returncode)
        print("exit codes", statuses)
        if any(statuses):
            raise SystemExit(1)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    run(cli.parse_args().root)
