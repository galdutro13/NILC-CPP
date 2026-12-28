#pragma once
#include "pair_blocks.hpp"
// Reproduce all_pairs and NumPy's pairwise reduction without storing
// the quadratic list. Use this twice at a variance rounding boundary.
inline double referenceDeviation(const vector<Embedding> &v) {
  if (v.size() < 2)
    return 0.;
  size_t pairs = v.size() * (v.size() - 1) / 2;
  auto pass = [&](double mean, bool squared) {
    size_t i = 0, j = 1;
    auto reduce = [&](auto &self, size_t n) -> double {
      if (n > 128) {
        size_t h = n / 2 / 8 * 8;
        auto left = self(self, h);
        return left + self(self, n - h);
      }
      array<double, 128> a;
      for (size_t k = 0; k < n; k++) {
        double x = cosine(v[i], v[j]);
        a[k] = squared ? (x - mean) * (x - mean) : x;
        if (++j == v.size())
          j = ++i + 1;
      }
      return pairSum(a.data(), n);
    };
    return reduce(reduce, pairs) / pairs;
  };
  return sqrt(pass(pass(0., false), true));
}

// Unordered pairs with at least one double row use a double dot.
// With rows D (double) and S (single) normalized and scaled by the
// square root of their multiplicities, the sum of squared cosines
// between different groups is
//   (||D' D||_F² - sum_i ||d_i||⁴)/2 + <D' D, S' S>_F.
// The single-single term must instead preserve ordered float32 arithmetic.
// Zero rows contribute zero but remain in the population denominator.
struct MixedSquares {
  using Rows = PairBlocks::Rows;
  static constexpr size_t dim = PairBlocks::dim, block = 128;
  static constexpr size_t elements = dim * (dim + 1) / 2;
  vector<double> lower;
  double diagonal = 0;
  MixedSquares(Rows rows, bool single) : lower(elements) {
    const size_t ld = PairBlocks::stride(dim);
    vector<double> part(dim * dim), panel(block * ld);
    Mean self;
    while (!rows.empty()) {
      size_t n = min(block, rows.size());
      for (size_t i = 0; i < n; ++i) {
        Vec x;
        double scale = rows[i].scale();
        for (size_t j = 0; j < dim; ++j)
          x[j] = rows[i].v->x[j] * scale;
        if (!single) {
          double squared = dot(x, x);
          self.add(squared * squared);
        }
        copy(x.begin(), x.end(), panel.data() + i * ld);
      }
      PairBlocks::cross(n, dim, dim, panel.data(), ld, panel.data(), ld,
                        part.data());
      auto p = lower.data();
      for (size_t i = 0; i < dim; ++i) {
#pragma omp simd
        for (size_t j = 0; j <= i; ++j)
          p[j] += part[dim * i + j];
        p += i + 1;
      }
      rows = rows.subspan(n);
    }
    diagonal = self.sum + self.err;
  }
  double product(const MixedSquares &other) const {
    Mean total;
    size_t offset = 0;
    for (size_t i = 0; i < dim; ++i) {
      double sum = 0;
#pragma omp simd reduction(+ : sum)
      for (size_t j = 0; j < i; ++j)
        sum += lower[offset + j] * other.lower[offset + j];
      offset += i;
      total.add(2 * sum + lower[offset] * other.lower[offset]);
      ++offset;
    }
    return total.sum + total.err;
  }
  // For a small D, form D D' and blocks of S D' directly. Take only
  // the strict lower triangle for D D'. This avoids two full Grams.
  static double direct(Rows d, Rows s) {
    const size_t m = d.size();
    const size_t ld = PairBlocks::stride(m),
                 ls = PairBlocks::stride(min(s.size(), block));
    vector<double> x(dim * ld), y(dim * ls);
    vector<double> part(m * max(m, min(s.size(), block)));
    Mean total;
    PairBlocks::pack(d, x.data(), ld);
    auto reduce = [&](const double *p, size_t len, size_t pitch) {
      PairBlocks::cross(dim, len, m, p, pitch, x.data(), ld, part.data());
      for (size_t i = 0; i < len; ++i) {
        double sum = 0;
        const size_t limit = p == x.data() ? i : m;
#pragma omp simd reduction(+ : sum)
        for (size_t j = 0; j < limit; ++j) {
          const double q = part[m * i + j];
          sum += q * q;
        }
        total.add(sum);
      }
    };
    reduce(x.data(), m, ld);
    while (!s.empty()) {
      size_t n = min(block, s.size());
      PairBlocks::pack(s.first(n), y.data(), ls);
      reduce(y.data(), n, ls);
      s = s.subspan(n);
    }
    return total.sum + total.err;
  }
  static double sum(Rows d, Rows s) {
    if (d.empty())
      return 0;
    if (d.size() < 8 || d.size() + s.size() < 4096 / d.size()) {
      Mean total;
      for (size_t i = 0; i < d.size(); ++i) {
        auto add = [&](PairRow r) {
          double c = cosine(*d[i].v, *r.v);
          total.add(d[i].copies * r.copies * (c * c));
        };
        for (auto r : d.first(i))
          add(r);
        for (auto r : s)
          add(r);
      }
      return total.sum + total.err;
    }
    if (d.size() < 320)
      return direct(d, s);
    MixedSquares z(d, false);
    return (z.product(z) - z.diagonal) * .5 +
           (!s.empty() ? z.product(MixedSquares(s, true)) : 0.);
  }
};

inline double pairDeviation(const vector<Embedding> &v, double mean,
                            double meanSquare) {
  double variance = max(0., meanSquare - mean * mean);
  double sigma = sqrt(variance);
  // Cosines are bounded by 1 plus rounding. Allow for the 300-term
  // products, the compensated moments, normalized prefix sums in the
  // mean and the blocked Gram reduction. Guard in variance space at zero.
  double tie = (floor(sigma * 1e5) + .5) / 1e5;
  double margin =
      1e-12 + 16 * numeric_limits<double>::epsilon() *
                  (v.size() / MixedSquares::block + abs(mean) * v.size());
  if (!(abs(variance - tie * tie) > margin))
    return referenceDeviation(v);
  if (getenv("NILC_VERIFY_PAIRS")) {
    auto r = referenceDeviation(v);
    if (nearbyint(sigma * 1e5) != nearbyint(r * 1e5))
      throw logic_error("all-pairs variance mismatch");
  }
  return sigma;
}
