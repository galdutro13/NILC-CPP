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
  vector<double> copies;
  bool weighted = false;
  void add(const Embedding &v, double count = 1.) {
    if (!v.norm)
      return;
    auto &row = rows.emplace_back();
    ranges::copy(v.x, row.begin());
    norms.push_back(float(v.norm));
    copies.push_back(count);
    weighted |= count != 1.;
  }
  static bool eligible(const nilc::PairDevice *device, size_t n) {
    return device && n >= device->minimum && n <= nilc::PairDevice::capacity;
  }
  nilc::PairTotals sum(const nilc::PairDevice *device) const {
    static_assert(sizeof(Row) == 300 * sizeof(float));
    if (weighted || !eligible(device, rows.size()))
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
          double sum = 0, sumSq = 0;
          float z = norms[i + r];
          // Reduce a short panel, then compensate across panels.
#pragma omp simd reduction(+ : sum, sumSq)
          for (size_t j = 0; j < limit; j++) {
            double c = p[r][j] / (norms[base + j] * z);
            double weight = copies[base + j];
            sum += weight * c;
            sumSq += weight * (c * c);
          }
          double mult = copies[i + r];
          total.add(mult * sum);
          squares.add(mult * sumSq);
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
  vector<PairRow> s, d;
  Mean total;
  for (auto &row : v) {
    if (!row.norm)
      continue;
    (row.single ? s : d).push_back({&row});
    if (!row.single)
      total.add(dot(row.x, doubles) / row.norm);
    auto &sum = row.single ? singles : doubles;
    double scale = 1. / row.norm;
    for (size_t k = 0; k < 300; k++)
      sum[k] += row.x[k] * scale;
  }
  total.add(dot(doubles, singles));
  // The mean already includes all mixed and double pairs. Only the
  // second moment needs the within-group contribution from d.
  auto dd = PairRow::compact(d);
  // Preserve the original GPU workload, dispatch thresholds and input order.
  const bool offload = FloatPairs::eligible(device, s.size());
  auto ss = offload ? nilc::PairTotals{} : PairRow::compact(s);
  FloatPairs pairs;
  pairs.rows.reserve(s.size());
  pairs.copies.reserve(s.size());
  pairs.norms.reserve(s.size());
  for (const auto &r : s)
    pairs.add(*r.v, r.copies);
  auto single = pairs.sum(offload ? device : nullptr);
  total.add(ss.all);
  total.add(single.all);
  double result = (total.sum + total.err) / count;
  double squared =
      ss.squared + dd.squared + single.squared + MixedSquares::sum(d, s);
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
