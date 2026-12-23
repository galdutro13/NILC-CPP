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
    const Vec *source[dim];
    Vec replacement[dim];
  };
  static Context &memory() {
    thread_local auto p = make_unique_for_overwrite<Context>();
    return *p;
  }

  static void cross(const __m512d *packed, const Vec *const *source, int base,
                    int columns, __m512d *result) {
    // 8x8 outer products.
    __m512d a[8]{};
    const Vec *p[8];
    for (int j = 0; j < 8; j++)
      p[j] = source[base + (j < columns ? j : 0)];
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
  // The sign or magnitude of a nearly cancelled Cholesky pivot does
  // not diagnose rank. Reconstruct the candidate residual from source
  // columns in double. Unresolved cases go back to QR with all columns.
  static double residual(Context &c, const vector<Embedding> &v, int n) {
    const auto &target = v[c.which[n]];
    auto &x = c.replacement[n];
    x = target.x;
    Vec low{};
    const auto *row = c.l[n / lanes].row;
    double y[dim];
    for (int k = 0; k < n; k++)
      y[k] = lane(row[k], n % lanes);
    for (int j = n - 1; j >= 0; j--) {
      auto coeff = y[j] * c.inv[j];
      if (!coeff)
        continue;
      const auto &d = *c.source[j];
      // Track product and subtraction errors separately. This is
      // important when the new direction has a tiny norm.
#pragma omp simd
      for (int k = 0; k < dim; k++) {
        double p = -coeff * d[k];
        double productError = fma(-coeff, d[k], -p);
        double sum = x[k] + p, delta = sum - x[k];
        low[k] += (x[k] - (sum - delta)) + (p - delta) + productError;
        x[k] = sum;
      }
      auto *prior = c.l[j / lanes].row;
      for (int k = 0; k < j; k++)
        y[k] -= coeff * lane(prior[k], j % lanes);
    }
    for (int k = 0; k < dim; k++)
      x[k] += low[k];
    double norm = sqrt(dot(x, x));
    if (norm)
      for (auto &q : x)
        q /= norm;
    return norm / target.norm;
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
      c.source[n] = &x;
      c.which[n++] = j;
    }
    bool repair = getenv("NILC_CHOLESKY_REPAIR");
    for (int i = 0; i < n; i += lanes) {
    restart:
      int count = min(n - i, lanes);
      auto *u = c.l[i / lanes].row;
      for (int j = 0; j < lanes; j++) {
        auto &x = *c.source[i + (j < count ? j : 0)];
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
        cross(c.x.row, c.source, k, last ? count : lanes, a);
        remove(a, u, w, k);
        for (int j = 0; j < (last ? count : lanes); j++) {
          if (last) {
            auto &e = v[c.which[i + j]];
            double diag = lane(a[j], j);
            double scale = lane(accumulated, j) + diag;
            if (!(diag > scale * 1e-4)) {
              if (c.source[i + j] != &e.x)
                return false;
              double rel = residual(c, v, i + j);
              if (getenv("NILC_CHOLESKY_DIAG"))
                osyncstream(cerr)
                    << "pivot " << v.size() << " " << i + j << " "
                    << diag / scale << " " << rel << " " << e.single << " "
                    << (e.x.front() == e.x.back()) << "\n";
              if (repair && rel > 5.e-10 && rel < .02 && (i + j)) {
                // Subtracting a linear combination of older columns
                // preserves every later span. Retain the original target
                // score and rebuild this tile with a normalized direction.
                scores[c.which[i + j] - 1] =
                    sqrt(lane(accumulated, j)) / e.norm;
                c.source[i + j] = &c.replacement[i + j];
                goto restart;
              }
              if (!(rel < 1.e-14) || !(i + j))
                return false;
              // This column is contained in the preceding span. A
              // zero inverse masks it in every subsequent update.
              c.inv[i + j] = 0;
              scores[c.which[i + j] - 1] =
                  e.single ? sqrt(dot(e.x, e.x)) / e.norm : 1.;
            } else {
              smallest = min(smallest, diag / scale);
              c.inv[i + j] = 1. / sqrt(diag);
              if (c.which[i + j] && c.source[i + j] == &e.x)
                scores[c.which[i + j] - 1] =
                    sqrt(lane(accumulated, j)) / e.norm;
            }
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
