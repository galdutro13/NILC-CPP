"""Extract two local decisions in the CUDA sources for exact scalar checks.

No device emulation. Synchronization, transfers, scheduling, warp arithmetic
and device code generation are outside these tests.
"""

import argparse
import os
import subprocess
import tempfile
from pathlib import Path

COMMON = r"""

#include "gpu_pairs.hpp"
#include <algorithm>
#include <cmath>
#include <iostream>
#include <vector>

using namespace std;
using nilc::PairTotals;
struct Index {
  int x, y;
};
Index blockIdx, gridDim, threadIdx;
float mul(float a, float b) { return a * b; }
float add(float a, float b) { return a + b; }
float divide(float a, float b) { return a / b; }
void reduce(PairTotals x, PairTotals *out) {
  out->all += x.all;
  out->squared += x.squared;
}

"""
PAIRS = r"""

// One sentence per paragraph. Signed basis vectors scaled by powers of two
// have exact cosines in {-1, 0, 1}, independent of reduction order.
int check_pairs() {
  int failed = 0;
  long long total = 0;
  for (int n : {2,   3,   15,  16,  17,  31,  32,  33,  48,  64,   96,  127,
                128, 129, 192, 255, 256, 361, 384, 512, 768, 1024, 1025}) {
    vector<float> matrix(n * dim), norms(n);
    vector<size_t> boundaries(n);
    long long sums[3]{}, counts[3]{};
    for (int i = 0; i < n; ++i) {
      int axis = i % 3, sign = (i % 5 == 0 ? -1 : 1);
      norms[i] = float(1 << (i % 4));
      matrix[i * dim + axis] = sign * norms[i];
      sums[axis] += sign;
      counts[axis]++;
      boundaries[i] = i;
    }
    int blocks = (n + side - 1) / side, count = blocks * (blocks + 1) / 2;
    int last = min(256, (count + threads - 1) / threads);
    vector<PairTotals> partial(count), result(last);
    for (int y = 0; y < blocks; ++y)
      for (int x = 0; x < blocks; ++x) {
        blockIdx = {x, y};
        tiles(matrix.data(), norms.data(), BOUNDARY n, partial.data());
      }
    gridDim = {last, 1};
    for (int x = 0; x < last; ++x)
      for (int j = 0; j < threads; ++j) {
        threadIdx = {j, 0};
        blockIdx = {x, 0};
        fold(partial.data(), count, result.data());
      }
    PairTotals actual{};
    for (auto value : result)
      reduce(value, &actual);
    long long expect = 0, squared = 0;
    for (int a = 0; a < 3; ++a) {
      expect += (sums[a] * sums[a] - counts[a]) / 2;
      squared += counts[a] * (counts[a] - 1) / 2;
    }
    total += 1LL * n * (n - 1) / 2;
    if (actual.all != expect || actual.squared != squared) {
      cout << "n " << n << " E " << expect << "," << squared << " A "
           << actual.all << "," << actual.squared << "\n";
      failed++;
    }
  }
  cout << "pairs " << total << " failed sets " << failed << "\n";
  return failed;
}

"""
SPAN = r"""

int check_span() {
  // One job with 301 positions, 300 orthogonal targets and a separately
  // held first vector. Sweep that vector through the transformed basis.
  int failed = 0;
  vector<Row> m(d + 1);
  for (auto &v : m)
    v.den = 1;
  for (int axis = 0; axis < d; ++axis) {
    vector<Step> out(d + 1);
    double y[d]{}, suffix[d + 1]{};
    y[axis] = 1.;
    for (int j = d - 1; j >= 0; --j) {
      suffix[j] = suffix[j + 1] + y[j] * y[j];
      out[j + 1].rank = j;
      out[j + 1].tail = 1.;
      out[j + 1].inserted = 1;
    }
    for (int lane = 0; lane < lanes * warps; ++lane) {
      threadIdx = {lane, 0};
      FIXED
    }
    for (int i = 1; i <= d; ++i)
      if (out[i].score != double(axis == i - 1) || out[i].unsafe) {
        cout << "column " << i << " axis " << axis << " score " << out[i].score
             << "\n";
        failed++;
      }
  }
  cout << "targets " << d * d << " failed " << failed << "\n";
  return failed;
}
int main() {
  int a = check_pairs(), b = check_span();
  return int(a != 0) + 2 * int(b != 0);
}

"""


def section(s, start, end):
    i = s.index(start)
    return s[i : s.index(end, i + len(start))]


def source(root):
    a = (root / "src/similarity.cu").read_text()
    b = (root / "src/span.cu").read_text()
    old = "const size_t *__restrict__ first" in a
    parts = section(a, "constexpr int side", "__device__ PairTotals warpSum")
    tiles = section(a, "__global__ void tiles", "__global__ void fold")
    for k, v in [
        ("int t = threadIdx.x;", "for (int t=0;t<threads;++t){"),
        ("__syncthreads();", "} for (int t=0;t<threads;++t){"),
    ]:
        if tiles.count(k) != 1:
            raise ValueError("unrecognized tile control")
        tiles = tiles.replace(k, v)
    parts += tiles + "}\n" + section(a, "__global__ void fold", "struct Buffer")
    parts += PAIRS.replace("BOUNDARY", "boundaries.data()," if old else "")
    parts += section(b, "constexpr int d =", "constexpr unsigned mask")
    parts += section(b, "struct Row", "struct Slice") + section(
        b, "__device__ bool uncertain", "// A warp owns"
    )
    parts += SPAN.replace(
        "FIXED", section(b, "int i = threadIdx.x + 1;", "for (i = d + 1 + w;")
    )
    for k, v in [
        ("__global__", ""),
        ("__device__", ""),
        ("__shared__", ""),
        ("__fadd_rn", "add"),
        ("__fmul_rn", "mul"),
        ("__fdiv_rn", "divide"),
    ]:
        parts = parts.replace(k, v)
    return COMMON + parts


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("--sanitize", action="store_true")
    a = cli.parse_args()
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "test.cpp"
        path.write_text(source(a.root))
        subprocess.run(
            [
                os.getenv("CXX", "c++"),
                "-std=c++23",
                "-I",
                a.root / "src",
                "-ffp-contract=off",
                "-O2",
                *(
                    ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"]
                    if a.sanitize
                    else []
                ),
                path,
                "-o",
                path.with_suffix(""),
            ],
            check=True,
        )
        raise SystemExit(subprocess.run([path.with_suffix("")], check=False).returncode)
