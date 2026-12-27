#pragma once
#include "pair_moments.hpp"
// NILC uses float32 for an all-known sentence, including the dot product
// when both sentences are float32. Summing the normalized vectors is not
// equivalent in that case. Accumulate across independent pairs instead,
// with exactly the same 300 additions per lane as in sdot.
struct FloatPairs {
  using Row = array<float, 300>;
  vector<Row> rows;
  vector<float> norms;
  void add(const Embedding &v) {
    if (!v.norm)
      return;
    auto &row = rows.emplace_back();
    ranges::copy(v.x, row.begin());
    norms.push_back(float(v.norm));
  }
  nilc::PairTotals sum(const nilc::PairDevice *device) const {
    static_assert(sizeof(Row) == 300 * sizeof(float));
    if (!device || rows.size() < device->minimum ||
        rows.size() > nilc::PairDevice::capacity)
      return direct();
    auto got = device->run(rows.data(), norms.data(), rows.size());
    if (getenv("NILC_VERIFY_PAIRS")) {
      auto ref = direct();
      double total = .5 * rows.size() * (rows.size() - 1);
      if (!(abs(got.all - ref.all) <= 1e-13 * total &&
            abs(got.squared - ref.squared) <= 1e-13 * total))
        throw logic_error("CUDA cosine sums mismatch");
    }
    return got;
  }
  nilc::PairTotals direct() const {
    constexpr size_t width = 16, block = 4;
    alignas(64) float panel[300][width];
    size_t n = rows.size();
    Mean total, squares;
    for (size_t base = 0; base + 1 < n; base += width) {
      size_t cols = min(width, n - base);
      for (size_t k = 0; k < 300; k++) {
        for (size_t j = 0; j < cols; j++)
          panel[k][j] = rows[base + j][k];
        for (size_t j = cols; j < width; j++)
          panel[k][j] = 0;
      }
      for (size_t i = base + 1; i < n; i += block) {
        alignas(64) float p[block][width]{};
        auto &a = rows[i], &b = rows[min(n - 1, i + 1)],
             &c = rows[min(n - 1, i + 2)], &d = rows[min(n - 1, i + 3)];
        for (size_t k = 0; k < 300; k++) {
#pragma omp simd
          for (size_t j = 0; j < width; j++) {
            p[0][j] += panel[k][j] * a[k];
            p[1][j] += panel[k][j] * b[k];
            p[2][j] += panel[k][j] * c[k];
            p[3][j] += panel[k][j] * d[k];
          }
        }
        for (size_t r = 0; r < min(n - i, block); r++) {
          auto limit = min(i + r - base, width);
          for (size_t j = 0; j < limit; j++) {
            double c = p[r][j] / (norms[base + j] * norms[i + r]);
            total.add(c);
            squares.add(c * c);
          }
        }
      }
    }
    return {total.sum + total.err, squares.sum + squares.err};
  }
};
inline double referenceMean(const vector<Embedding> &v) {
  Mean all;
  for (size_t i = 1; i < v.size(); i++)
    for (size_t j = 0; j < i; j++)
      all.add(cosine(v[j], v[i]));
  return all.value();
}
pair<double, double> cosineStats(const vector<Embedding> &v,
                                 const nilc::PairDevice *device = nullptr) {
  if (v.size() < 2)
    return {};
  double count = .5 * v.size() * (v.size() - 1);
  if (v.size() < 14) {
    Mean all, squared;
    for (size_t i = 1; i < v.size(); i++)
      for (size_t j = 0; j < i; j++) {
        double c = cosine(v[j], v[i]);
        all.add(c);
        squared.add(c * c);
      }
    return {all.value(), pairDeviation(v, all.value(), squared.value())};
  }
  // Mixed and double pairs have a double dot. Factor their sum as
  // sum_i d_i . D_<i + D . S for the sums of normalized rows D and S.
  Vec doubles{}, singles{};
  FloatPairs pairs;
  Mean total;
  size_t nDouble = 0;
  pairs.rows.reserve(v.size());
  for (auto &row : v) {
    if (!row.norm)
      continue;
    if (row.single)
      pairs.add(row);
    else {
      total.add(dot(row.x, doubles) / row.norm);
      ++nDouble;
    }
    auto &sum = row.single ? singles : doubles;
    double scale = 1. / row.norm;
    for (size_t k = 0; k < 300; k++)
      sum[k] += row.x[k] * scale;
  }
  total.add(dot(doubles, singles));
  auto single = pairs.sum(device);
  total.add(single.all);
  double result = (total.sum + total.err) / count;
  double squared =
      single.squared + MixedSquares::sum(v, nDouble, pairs.rows.size());
  // Unit-norm rows bound the absolute dot error. Account for the 300
  // products and the longest prefix of additions. Keep a generous margin
  // at every decimal rounding boundary and replay those documents.
  double scaled = result * 1e5;
  double margin =
      32 * numeric_limits<double>::epsilon() * (300 + double(v.size())) * 1e5;
  if (!(abs(scaled - (floor(scaled) + .5)) > margin))
    result = referenceMean(v);
  return {result, pairDeviation(v, result, squared / count)};
}
