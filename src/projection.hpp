#pragma once
extern "C" void dgelsd_(int *, int *, int *, double *, int *, double *, int *,
                        double *, double *, int *, double *, int *, int *,
                        int *);
struct NonConvergence {
  int n;
  int info;
};
// NumPy promotes the least squares system to double and uses the
// original column order, even for dropped, duplicate and zero vectors.
// Reconstruct in double even when every source vector came from a
// float32 pool. Rounding each coefficient independently loses directions
// when large terms of opposite sign nearly cancel.
struct LeastSquares {
  vector<double> a, b, singular, work;
  vector<int> iwork;
  int rank = 0;
  void solve(std::span<const Embedding> cols, const Embedding &current,
             const Embedding *first = nullptr) {
    int m = 300, n = cols.size(), rhs = 1, info = 0, lwork = -1,
        ldb = max(m, n);
    if (!n)
      throw invalid_argument("empty least-squares system");
    a.resize(size_t(m) * n);
    b.resize(ldb);
    singular.resize(min(m, n));
    iwork.resize(64 * min(m, n) + 512);
    double rcond = numeric_limits<double>::epsilon() * max(m, n), query;
    auto run = [&](double *w) {
      dgelsd_(&m, &n, &rhs, a.data(), &m, b.data(), &ldb, singular.data(),
              &rcond, &rank, w, &lwork, iwork.data(), &info);
      if (info > 0)
        throw NonConvergence{n, info};
      if (info < 0)
        throw runtime_error("invalid DGELSD argument");
    };
    run(&query);
    lwork = int(query);
    work.resize(lwork);
    for (int i = 0; i < n; i++) {
      const auto &x = first && i == 0 ? first->x : cols[i].x;
      ranges::copy(x, a.data() + size_t(i) * m);
    }
    ranges::copy(current.x, b.begin());
    run(work.data());
  }
  double project(std::span<const Embedding> cols, const Embedding &v,
                 const Embedding *first = nullptr) {
    solve(cols, v, first);
    Vec p{};
    for (size_t i = 0; i < cols.size(); i++) {
      const auto &x = first && i == 0 ? first->x : cols[i].x;
      for (int j = 0; j < 300; j++)
        p[j] += b[i] * x[j];
    }
    double norm = sqrt(dot(v.x, v.x)) * sqrt(dot(p, p));
    return norm ? dot(v.x, p) / norm : 0.;
  }
};
