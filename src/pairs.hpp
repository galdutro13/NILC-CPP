#pragma once
#include "within.hpp"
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
  double sum(Within *within) const {
    static_assert(sizeof(Row) == 300 * sizeof(float));
    if (!within || !within->device || rows.size() < within->device->minimum ||
        rows.size() > nilc::PairDevice::capacity)
      return direct(within);
    const auto &first = within->first;
    auto got = within->device->run(rows.data(), norms.data(), first.data(),
                                   rows.size());
    size_t count = 0;
    for (size_t i = 0; i < first.size(); i++)
      count += i - first[i];
    if (getenv("NILC_VERIFY_PAIRS")) {
      Within check;
      check.first = first;
      auto ref = direct(&check);
      double total = .5 * rows.size() * (rows.size() - 1);
      if (!(abs(got.all - ref) <= 1e-13 * total &&
            abs(got.within - (check.sum.sum + check.sum.err)) <=
                1e-13 * count &&
            abs(got.squared - (check.squares.sum + check.squares.err)) <=
                1e-13 * count))
        throw logic_error("CUDA cosine sums mismatch");
    }
    if (count) {
      within->sum.add(got.within);
      within->sum.n += count - 1;
      within->squares.add(got.squared);
      within->squares.n += count - 1;
    }
    return got.all;
  }
  double direct(Within *within) const {
    constexpr size_t width = 16, block = 4;
    alignas(64) float panel[300][width];
    size_t n = rows.size();
    Mean total;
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
          auto first = within ? within->first[i + r] : n;
          for (size_t j = 0; j < limit; j++) {
            double c = p[r][j] / (norms[base + j] * norms[i + r]);
            total.add(c);
            if (base + j >= first)
              within->add(c);
          }
        }
      }
    }
    return total.sum + total.err;
  }
};
inline double referenceMean(const vector<Embedding> &v) {
  Mean all;
  for (size_t i = 1; i < v.size(); i++)
    for (size_t j = 0; j < i; j++)
      all.add(cosine(v[j], v[i]));
  return all.value();
}
double meanCosine(const vector<Embedding> &v, Within *within = nullptr) {
  if (v.size() < 14) {
    if (within) {
      size_t start = 0;
      for (auto end : within->ends) {
        for (size_t i = start; i < end; ++i)
          for (size_t j = start; j < i; ++j)
            within->add(cosine(v[j], v[i]));
        start = end;
      }
    }
    return referenceMean(v);
  }
  if (within)
    within->mixed(v);
  // Mixed and double pairs have a double dot. Factor their sum as
  // sum_i d_i . D_<i + D . S for the sums of normalized rows D and S.
  Vec doubles{}, singles{};
  FloatPairs pairs;
  Mean total;
  pairs.rows.reserve(v.size());
  for (auto &row : v) {
    if (!row.norm)
      continue;
    if (row.single)
      pairs.add(row);
    else
      total.add(dot(row.x, doubles) / row.norm);
    auto &sum = row.single ? singles : doubles;
    double scale = 1. / row.norm;
    for (size_t k = 0; k < 300; k++)
      sum[k] += row.x[k] * scale;
  }
  total.add(dot(doubles, singles));
  total.add(pairs.sum(within));
  double result = (total.sum + total.err) / (.5 * v.size() * (v.size() - 1));
  // Unit-norm rows bound the absolute dot error. Account for the 300
  // products and the longest prefix of additions. Keep a generous margin
  // at every decimal rounding boundary and replay those documents.
  double scaled = result * 1e5;
  double margin =
      32 * numeric_limits<double>::epsilon() * (300 + double(v.size())) * 1e5;
  if (!(abs(scaled - (floor(scaled) + .5)) > margin))
    return referenceMean(v);
  return result;
}
