#include <bits/stdc++.h>
using namespace std;
using Vec = array<double, 300>;
#include "aggregate.hpp"
#include "embedding.hpp"
#include "gpu_pairs.hpp"
#include "pairs.hpp"

// Isolated complete triangular sum with prepared host rows. Device times
// include both PCIe copies. Always compare all three aggregates first.
int main(int argc, char **argv) {
  if (argc != 2)
    throw invalid_argument("supply a CUDA device index");
  auto device = nilc::make_pairs(stoi(argv[1]), 2);
  mt19937 gen(8415);
  normal_distribution<float> normal;
  double use = 0;
  cout
      << "vectors,pairs,cpu_median_us,gpu_median_us,ratio,max_error_per_pair\n";
  for (int n : {2,   15,  16,  17,  31,  32,  33,  48,   64,   96,   127,
                128, 129, 192, 256, 384, 512, 768, 1024, 2048, 4096, 8192}) {
    FloatPairs rows;
    Within within;
    int begin = 0;
    for (int i = 0; i < n; i++) {
      Embedding z;
      z.single = true;
      for (auto &x : z.x)
        x = normal(gen);
      if (i % 11 == 0)
        z.x.fill(.125);
      z.measure();
      rows.add(z);
      if (i == 4 || i == n / 3 || i == n / 2 || i == n - 1)
        begin = i;
      within.first.push_back(begin);
    }
    auto test = [&](bool gpu) {
      within.sum = within.squares = {};
      within.device = gpu ? device.get() : nullptr;
      auto val = rows.sum(&within);
      return array{val, within.sum.sum + within.sum.err,
                   within.squares.sum + within.squares.err};
    };
    auto ref = test(false), got = test(true);
    double pairs = .5 * n * (n - 1), error = 0;
    for (int j = 0; j < 3; j++) {
      if (!isfinite(got[j]))
        return 1;
      error = max(error, abs(got[j] - ref[j]) / pairs);
    }
    if (error > 1e-13)
      return 2;
    auto bench = [&](bool gpu) {
      using Clock = chrono::steady_clock;
      vector<double> times;
      int reps = n < 512 ? 31 : n < 2048 ? 9 : 3;
      for (int r = 0; r < reps; r++) {
        auto a = Clock::now();
        auto t = test(gpu);
        use += t[0] + t[1] + t[2];
        times.push_back(
            chrono::duration<double, micro>(Clock::now() - a).count());
      }
      sort(times.begin(), times.end());
      return times[reps / 2];
    };
    double cpu = bench(false), gpu = bench(true);
    cout << n << "," << size_t(pairs) << "," << cpu << "," << gpu << ","
         << cpu / gpu << "," << error << "\n"
         << flush;
  }
  return !isfinite(use);
}
