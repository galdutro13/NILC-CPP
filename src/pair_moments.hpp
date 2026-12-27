#pragma once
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
// For long inputs avoid quadratic work on those pairs. With normalized
// rows D (double) and S (single), the squared dot products sum to
//   (||D' D||_F² - sum_i ||d_i||⁴)/2 + <D' D, S' S>_F.
// The single-single term must instead preserve ordered float32 arithmetic.
// Zero rows contribute zero but remain in the population denominator.
struct MixedSquares {
  static constexpr size_t dim = 300, block = 128;
  static constexpr size_t elements = dim * (dim + 1) / 2;
  vector<double> lower;
  double diagonal = 0;
  MixedSquares(const vector<Embedding> &v, bool single) : lower(elements) {
    vector<double> part(elements);
    size_t n = 0;
    Mean self;
    auto flush = [&] {
      for (size_t i = 0; i < elements; ++i)
        lower[i] += part[i];
      ranges::fill(part, 0.);
      n = 0;
    };
    for (const auto &row : v) {
      if (!row.norm || row.single != single)
        continue;
      Vec x;
      double scale = 1. / row.norm;
      for (size_t j = 0; j < dim; ++j)
        x[j] = row.x[j] * scale;
      if (!single) {
        double squared = dot(x, x);
        self.add(squared * squared);
      }
      auto p = part.data();
      for (size_t i = 0; i < dim; ++i) {
#pragma omp simd
        for (size_t j = 0; j <= i; ++j)
          p[j] += x[i] * x[j];
        p += i + 1;
      }
      if (++n == block)
        flush();
    }
    if (n)
      flush();
    diagonal = self.sum + self.err;
  }
  double product(const MixedSquares &other) const {
    Mean total;
    size_t offset = 0;
    for (size_t i = 0; i < dim; ++i) {
      for (size_t j = 0; j <= i; ++j, ++offset)
        total.add((i == j ? 1. : 2.) * lower[offset] * other.lower[offset]);
    }
    return total.sum + total.err;
  }
  static double sum(const vector<Embedding> &v, size_t doubles,
                    size_t singles) {
    if (!doubles)
      return 0;
    if (doubles < 384) {
      Mean total;
      for (size_t i = 0; i < v.size(); ++i) {
        if (!v[i].norm || v[i].single)
          continue;
        for (size_t j = 0; j < v.size(); ++j)
          if ((j < i || v[j].single) && v[j].norm) {
            double x = cosine(v[i], v[j]);
            total.add(x * x);
          }
      }
      return total.sum + total.err;
    }
    MixedSquares d(v, false);
    return (d.product(d) - d.diagonal) * .5 +
           (singles ? d.product(MixedSquares(v, true)) : 0.);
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
