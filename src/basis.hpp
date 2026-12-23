#pragma once
struct Basis {
  vector<Vec> q;
  double residual(Vec &x) const {
    for (int pass = 0; pass < 2; pass++)
      for (auto &v : q) {
        double a = dot(x, v);
        for (int j = 0; j < 300; j++)
          x[j] -= a * v[j];
      }
    return sqrt(dot(x, x));
  }
  double project(const Vec &x, bool insert, bool single = false) {
    double n = sqrt(dot(x, x));
    if (!n)
      return 0;
    if (q.size() == 300)
      return 1;
    Vec y = x;
    double rem = residual(y);
    if (insert && rem > n * 1e-12) {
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
