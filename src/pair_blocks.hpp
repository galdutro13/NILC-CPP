#pragma once
// A row represents 'copies' equal occurrences of one precision. The
// original vectors are never reordered, including for reference replays.
struct PairRow {
  const Embedding *v = nullptr;
  double copies = 1.;
  // Its outer product contributes copies times the original outer product.
  double scale() const { return sqrt(copies) / v->norm; }
  static nilc::PairTotals compact(vector<PairRow> &rows) {
    if (rows.size() < 64)
      return {};
    auto compare = [](PairRow a, PairRow b) {
      auto x = bit_cast<uint64_t>(a.v->norm), y = bit_cast<uint64_t>(b.v->norm);
      if (x != y)
        return x < y ? -1 : 1;
      return memcmp(a.v->x.data(), b.v->x.data(), 300 * sizeof(double));
    };
    sort(rows.begin(), rows.end(),
         [&](PairRow a, PairRow b) { return compare(a, b) < 0; });
    size_t n = 0;
    Mean within, squared;
    for (size_t i = 0; i < rows.size();) {
      size_t j = i + 1;
      while (j < rows.size() && !compare(rows[i], rows[j]))
        ++j;
      auto *v = rows[i].v;
      double copies = double(j - i);
      rows[n++] = {v, copies};
      if (copies > 1) {
        // cos(x,x) need not equal 1 after float32 rounding.
        double c = cosine(*v, *v);
        double count = .5 * copies * (copies - 1);
        within.add(count * c);
        squared.add(count * (c * c));
      }
      i = j;
    }
    rows.resize(n);
    return {within.sum + within.err, squared.sum + squared.err};
  }
};

// Small dense panels for E[cos²]. The float32 dot products, first moments
// and span solver never use this kernel. All dimensions are bounded by 320.
struct PairBlocks {
  using Rows = span<const PairRow>;
  static constexpr size_t dim = 300;
  // A and B have k rows. Only the lower triangle of A' A is needed.
  static constexpr size_t width = 8;
  static size_t stride(size_t n) { return (n + width - 1) / width * width; }
  static double addProduct(double x, double y, double z) {
#if defined(__FMA__) || defined(__aarch64__)
    return fma(x, y, z);
#else
    return x * y + z;
#endif
  }
  static void cross(size_t k, size_t m, size_t n, const double *a, size_t lda,
                    const double *b, size_t ldb, double *out) {
    const bool triangle = a == b;
#ifdef NILC_APPLE_MOMENTS
    if (nilc::momentProduct(k, m, n, a, lda, b, ldb, out))
      return;
#endif
    // Padded columns keep the inner tile rectangular. Each output belongs
    // to a distinct cosine or coordinate. No contraction in float32 dots.
    for (size_t j = 0; j < n; j += width) {
      for (size_t i = triangle ? j : 0; i < m; i += 4) {
        alignas(64) double p[4][width]{};
        for (size_t h = 0; h < k; ++h) {
          const auto *x = a + h * lda + i;
          const auto *y = b + h * ldb + j;
#pragma omp simd
          for (size_t l = 0; l < width; ++l) {
            p[0][l] = addProduct(x[0], y[l], p[0][l]);
            p[1][l] = addProduct(x[1], y[l], p[1][l]);
            p[2][l] = addProduct(x[2], y[l], p[2][l]);
            p[3][l] = addProduct(x[3], y[l], p[3][l]);
          }
        }
        for (size_t r = 0; r < min(size_t(4), m - i); ++r)
          copy_n(p[r], min(width, n - j), out + (i + r) * n + j);
      }
    }
  }

  static void pack(Rows rows, double *p, size_t pitch) {
    for (size_t i = 0; i < rows.size(); i += width) {
      const size_t n = min(width, rows.size() - i);
      double scale[width];
      for (size_t j = 0; j < n; ++j)
        scale[j] = rows[i + j].scale();
      for (size_t k = 0; k < dim; ++k)
        for (size_t j = 0; j < n; ++j)
          p[k * pitch + i + j] = rows[i + j].v->x[k] * scale[j];
    }
  }
};
