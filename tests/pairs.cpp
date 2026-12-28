#include <random>
#include "standard.hpp"
using namespace std;
using Vec = array<double, 300>;
#include "aggregate.hpp"
#include "embedding.hpp"
#include "gpu_pairs.hpp"
#include "pairs.hpp"
#include "pair_benchmark.hpp"

string printed(double value) {
  char buffer[64];
  auto end = to_chars(buffer, buffer + 64, value, chars_format::fixed, 5);
  return string(buffer, end.ptr);
}

// Exercise the device boundary even on hosts without CUDA. Use scalar
// row-major iteration, independent of the CPU tiles and device reduction.
struct ScalarDevice : nilc::PairDevice {
  mutable int calls = 0;
  ScalarDevice() : PairDevice(2) {}
  nilc::PairTotals run(const void *data, const float *norms,
                       int n) const override {
    ++calls;
    auto rows = static_cast<const FloatPairs::Row *>(data);
    long double total = 0, squares = 0;
    for (int i = 0; i < n; ++i)
      for (int j = i + 1; j < n; ++j) {
        float product = 0;
        for (size_t k = 0; k < rows[i].size(); ++k)
          product += rows[i][k] * rows[j][k];
        double c = product / (norms[i] * norms[j]);
        total += c;
        squares += c * c;
      }
    return {double(total), double(squares)};
  }
};
int main() {
  int runs = 0;
  double checksum = 1.;
  auto elapsed = medianPairMicros(3, checksum, [&] {
    ++runs;
    return array{-0.5, 0.25};
  });
  if (runs != 3 || checksum != 0.25 || !isfinite(elapsed) || elapsed < 0)
    return 7;
  mt19937_64 rng(1245);
  uniform_real_distribution<double> noise(-.001, .001);
  ScalarDevice device;
  for (int mode = 0; mode < 5; mode++)
    for (int n : {0,  1,  2,  13, 14,  15,  16,  17,  18,  20,  31,  32,
                  33, 63, 64, 65, 299, 300, 301, 383, 384, 385, 509, 900}) {
      vector<Embedding> rows(n);
      for (int i = 0; i < n; i++) {
        auto &v = rows[i];
        if (mode == 4 && i % 2 == 0)
          continue;
        v.single = mode == 0 || (mode >= 2 && rng() % 2);
        for (auto &x : v.x)
          x = v.single ? double(float(noise(rng))) : noise(rng);
        if (mode == 3 && i >= 3)
          v = rows[i % 3];
        v.measure();
      }
      vector<double> all;
      for (int i = 0; i < n; ++i)
        for (int j = i + 1; j < n; ++j)
          all.push_back(cosine(rows[i], rows[j]));
      auto expected = referenceMean(rows);
      auto [actual, result] = cosineStats(rows);
      auto sigma = deviation(all);
      if (sigma != referenceDeviation(rows) ||
          nearbyint(sigma * 1e5) != nearbyint(result * 1e5))
        return 3;
      if (printed(expected) != printed(actual) ||
          abs(expected - actual) > 1e-12)
        return 1;
      if (n <= 65) {
        auto [mean, stddev] = cosineStats(rows, &device);
        if (printed(mean) != printed(expected) ||
            printed(stddev) != printed(sigma))
          return 4;
      }
    }
  if (!device.calls)
    return 5;
  // A single nonzero pair among 300. Tune it to straddle a decimal tie.
  vector<Embedding> rows(25);
  for (double d : {-1e-15, 0., 1e-15}) {
    double z = 300 * .000005 + d;
    rows[0].x[0] = 1;
    rows[0].measure();
    rows[1].x[0] = z;
    rows[1].x[1] = sqrt(1 - z * z);
    rows[1].measure();
    if (cosineStats(rows).first != referenceMean(rows))
      return 2;
    // For one nonzero c, population deviation is |c| sqrt(299)/300.
    z = 300 * .000005 / sqrt(299.) + d;
    rows[1].x[0] = z;
    rows[1].x[1] = sqrt(1 - z * z);
    rows[1].measure();
    if (cosineStats(rows).second != referenceDeviation(rows))
      return 6;
  }
}
