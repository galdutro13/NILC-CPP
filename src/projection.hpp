#pragma once
extern "C" void dgelsd_(int *, int *, int *, double *, int *, double *, int *,
                        double *, double *, int *, double *, int *, int *,
                        int *);
// NumPy promotes single precision least squares to double, then casts the
// coefficients back before multiplying the column-major float32 matrix.
double singleProjection(const vector<Embedding> &cols,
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
  array<float, 300> y{};
  for (int i = 0; i < n; i++)
    for (int j = 0; j < m; j++)
      y[j] += float(cols[i].x[j]) * float(b[i]);
  Embedding projected;
  projected.single = true;
  ranges::copy(y, projected.x.begin());
  projected.measure();
  return cosine(current, projected);
}
