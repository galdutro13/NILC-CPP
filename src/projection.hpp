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
