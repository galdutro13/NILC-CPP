#pragma once
extern "C" void dgelsd_(int *, int *, int *, double *, int *, double *, int *,
                        double *, double *, int *, double *, int *, int *,
                        int *);
static double multiplyProjection(std::span<const Embedding> cols,
                                 const Embedding &current, const double *b) {
  array<float, 300> y{};
  for (int i = 0; i < int(cols.size()); i++)
    for (int j = 0; j < 300; j++)
      y[j] += float(cols[i].x[j]) * float(b[i]);
  Embedding projected;
  projected.single = true;
  ranges::copy(y, projected.x.begin());
  projected.measure();
  return cosine(current, projected);
}
// NumPy promotes single precision least squares to double, then casts the
// coefficients back before multiplying the column-major float32 matrix.
double singleProjection(std::span<const Embedding> cols,
                        const Embedding &current) {
  int m = 300, n = cols.size(), rhs = 1, rank, info, lwork = -1,
      ldb = max(m, n);
  vector<double> a(m * n), b(ldb), singular(min(m, n));
  vector<int> iwork(64 * min(m, n) + 512);
  double rcond = std::numeric_limits<double>::epsilon() * max(m, n), query;
  auto run = [&](double *work) {
    dgelsd_(&m, &n, &rhs, a.data(), &m, b.data(), &ldb, singular.data(), &rcond,
            &rank, work, &lwork, iwork.data(), &info);
    if (info)
      throw runtime_error("DGELSD failed");
  };
  run(&query);
  lwork = int(query);
  vector<double> work(lwork);
  for (int i = 0; i < n; i++)
    ranges::copy(cols[i].x, a.begin() + i * m);
  ranges::copy(current.x, b.begin());
  run(work.data());
  return multiplyProjection(cols, current, b.data());
}

// For the initial all-float prefix, the basis is already computed in
// double. Keep the triangular factor R until the first promotion. A full
// rank problem can reuse it; cast the solved coefficients back to float
// before reconstructing, as in the reference.
struct SingleSolver {
  vector<vector<double>> columns;
  bool identical = true;
  bool verify = getenv("NILC_VERIFY_SPAN"), legacy = getenv("NILC_LEGACY_SPAN");
  double score(std::span<const Embedding> cols, const Embedding &v,
               const vector<Vec> &q) {
    size_t n = cols.size();
    if (n && identical)
      identical = cols.front().x == v.x;
    auto attempt = [&]() -> optional<double> {
      if (legacy || !v.norm)
        return nullopt;
      if (n && identical) {
        // For equal nonzero columns the minimum-norm solution is 1/n
        // in every coordinate. Do not replace the final cosine by 1.
        Vec b;
        fill_n(b.data(), n, 1. / n);
        return multiplyProjection(cols, v, b.data());
      }
      if (columns.size() != n || q.size() < n)
        return nullopt;
      Vec rhs{};
      for (size_t i = 0; i < n; i++)
        rhs[i] = dot(q[i], v.x);
      if (q.size() > n) {
        double diagonal = dot(q[n], v.x);
        if (abs(diagonal) > 1e-4 * v.norm) {
          rhs[n] = diagonal;
          columns.emplace_back(rhs.begin(), rhs.begin() + n + 1);
        }
      }
      if (!n)
        return 0.;
      for (size_t k = n; k--;) {
        double x = rhs[k] / columns[k][k];
        // Preserve the SVD path for numerically sensitive solutions
        // and coefficients near a float rounding midpoint.
        float f = float(x);
        double nearest =
            nextafter(f, x > f ? float(INFINITY) : float(-INFINITY));
        if (!isfinite(f) || abs(x) > 100 || abs(x - .5 * (f + nearest)) < 2e-13)
          return nullopt;
        rhs[k] = x;
        for (size_t i = 0; i < k; i++)
          rhs[i] -= columns[k][i] * x;
      }
      return multiplyProjection(cols, v, rhs.data());
    };
    auto candidate = attempt();
    if (!n)
      return 0.;
    if (!candidate || verify) {
      auto original = singleProjection(cols, v);
      if (verify && candidate && original != *candidate)
        throw runtime_error("single projection mismatch");
      return original;
    }
    return *candidate;
  }
};
