#include "rounding.hpp"
#include <cstdint>
#include <iostream>
#include <limits>
using nilc::publication::roundMetric;

namespace {
std::uint64_t count = 0, artificial = 0;

bool check(double value, int lower) {
  // The unscaled double can lie on either side of this midpoint even
  // when its scaled double is exactly n + 0.5. A single fused operation
  // recovers the sign of the residual without rounding the product first.
  const double midpoint = lower + 0.5;
  const double residual = std::fma(value, 1e5, -midpoint);
  const double expected =
      (lower + (residual > 0 || (residual == 0 && lower % 2))) / 1e5;
  const double scaled = value * 1e5;
  const double numpy =
      (lower + (scaled > midpoint || (scaled == midpoint && lower % 2))) / 1e5;
  ++count;
  artificial += (expected != numpy);
  for (double sign : {1., -1.}) {
    for (auto key : {"verbs_max", "content_word_min", "oblique_pronouns_ratio",
                     "lsa_adj_mean", "concretude_1_25_ratio"})
      if (roundMetric(key, sign * value) != sign * expected)
        return false;
    for (auto key : {"verbs_standard_deviation", "lsa_span_mean", "lsa_all_std",
                     "familiaridade_mean", "idade_aquisicao_std"})
      if (roundMetric(key, sign * value) != sign * numpy)
        return false;
  }
  return true;
}

template <class T> bool neighbors(T center, int lower) {
  const auto inf = std::numeric_limits<T>::infinity();
  return check(std::nextafter(center, -inf), lower) && check(center, lower) &&
         check(std::nextafter(center, inf), lower);
}
} // namespace

int main() {
  if (roundMetric("familiaridade_mean", 3.337565) != 3.33756 ||
      roundMetric("idade_aquisicao_std", 0.277285) != 0.27728)
    return 1;
  if (roundMetric("pronouns_min", 1. / 320) != 0.00313 ||
      roundMetric("content_word_max", 3. / 320) != 0.00937 ||
      roundMetric("pronouns_standard_deviation", 1. / 320) != 0.00312 ||
      roundMetric("pronouns_max", 1. / 64) != 0.01562 ||
      roundMetric("nouns_min", 3. / 64) != 0.04688)
    return 1;
  for (int i = 0; i < 100000; ++i) {
    const double x = (i + 0.5) / 1e5;
    if (!neighbors(x, i) || !neighbors(static_cast<float>(x), i)) {
      std::cerr << "rounding failed at (" << i << " + 0.5)/100000\n";
      return 2;
    }
  }
  std::cout << count << " inputs per sign, " << artificial
            << " different float/NumPy results per sign\n";
  return count == 600000 && artificial ? 0 : 3;
}
