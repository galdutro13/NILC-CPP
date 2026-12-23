#pragma once
struct Basis {
  vector<Vec> q;
  bool uncertain = false;
  double remainder = 0;
  double residual(Vec &x) const {
    for (int pass = 0; pass < 2; pass++)
      for (auto &v : q) {
        double a = dot(x, v);
        for (int j = 0; j < 300; j++)
          x[j] -= a * v[j];
      }
    return sqrt(dot(x, x));
  }
  double project(const Vec &x, bool insert, bool single = false,
                 double cutoff = 1e-12) {
    uncertain = false;
    remainder = 0.;
    double n = sqrt(dot(x, x));
    if (!n)
      return 0;
    // With a mixed matrix the projection is double but the norm of a
    // single-precision target was rounded to float32. Even a complete
    // projection can be a few float32 ULPs away from one.
    if (q.size() == 300)
      return single ? n / sqrt(sdot(x, x)) : 1.;
    Vec y = x;
    double rem = residual(y);
    remainder = rem;
    uncertain = insert && rem >= n * 2e-13 && rem <= n * 5e-12;
    if (insert && rem > n * cutoff) {
      Vec unit = y;
      for (auto &a : unit)
        a /= rem;
      q.push_back(unit);
    }
    for (int j = 0; j < 300; j++)
      y[j] = x[j] - y[j];
    double den = sqrt(dot(y, y)) * (single ? sqrt(sdot(x, x)) : n);
    return den ? dot(x, y) / den : 0;
  }
};
