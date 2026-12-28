#include <random>
#ifdef NILC_APPLE_MOMENTS
#include "moment_apple.hpp"
#include <Availability.h>
#if __MAC_OS_X_VERSION_MAX_ALLOWED >= 150000
#define ACCELERATE_NEW_LAPACK
#include <Accelerate/Accelerate.h>
#endif
#endif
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
  mutable int seen = 0;
  ScalarDevice() : PairDevice(2) {}
  nilc::PairTotals run(const void *data, const float *norms,
                       int n) const override {
    ++calls;
    seen = n;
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

// Check the public result and both moments against independent enumeration.
// Include repeated rows of both precisions and identical coordinates across
// precisions. A GPU must still see the original uncompressed float rows.
bool groupedCases() {
  mt19937_64 rng(496);
  uniform_real_distribution<double> noise(-.1, .1);
  ScalarDevice device;
  for (auto [nd, ns] : {pair{0, 64},
                        {1, 65},
                        {7, 131},
                        {8, 505},
                        {63, 0},
                        {64, 1},
                        {65, 126},
                        {127, 127},
                        {128, 128},
                        {129, 129},
                        {319, 130},
                        {320, 127},
                        {321, 259},
                        {384, 2},
                        {385, 0}}) {
    vector<Embedding> v(3); // zero vectors still count in the population
    int count = 0;
    for (int group = 0; group < 2; ++group) {
      for (int i = 0; i < (group ? ns : nd); ++i) {
        Embedding x;
        x.single = group;
        if (i == 0)
          x.x[0] = x.x[1] = 1.;
        else
          for (auto &z : x.x)
            z = float(noise(rng));
        x.measure();
        if (group && i == 0 && cosine(x, x) == 1.)
          return false;
        int copies = i == 0 ? 81 : 1 + (i % 9 == 2);
        v.insert(v.end(), copies, x);
        if (group)
          count += copies;
      }
    }
    shuffle(v.begin(), v.end(), rng);
    double mean = referenceMean(v), sigma = referenceDeviation(v);
    auto check = [&](const nilc::PairDevice *dev) {
      auto [m, s] = cosineStats(v, dev);
      return printed(m) == printed(mean) && printed(s) == printed(sigma) &&
             abs(m - mean) < 1e-12 && abs(s * s - sigma * sigma) < 1e-12;
    };
    if (!check(nullptr))
      return false;
    device.seen = 0;
    if (!check(&device) || device.seen != count)
      return false;
  }
  return true;
}

// Among r+1 rows with r copies of e1 and a final unit vector v,
// a fraction p of all pairs have cosine z=e1.v. The rest have cosine 1.
bool groupedTies() {
  constexpr size_t r = 128;
  const double p = 2. / (r + 1);
  vector<Embedding> v(r + 1);
  for (auto &x : v) {
    x.x[0] = 1;
    x.measure();
  }
  auto setLast = [&](double z) {
    v.back().x[0] = z;
    v.back().x[1] = sqrt(1 - z * z);
    v.back().measure();
  };
  for (double offset : {-1e-14, 0., 1e-14}) {
    setLast(1 - (1 - .989995) / p + offset);
    if (cosineStats(v).first != referenceMean(v))
      return false;
    setLast(1 - .123455 / sqrt(p * (1 - p)) + offset);
    if (cosineStats(v).second != referenceDeviation(v))
      return false;
  }
  return true;
}

int main() {
#if defined(NILC_APPLE_MOMENTS) && __MAC_OS_X_VERSION_MAX_ALLOWED >= 150000
  if (__builtin_available(macOS 15.0, *)) {
    // Check both operations, the pitch and restoration of the caller's mode.
    auto prior = BLASGetThreading();
    double a[] = {1, 2, 0, 3, 4, 0}, b[] = {5, 0, 6, 0}, c[4]{};
    if (!nilc::momentProduct(2, 2, 1, a, 3, b, 2, c) || c[0] != 23 ||
        c[1] != 34 || BLASGetThreading() != prior)
      return 10;
    if (!nilc::momentProduct(2, 2, 2, a, 3, a, 3, c) || c[0] != 10 ||
        c[2] != 14 || c[3] != 20 || BLASGetThreading() != prior)
      return 11;
  }
#endif
  if (!groupedCases())
    return 8;
  if (!groupedTies())
    return 9;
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
