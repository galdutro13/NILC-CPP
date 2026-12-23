#pragma once
// The input to the first layer is a concatenation of seven embedding
// lookups at five positions. The contribution of an embedding at each
// position is independent of its context before the hard-tanh.
struct Fold {
  static constexpr int width[7] = {50, 10, 2, 2, 2, 2, 2};
  struct alignas(64) Column {
    double h[100]{};
  };
  vector<Column> data;
  int start[7]{};
  vector<Keys> canonical;
  vector<Column> combined;
  int unknown = 0;
  int hint(const Keys &k) const {
    if (k[0] == unknown)
      for (int t = 6; t >= 2; t--)
        if (k[t])
          return start[t] + k[t];
    return k[0];
  }
  void prepare(int rare) {
    unknown = rare;
    canonical.resize(data.size() / 5);
    for (auto &v : canonical)
      v[0] = -1;
    combined.resize(data.size());
  }
  void add(const Keys &k) {
    int row = hint(k);
    canonical[row] = k;
    for (int i = 0; i < 5; i++) {
      auto &sum = combined[row * 5 + i].h;
      auto &word = data[k[0] * 5 + i].h;
      copy_n(word, 100, sum);
      for (int t = 2; t < 7; t++) {
        auto &suffix = data[(start[t] + k[t]) * 5 + i].h;
        for (int j = 0; j < 100; j++)
          sum[j] += suffix[j];
      }
    }
  }
  void resolve(Keys &k) const {
    if (canonical.empty())
      return;
    int row = hint(k);
    const auto &match = canonical[row];
    if (k[0] == match[0] && equal(k.begin() + 2, k.end(), match.begin() + 2))
      k.row = row;
  }
  double error = 0, amplitude = 0, emissionError = 0;
  void build(const vector<double> (&tables)[7], const array<double, 35000> &w,
             const vector<double> &offset, const vector<double> &out,
             const vector<double> &bias, const vector<double> &trans) {
    size_t length = 0;
    for (int t = 0; t < 7; t++) {
      start[t] = length;
      length += tables[t].size() / width[t];
    }
    data.resize(length * 5);
    double maxFeature[70]{};
    for (int t = 0, a = 0; t < 7; a += width[t], t++) {
      const auto &table = tables[t];
      for (size_t r = 0; r < table.size() / width[t]; r++) {
        for (int k = 0; k < width[t]; k++) {
          auto value = table[r * width[t] + k];
          maxFeature[a + k] = max(maxFeature[a + k], abs(value));
          for (int i = 0; i < 5; i++) {
            auto &h = data[(start[t] + r) * 5 + i].h;
            auto *row = &w[(i * 70 + a + k) * 100];
#pragma omp simd
            for (int j = 0; j < 100; j++)
              h[j] += value * row[j];
          }
        }
      }
    }
    // Uniform absolute bounds on both affine layers. In binary64, each
    // hidden sum has <= 352 rounded operations per term along any path.
    // The clamp is 1-Lipschitz. Include the two evaluation orders, bias
    // and final 100-term reduction with headroom for computing the bound.
    double inner = 1, outer = 1, edge = 1;
    for (int j = 0; j < 100; j++) {
      double z = abs(offset[j]);
      for (int k = 0; k < 350; k++)
        z += abs(w[k * 100 + j]) * maxFeature[k % 70];
      inner = max(inner, z);
    }
    for (int j = 0; j < 26; j++) {
      double z = abs(bias[j]);
      for (int k = 0; k < 100; k++)
        z += abs(out[j * 100 + k]);
      outer = max(outer, z);
    }
    for (auto x : trans)
      edge = max(edge, abs(x));
    error = 2048 * numeric_limits<double>::epsilon() * inner * outer;
    // Optional CUDA mixed output. The hidden units have already
    // been clamped in double to [-1,1]. Each contribution crosses
    // two float casts, <=25 rounded FMAs and two tree levels.
    // Retain the bias, path scores and margin comparison in double.
    constexpr double u = 0x1p-24;
    emissionError = (32 * u / (1 - 32 * u)) * outer;
    amplitude = outer + edge;
  }
  // Twice the worst score discrepancy for any length-n path including
  // two extra rounded DP additions per token. If the winner and runner-up
  // overlap anywhere on the decoded path, repeat the original evaluation.
  double margin(size_t n) const {
    return 2. * n *
           (error + 32. * numeric_limits<double>::epsilon() * n * amplitude);
  }
  void apply(const Keys *keys, const double *offset, double *h) const {
    for (int i = 0; i < 5; i++) {
      if (keys[i].row >= 0) {
        const auto &word = combined[keys[i].row * 5 + i].h;
        const auto &caps = data[(start[1] + keys[i][1]) * 5 + i].h;
#pragma omp simd
        for (int j = 0; j < 100; j++)
          h[j] += word[j] + caps[j];
        continue;
      }
      for (int t = 0; t < 7; t++) {
        auto &column = data[(start[t] + keys[i][t]) * 5 + i];
#pragma omp simd
        for (int j = 0; j < 100; j++)
          h[j] += column.h[j];
      }
    }
    for (int j = 0; j < 100; j++)
      h[j] = clamp(h[j] + offset[j], -1., 1.);
  }
};
