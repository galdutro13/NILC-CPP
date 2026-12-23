#pragma once
// Orthogonal transforms keep the residual itself, avoiding the cancellation
// in 1 - ||projection||^2 on almost dependent sentence vectors.
struct Householder {
  static constexpr int dim = 300;
  struct alignas(64) Reflector {
    Vec vector;
    double tau;
  };
  static Reflector *storage() {
    thread_local auto p = make_unique_for_overwrite<Reflector[]>(dim);
    return p.get();
  }
  Reflector *h = storage();
  int rank = 0;
  double smallest = 1., largestDropped = 0.;
  static double inner(const Vec &a, const Vec &b, int begin, int end = dim) {
    double sum = 0;
#pragma omp simd reduction(+ : sum)
    for (int j = begin; j < end; j++)
      sum += a[j] * b[j];
    return sum;
  }
  void transform(Vec &x, int from = 0) const {
    for (int k = from; k < rank; k++) {
      auto &u = h[k].vector;
      auto a = h[k].tau * inner(u, x, k);
#pragma omp simd
      for (int j = k; j < dim; j++)
        x[j] -= u[j] * a;
    }
  }
  // Apply all previous reflections to eight independent right-hand
  // sides at a time, vectorized across columns. New reflectors generated
  // inside the panel are applied to each column in chronological order.
  struct Panel {
    static constexpr int width = 8;
    alignas(64) double x[dim][width];
    void insert(int col, const Vec &row) {
      for (int j = 0; j < dim; j++)
        x[j][col] = row[j];
    }
    void extract(int col, Vec &row) const {
      for (int j = 0; j < dim; j++)
        row[j] = x[j][col];
    }
    void apply(const Reflector *h, int count) {
      for (int k = 0; k < count; k++) {
        auto &u = h[k].vector;
        alignas(64) double p[4][width]{};
        int j = k;
        for (; j + 3 < dim; j += 4) {
#pragma omp simd
          for (int l = 0; l < width; l++) {
            p[0][l] += u[j] * x[j][l];
            p[1][l] += u[j + 1] * x[j + 1][l];
            p[2][l] += u[j + 2] * x[j + 2][l];
            p[3][l] += u[j + 3] * x[j + 3][l];
          }
        }
        for (; j < dim; j++)
          for (int l = 0; l < width; l++)
            p[0][l] += u[j] * x[j][l];
        for (int l = 0; l < width; l++)
          p[0][l] = ((p[0][l] + p[1][l]) + (p[2][l] + p[3][l])) * h[k].tau;
        for (int m = k; m < dim; m++) {
#pragma omp simd
          for (int l = 0; l < width; l++)
            x[m][l] -= p[0][l] * u[m];
        }
      }
    }
  };
  bool keep(double rem, double norm) {
    if (rem > norm * 1e-12) {
      smallest = min(smallest, rem / norm);
      return true;
    }
    if (norm)
      largestDropped = max(largestDropped, rem / norm);
    return false;
  }
  void append(const Vec &x, double norm) {
    double rem = sqrt(inner(x, x, rank));
    if (!keep(rem, norm))
      return;
    auto &next = h[rank];
    next.vector = x;
    next.vector[rank] += copysign(rem, x[rank]);
    next.tau = 1. / (rem * (rem + abs(x[rank])));
    rank++;
  }
  bool run(const vector<Embedding> &v, const lexical::Index &lex,
           const vector<uint32_t> &ids, const vector<size_t> &ends,
           vector<double> &scores) {
    Pool prefix;
    size_t cursor = 0;
    // Past the dimension limit the first column is replaced, while
    // columns 1..i-1 stay. Keep the first vector as a separate direction
    // so that the main QR factorization only grows.
    bool separate = v.size() > dim;
    Vec first = v[0].x;
    double norm0 = sqrt(dot(first, first));
    Panel panel;
    size_t indices[Panel::width];
    int count = 0, lane = 0, priorRank = 0;
    for (size_t i = separate; i < v.size(); i++) {
      if (!v[i].norm)
        continue;
      if (rank == dim) {
        scores[i - 1] = 1;
        continue;
      }
      Vec x;
      if (lane == count && rank > 16 && i + Panel::width <= v.size()) {
        lane = count = 0;
        for (size_t j = i; j < v.size() && count < Panel::width; j++)
          if (v[j].norm)
            indices[count++] = j;
        if (count == Panel::width) {
          for (int j = 0; j < count; j++)
            panel.insert(j, v[indices[j]].x);
          panel.apply(h, rank);
          priorRank = rank;
        } else
          count = 0;
      }
      if (lane < count) {
        panel.extract(lane++, x);
        transform(x, priorRank);
      } else {
        x = v[i].x;
        transform(x);
      }
      double energy = inner(x, x, 0, rank);
      bool complete = false;
      // After the switch to columns 1..i-1, the dynamic prefix contributes
      // at most one additional orthogonal direction, only for this target.
      if (separate && i < dim && norm0) {
        double r = sqrt(inner(first, first, rank));
        if (keep(r, norm0)) {
          double c = inner(x, first, rank) / r;
          energy += c * c;
        }
      } else if (i > dim) {
        while (cursor < ends[i - dim - 1])
          prefix.add(lex, ids[cursor++]);
        auto p = prefix.get();
        if (p.norm) {
          double n = sqrt(dot(p.x, p.x));
          transform(p.x);
          double r = sqrt(inner(p.x, p.x, rank));
          if (keep(r, n)) {
            complete = rank == dim - 1;
            double a = inner(x, p.x, rank) / r;
            energy += a * a;
          }
        }
      }
      if (i)
        scores[i - 1] = complete ? 1. : sqrt(energy) / v[i].norm;
      int prior = rank;
      append(x, sqrt(dot(v[i].x, v[i].x)));
      if (separate && i < dim && norm0)
        transform(first, prior);
    }
    if (getenv("NILC_SPAN_REPORT"))
      osyncstream(cerr) << "quality " << smallest << " " << largestDropped
                        << "\n";
    return smallest > 5e-12 && largestDropped < 2e-13;
  }
};
