#pragma once
// lsa_all_std is defined only on pairs within a paragraph. Retain its
// boundaries instead of all n*(n-1)/2 similarities. The verification path
// streams exactly the same pair order and NumPy reduction tree twice.
struct Within {
  const nilc::PairDevice *device = nullptr;
  vector<size_t> ends, first;
  Mean sum, squares;
  size_t pairs = 0;
  void add(double x) {
    sum.add(x);
    squares.add(x * x);
  }
  void close(size_t end) {
    size_t length = end - (ends.empty() ? 0 : ends.back());
    if (length)
      pairs += length * (length - 1) / 2;
    ends.push_back(end);
  }
  // Mixed and double pairs use the scalar reference dot product.
  // All nonzero single pairs are contributed by FloatPairs::sum.
  void mixed(const vector<Embedding> &v) {
    vector<size_t> others;
    size_t begin = 0;
    for (auto end : ends) {
      others.clear();
      size_t base = first.size();
      for (size_t i = begin; i < end; i++) {
        if (v[i].single && v[i].norm) {
          first.push_back(base);
          for (auto j : others)
            add(cosine(v[j], v[i]));
        } else {
          for (size_t j = begin; j < i; j++)
            add(cosine(v[j], v[i]));
          others.push_back(i);
        }
      }
      begin = end;
    }
  }
  double stream(const vector<Embedding> &v) const {
    if (!pairs)
      return 0.;
    auto pass = [&](double mean, bool squared) {
      size_t paragraph = 0, start = 0, i = 1, j = 0;
      auto reduce = [&](auto &self, size_t n) -> double {
        if (n > 128) {
          size_t h = n / 2 / 8 * 8;
          auto left = self(self, h);
          return left + self(self, n - h);
        }
        array<double, 128> a;
        for (size_t k = 0; k < n; k++) {
          while (i >= ends[paragraph]) {
            start = ends[paragraph++];
            i = start + 1;
            j = start;
          }
          double x = cosine(v[j], v[i]);
          a[k] = squared ? (x - mean) * (x - mean) : x;
          if (++j == i) {
            j = start;
            ++i;
          }
        }
        return pairSum(a.data(), n);
      };
      return reduce(reduce, pairs) / pairs;
    };
    return sqrt(pass(pass(0., false), true));
  }
  double result(const vector<Embedding> &v) const {
    if (!pairs)
      return 0.;
    if (sum.n != double(pairs))
      throw logic_error("incomplete within-paragraph pairs");
    double mean = sum.value();
    double variance = max(0., squares.value() - mean * mean);
    double sigma = sqrt(variance);
    // Compare in variance space, including near zero. Cosines are
    // bounded by 1 plus rounding. This guard exceeds the accumulated
    // error of the pairwise tree and the compensated moments for the
    // input length limit. Replay the reference at decimal boundaries.
    double tie = (floor(sigma * 1e5) + .5) / 1e5;
    if (!(abs(variance - tie * tie) > 1e-12))
      return stream(v);
    if (getenv("NILC_VERIFY_PAIRS")) {
      auto r = stream(v);
      if (nearbyint(sigma * 1e5) != nearbyint(r * 1e5))
        throw logic_error("within-paragraph variance mismatch");
    }
    return sigma;
  }
};
