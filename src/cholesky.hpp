#pragma once
// A positive definite prefix admits a cheaper factorization of A^T A.
// Keep eight independent target vectors in each SIMD register. Rows of
// the lower factor are the projection coordinates in an orthonormal basis.
// Singular or ill-conditioned prefixes are left to the existing QR path.
struct Cholesky {
  double smallest = 1.;
#if defined(__AVX512F__)
  static constexpr int lanes = 8, dim = 300, blocks = (dim + lanes - 1) / lanes;
  struct Tile {
    __m512d row[dim];
  };
  struct Context {
    Tile l[blocks], x;
    double inv[dim];
    int which[dim];
  };
  static Context &memory() {
    thread_local auto p = make_unique_for_overwrite<Context>();
    return *p;
  }

  static void cross(const __m512d *packed, const vector<Embedding> &v,
                    const int *which, int base, int columns, __m512d *result) {
    // 8x8 outer products.
    __m512d a[8]{};
    const Vec *p[8];
    for (int j = 0; j < 8; j++)
      p[j] = &v[which[base + (j < columns ? j : 0)]].x;
    for (int k = 0; k < dim; ++k) {
      auto u = packed[k];
#pragma GCC unroll 8
      for (int j = 0; j < 8; j++)
        a[j] = _mm512_fmadd_pd(u, _mm512_set1_pd((*p[j])[k]), a[j]);
    }
#pragma GCC unroll 8
    for (int j = 0; j < 8; j++)
      result[j] = a[j];
  }
  static double lane(__m512d v, int j) { return v[j]; }
  static void remove(__m512d *a, const __m512d *u, const __m512d *v, int n) {
    __m512d p[8];
#pragma GCC unroll 8
    for (int j = 0; j < 8; j++)
      p[j] = a[j];
    for (int k = 0; k < n; k++) {
      auto x = u[k];
#pragma GCC unroll 8
      for (int j = 0; j < 8; j++)
        p[j] = _mm512_fnmadd_pd(x, _mm512_set1_pd(lane(v[k], j)), p[j]);
    }
#pragma GCC unroll 8
    for (int j = 0; j < 8; j++)
      a[j] = p[j];
  }
  bool run(const vector<Embedding> &v, vector<double> &scores) {
    if (v.size() > dim || scores.size() + 1 != v.size())
      return false;
    auto &c = memory();
    // Removing exact duplicates cannot change a span. Verify all
    // coordinates and preserve the original precision of each norm.
    const Vec *seen[1024]{};
    int n = 0;
    for (int j = 0; j < (int)v.size(); ++j) {
      auto &item = v[j];
      if (!item.norm)
        continue;
      if (!(item.norm > 1.e-12 && item.norm < 1.e12))
        return false;
      auto &x = item.x;
      auto slot = (bit_cast<uint64_t>(x[0]) * 11400714819323198485ull) >> 54;
      while (seen[slot] && *seen[slot] != x)
        slot = (slot + 1) % 1024;
      if (seen[slot]) {
        scores[j - 1] = item.single ? sqrt(dot(x, x)) / item.norm : 1.;
        continue;
      }
      seen[slot] = &x;
      c.which[n++] = j;
    }
    for (int i = 0; i < n; i += lanes) {
      int count = min(n - i, lanes);
      auto *u = c.l[i / lanes].row;
      for (int j = 0; j < lanes; j++) {
        auto &x = v[c.which[i + (j < count ? j : 0)]].x;
        for (int k = 0; k < dim; k++)
          c.x.row[k][j] = x[k];
      }
      // Coordinates of the projection on columns before this tile.
      // Sum their squares directly to avoid cancellation in the score.
      __m512d accumulated{};
      for (int k = 0; k <= i; k += lanes) {
        bool last = k == i;
        auto *w = c.l[k / lanes].row;
        __m512d a[8];
        cross(c.x.row, v, c.which, k, last ? count : lanes, a);
        remove(a, u, w, k);
        for (int j = 0; j < (last ? count : lanes); j++) {
          if (last) {
            auto &e = v[c.which[i + j]];
            double diag = lane(a[j], j);
            double scale = lane(accumulated, j) + diag;
            // Pivots below 1% of the column norm are intentionally
            // rejected, even if the system has full numerical rank.
            if (!(diag > scale * 1e-4))
              return false;
            smallest = min(smallest, diag / scale);
            c.inv[i + j] = 1. / sqrt(diag);
            if (c.which[i + j])
              scores[c.which[i + j] - 1] = sqrt(lane(accumulated, j)) / e.norm;
          }
          auto f = _mm512_mul_pd(a[j], _mm512_set1_pd(c.inv[k + j]));
          u[k + j] = f;
          accumulated = _mm512_fmadd_pd(f, f, accumulated);
          for (int q = j + 1; q < 8; q++) {
            double x = lane(w[k + j], q);
            a[q] = _mm512_fnmadd_pd(f, _mm512_set1_pd(x), a[q]);
          }
        }
      }
    }
    return true;
  }
#else
  bool run(const vector<Embedding> &, vector<double> &) { return false; }
#endif
};
