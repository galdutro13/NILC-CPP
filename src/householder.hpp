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
#ifdef __AVX512F__
    // In the fused traversal the next dot product starts with the
    // updated panel still in registers. Four accumulators preserve the
    // same reduction tree as apply(). No changes to the reflector order.
    template <bool fused, bool fma>
    void vectorize(const Reflector *h, int count) {
      __m512d prev{};
      for (int k = 0; k < count; ++k) {
        const auto &u = h[k].vector;
        __m512d p[4]{};
        bool update = fused && k;
        auto subtract = [&](int j) {
          auto row = _mm512_load_pd(x[j]);
          auto a = _mm512_set1_pd(h[k - 1].vector[j]);
          if constexpr (fma)
            row = _mm512_fnmadd_pd(prev, a, row);
          else
            row = _mm512_sub_pd(row, _mm512_mul_pd(prev, a));
          _mm512_store_pd(x[j], row);
          return row;
        };
        auto term = [&](int j, int lane) {
          auto row = update ? subtract(j) : _mm512_load_pd(x[j]);
          auto a = _mm512_set1_pd(u[j]);
          if constexpr (fma)
            p[lane] = _mm512_fmadd_pd(a, row, p[lane]);
          else
            p[lane] = _mm512_add_pd(p[lane], _mm512_mul_pd(a, row));
        };
        if (update)
          subtract(k - 1);
        int j = k;
        for (; j + 3 < dim; j += 4) {
          term(j, 0);
          term(j + 1, 1);
          term(j + 2, 2);
          term(j + 3, 3);
        }
        for (; j < dim; j++)
          term(j, 0);
        auto sum =
            _mm512_add_pd(_mm512_add_pd(p[0], p[1]), _mm512_add_pd(p[2], p[3]));
        prev = _mm512_mul_pd(sum, _mm512_set1_pd(h[k].tau));
        if (!fused || k + 1 == count) {
          for (int m = k; m < dim; m++) {
            auto row = _mm512_load_pd(x[m]);
            auto a = _mm512_set1_pd(u[m]);
            if constexpr (fma)
              row = _mm512_fnmadd_pd(prev, a, row);
            else
              row = _mm512_sub_pd(row, _mm512_mul_pd(prev, a));
            _mm512_store_pd(x[m], row);
          }
        }
      }
    }
#endif
    void transform(const Reflector *h, int count, int mode) {
#ifdef __AVX512F__
      switch (mode) {
      case 1:
        return vectorize<false, false>(h, count);
      case 2:
        return vectorize<true, false>(h, count);
      case 3:
        return vectorize<false, true>(h, count);
      case 4:
        return vectorize<true, true>(h, count);
      }
#endif
      apply(h, count);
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
           vector<double> &scores, std::span<const Vec> reuse = {}) {
    Pool prefix;
    size_t cursor = 0;
    // Past the dimension limit the first column is replaced, while
    // columns 1..i-1 stay. Keep the first vector as a separate direction
    // so that the main QR factorization only grows.
    bool separate = v.size() > dim;
    Vec first = v[0].x;
    double norm0 = sqrt(dot(first, first));
    const char *value = getenv("NILC_PANEL");
    int panelMode = value ? atoi(value) : 2;
    Panel panel;
    size_t indices[Panel::width];
    int count = 0, lane = 0, priorRank = 0;
    // A hit means an accepted nonzero column is exactly equal. A hash
    // collision only loses a shortcut. The separately held first column
    // is never entered because it disappears at the history transition.
    const Vec *seen[512]{};
    auto slot = [&](const Vec &x) -> const Vec *& {
      return seen[(bit_cast<uint64_t>(x[0]) * 11400714819323198485ull) >> 55];
    };
    auto duplicate = [&](const Vec &x) {
      auto *p = slot(x);
      return p && (*p)[0] == x[0] && *p == x;
    };
    double history2 = 0;
    bool risky = false;
    int repeats = 0;
    auto advance = [&](size_t i) {
      if (i - dim <= reuse.size())
        return reuse[i - dim - 1];
      while (cursor < ends[i - dim - 1])
        prefix.add(lex, ids[cursor++]);
      return prefix.get().x;
    };
    double prefixNorm[Panel::width / 2];
    for (size_t i = separate; i < v.size(); i++) {
      if (separate && i >= 2)
        history2 += v[i - 1].norm * v[i - 1].norm;
      if (!v[i].norm)
        continue;
      const auto &target = v[i];
      auto full = [&] {
        return target.single ? sqrt(dot(target.x, target.x)) / target.norm : 1.;
      };
      if (rank == dim) {
        scores[i - 1] = full();
        continue;
      }
      // A skipped row was already checked when the panel was built,
      // even if the corresponding direct-mapped slot has since changed.
      if ((lane < count && indices[lane] > i) || duplicate(target.x)) {
        if (lane < count && indices[lane] == i)
          ++lane;
        scores[i - 1] = full();
        ++repeats;
        continue;
      }
      Vec x;
      // In a long, low-rank document both the target and its dynamic
      // prefix need the same earlier reflections. Batch them together.
      bool dynamic = i > dim;
      int width = dynamic ? Panel::width / 2 : Panel::width;
      if (lane == count && rank > 16 && i + width <= v.size()) {
        lane = count = 0;
        size_t stop = dynamic ? v.size() : min(v.size(), size_t(dim + 1));
        for (size_t j = i; j < stop && count < width; j++)
          if (v[j].norm && !duplicate(v[j].x))
            indices[count++] = j;
        if (count == width) {
          for (int j = 0; j < count; j++) {
            panel.insert(j, v[indices[j]].x);
            if (dynamic) {
              auto p = advance(indices[j]);
              panel.insert(width + j, p);
              prefixNorm[j] = sqrt(dot(p, p));
            }
          }
          panel.transform(h, rank, panelMode);
          priorRank = rank;
        } else
          count = 0;
      }
      bool batch = lane < count;
      if (batch) {
        panel.extract(lane, x);
        transform(x, priorRank);
      } else {
        x = target.x;
        transform(x);
      }
      double energy = inner(x, x, 0, rank);
      bool complete = false;
      // After the switch to columns 1..i-1, the dynamic prefix contributes
      // at most one additional orthogonal direction, only for this target.
      if (separate && i <= dim && norm0) {
        double r = sqrt(inner(first, first, rank));
        if (keep(r, norm0)) {
          double c = inner(x, first, rank) / r;
          energy += c * c;
        }
      } else if (dynamic) {
        Vec x0;
        double n;
        if (batch) {
          panel.extract(width + lane, x0);
          n = prefixNorm[lane];
        } else {
          x0 = advance(i);
          n = sqrt(dot(x0, x0));
        }
        if (n) {
          transform(x0, batch ? priorRank : 0);
          double r = sqrt(inner(x0, x0, rank));
          risky |= nilc::check_prefix(i, r * r, n * n, history2);
          if (keep(r, n)) {
            complete = rank == dim - 1;
            double a = inner(x, x0, rank) / r;
            energy += a * a;
          }
        }
      }
      lane += batch;
      if (i)
        scores[i - 1] = complete ? full() : sqrt(energy) / v[i].norm;
      int prior = rank;
      append(x, target.single ? sqrt(dot(target.x, target.x)) : target.norm);
      if (prior != rank)
        slot(target.x) = &target.x;
      if (separate && i < dim && norm0)
        transform(first, prior);
    }
    if (getenv("NILC_SPAN_REPORT"))
      osyncstream(cerr) << "quality " << smallest << " " << largestDropped
                        << " " << repeats << "\n";
    return !risky && smallest > 5e-12 && largestDropped < 2e-13;
  }
};
