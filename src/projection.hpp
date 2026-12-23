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
struct NonConvergence {
  int n;
  int info;
};
// NumPy promotes the least squares system to double and uses the
// original column order, even for dropped, duplicate and zero vectors.
// The coefficient type depends on both the matrix and the target.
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
    bool single = v.single;
    for (size_t j = 0; j < cols.size(); j++)
      single &= (first && j == 0 ? *first : cols[j]).single;
    if (single) {
      if (!first)
        return multiplyProjection(cols, v, b.data());
      vector<Embedding> replaced(cols.begin(), cols.end());
      replaced[0] = *first;
      return multiplyProjection(replaced, v, b.data());
    }
    Embedding p;
    for (size_t i = 0; i < cols.size(); i++) {
      auto &x = first && i == 0 ? first->x : cols[i].x;
      for (int j = 0; j < 300; j++)
        p.x[j] += b[i] * x[j];
    }
    double cross = 0, length = 0;
    for (int j = 0; j < 300; j++) {
      cross += v.x[j] * p.x[j];
      length += p.x[j] * p.x[j];
    }
    return v.norm && length ? cross / (sqrt(length) * v.norm) : 0.;
  }
};
double singleProjection(std::span<const Embedding> cols,
                        const Embedding &current) {
  return LeastSquares{}.project(cols, current);
}

// For the initial all-float prefix, the basis is already computed in
// double. Keep the triangular factor R until the first promotion. A full
// rank problem can reuse it; cast the solved coefficients back to float
// before reconstructing, as in the reference.
struct SingleSolver {
  vector<vector<double>> columns;
  bool report = getenv("NILC_SOLVER_REPORT");
  int size = 0, rank = 0, dups = 0, solves = 0, unstable = 0, small = 0;
  ~SingleSolver() {
    if (report && size >= 24)
      osyncstream(cerr) << "solver " << size << " " << rank << " " << dups
                        << " " << solves << " " << unstable << " " << small
                        << "\n";
  }
  // Columns equal in all 300 coordinates have interchangeable coefficients.
  // Store only the distinct independent columns of the QR factorization;
  // the least-norm solution assigns an equal share to each copy.
  vector<uint16_t> assignment, copies;
  bool verify = getenv("NILC_VERIFY_SPAN"), legacy = getenv("NILC_LEGACY_SPAN");
  double score(std::span<const Embedding> cols, const Embedding &v,
               const vector<Vec> &q) {
    size_t n = cols.size();
    if (report) {
      size = n + 1;
      rank = q.size();
      for (auto &prev : cols)
        if (v.x == prev.x) {
          dups++;
          break;
        }
    }
    auto attempt = [&]() -> optional<double> {
      if (legacy || !v.norm || assignment.size() != n)
        return nullopt;
      size_t r = columns.size();
      Vec b{};
      if (q.size() == r) {
        size_t earlier = 0;
        while (earlier < n && cols[earlier].x != v.x)
          ++earlier;
        if (earlier == n)
          return nullopt;
        auto id = assignment[earlier];
        double fraction = 1. / copies[id];
        for (size_t i = 0; i < n; i++)
          if (assignment[i] == id)
            b[i] = fraction;
        copies[id]++;
        assignment.push_back(id);
        return multiplyProjection(cols, v, b.data());
      }
      if (q.size() != r + 1)
        return nullopt;
      Vec rhs{};
      for (size_t i = 0; i <= r; i++)
        rhs[i] = dot(q[i], v.x);
      if (abs(rhs[r]) > 1e-4 * v.norm) {
        columns.emplace_back(rhs.begin(), rhs.begin() + r + 1);
        assignment.push_back(r);
        copies.push_back(1);
      } else
        small++;
      if (!n)
        return 0.;
      for (size_t k = r; k--;) {
        double x = rhs[k] / columns[k][k];
        // Guard the actual per-copy coefficient before the float32 cast.
        double per = x / copies[k];
        float f = float(per);
        double nearest =
            nextafter(f, per > f ? float(INFINITY) : float(-INFINITY));
        if (!isfinite(f) || abs(x) > 100 ||
            abs(per - .5 * (f + nearest)) < 2e-13) {
          unstable++;
          return nullopt;
        }
        rhs[k] = per;
        for (size_t i = 0; i < k; i++)
          rhs[i] -= columns[k][i] * x;
      }
      for (size_t i = 0; i < n; i++)
        b[i] = rhs[assignment[i]];
      return multiplyProjection(cols, v, b.data());
    };
    auto candidate = attempt();
    if (!n)
      return 0.;
    if (!candidate || verify) {
      solves += !candidate;
      auto original = singleProjection(cols, v);
      if (verify && candidate && original != *candidate) {
        osyncstream(cerr) << "projection mismatch " << n << " " << q.size()
                          << " " << setprecision(17) << original << " "
                          << *candidate << "\n";
        throw runtime_error("single projection mismatch");
      }
      return original;
    }
    return *candidate;
  }
};
