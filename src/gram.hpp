#pragma once
// Normalized Gram/Cholesky fast path. The first vector is separate:
// at sentence 300 the original replaces *only* that column by a growing
// prefix. The basis of columns 1..i-1 therefore needs no rebuild.
struct Gram {
  struct alignas(64) Factor {
    const Vec *accepted[300];
    double inverse[300];
    double upper[300][304];
  };
  struct Point {
    alignas(64) double coords[304];
    double residual = 1;
  };
  Factor &f;
  int rank = 0;
  static Factor &storage() {
    thread_local auto p = make_unique_for_overwrite<Factor>();
    return *p;
  }
  Gram() : f(storage()) {}
  static double product(const double *a, const double *b, int n) {
    double s = 0;
#pragma omp simd reduction(+ : s)
    for (int i = 0; i < n; i++)
      s += a[i] * b[i];
    return s;
  }
  static bool duplicate(const Vec &a, const Vec &b) {
    if (a == b)
      return true;
    // Different numbers of OOV terms can give slightly different constant
    // vectors. They represent the same one-dimensional subspace.
    return a[0] > 0 && b[0] > 0 && a[0] == a[1] && b[0] == b[1] &&
           ranges::all_of(a, [&](double x) { return x == a[0]; }) &&
           ranges::all_of(b, [&](double x) { return x == b[0]; });
  }
  // Coordinates in the already accepted orthonormal basis. The upper
  // triangle stores L^T, so each substitution updates a contiguous tail.
  bool solve(const Vec &x, double inv, Point &p) const {
    for (int j = 0; j < rank; j++) {
      double value = dot(x, *f.accepted[j]) * inv * f.inverse[j];
      if (value > 1. - 1e-12 && duplicate(x, *f.accepted[j])) {
        p.residual = 0;
        return true;
      }
      p.coords[j] = value;
    }
    for (int j = 0; j < rank; j++) {
      double coeff = p.coords[j] * f.upper[j][j];
      p.coords[j] = coeff;
#pragma omp simd
      for (int k = j + 1; k < rank; k++)
        p.coords[k] -= coeff * f.upper[j][k];
    }
    p.residual = 1. - product(p.coords, p.coords, rank);
    return p.residual > 1e-6;
  }
  void append(const Vec &x, double inv, const Point &p, double diagonal) {
    for (int j = 0; j < rank; j++)
      f.upper[j][rank] = p.coords[j];
    f.upper[rank][rank] = 1. / diagonal;
    f.accepted[rank] = &x;
    f.inverse[rank] = inv;
    rank++;
  }
  bool run(const vector<Embedding> &v, const lexical::Index &lex,
           const vector<uint32_t> &ids, const vector<size_t> &ends,
           vector<double> &scores) {
    Point first;
    double firstNorm = sqrt(dot(v[0].x, v[0].x));
    if (!firstNorm)
      first.residual = 0;
    Pool pool;
    size_t cursor = 0;
    for (size_t i = 1; i < v.size(); i++) {
      const auto &row = v[i];
      if (!row.norm)
        continue;
      if (rank == 300) {
        scores[i - 1] = 1;
        continue;
      }
      Point target;
      double norm = row.single ? sqrt(dot(row.x, row.x)) : row.norm,
             inv = 1. / norm;
      if (!solve(row.x, inv, target))
        return false;
      if (!target.residual) {
        scores[i - 1] = norm / row.norm;
        continue;
      }
      double diagonal = sqrt(target.residual);
      double energy = 1. - target.residual;
      bool complete = false;
      if (i < 300) {
        if (first.residual > 0) {
          if (duplicate(v[0].x, row.x)) {
            energy = 1;
            first.residual = 0;
          } else {
            double c = dot(v[0].x, row.x) * inv / firstNorm -
                       product(first.coords, target.coords, rank);
            energy += c * c / first.residual;
            double next = c / diagonal;
            first.coords[rank] = next;
            first.residual -= next * next;
            if (!(first.residual > 1e-6))
              return false;
          }
        }
      } else if (i > 300) {
        while (cursor < ends[i - 301])
          pool.add(lex, ids[cursor++]);
        auto current = pool.get();
        if (current.norm) {
          double scale = 1. / sqrt(dot(current.x, current.x));
          Point prefix;
          if (!solve(current.x, scale, prefix))
            return false;
          if (prefix.residual) {
            complete = rank == 299;
            double c = dot(current.x, row.x) * inv * scale -
                       product(prefix.coords, target.coords, rank);
            energy += c * c / prefix.residual;
          }
        }
      }
      if (!(energy >= 0 && energy < 1. + 1e-8))
        return false;
      scores[i - 1] = complete ? 1. : sqrt(energy) * norm / row.norm;
      append(row.x, inv, target, diagonal);
    }
    return true;
  }
};
