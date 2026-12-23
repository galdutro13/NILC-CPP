#pragma once
// The divide-and-conquer SVD used by the original can fail to converge
// on long runs of identical nonzero columns even well before full rank.
// Check the actual matrices, including all duplicates. Each candidate
// prefix is an independent solve, so a long run need not stall one worker
// at the end of a batch. Only the original two span fields can be null.
struct RunChecks {
  struct Candidate {
    vector<Embedding> data;
    vector<int> lengths;
    Result row;
    atomic<bool> failed{false};
    void check(LeastSquares &solver, std::span<const Embedding> columns,
               int n) {
      if (failed.load(memory_order_relaxed))
        return;
      try {
        solver.solve(columns.first(n), columns[n]);
      } catch (const NonConvergence &err) {
        failed.store(true, memory_order_relaxed);
        if (getenv("NILC_SOLVE_TRACE"))
          osyncstream(cerr)
              << "gel_failed " << err.n << " " << err.info << "\n";
      }
    }
  };
  struct Task {
    Candidate *job;
    int n;
  };
  static constexpr size_t budget = 128ULL << 20;
  size_t limit;
  vector<unique_ptr<Candidate>> rows;
  atomic<size_t> bytes{0};

  RunChecks(size_t n, bool strict) : limit(strict ? 0 : 96), rows(n) {
    if (!strict)
      if (auto *p = getenv("NILC_CHECK_RUNS"))
        limit = stoul(p);
  }
  void capture(size_t index, std::span<const Embedding> sentences) {
    if (!limit || sentences.size() <= limit)
      return;
    size_t run = 0;
    auto &c = rows[index];
    for (size_t i = 1; i < min(sentences.size(), size_t(300)); ++i) {
      auto &v = sentences[i - 1];
      if (!v.norm) {
        run = 0;
        continue;
      }
      if (run && (v.x[0] != sentences[i - 2].x[0] || v.x != sentences[i - 2].x))
        run = 0;
      ++run;
      if (run >= limit && run < i) {
        if (!c)
          c = make_unique<Candidate>();
        c->lengths.push_back(i);
      }
    }
    if (!c)
      return;
    auto count = c->lengths.back() + 1;
    if (getenv("NILC_RANK_TRACE"))
      osyncstream(cerr) << "checked " << sentences.size() << " "
                        << c->lengths.size() << "\n";
    auto size = count * sizeof(Embedding);
    if (bytes.fetch_add(size, memory_order_relaxed) + size <= budget) {
      c->data.assign(sentences.begin(), sentences.begin() + count);
    } else {
      // Bound memory on adversarial batches without dropping any check.
      LeastSquares solver;
      for (int n : c->lengths)
        c->check(solver, sentences, n);
      c->lengths.clear();
    }
  }
  template <class Emit> void finish(Emit &emit) {
    if (!bytes.load(memory_order_relaxed))
      return;
    vector<Task> tasks;
    for (auto &c : rows)
      if (c && !isnan(c->row.at("lsa_span_mean")))
        for (int n : c->lengths)
          tasks.push_back({c.get(), n});
    ranges::sort(tasks, greater{}, &Task::n);
    vector<exception_ptr> errors(tasks.size());
#pragma omp parallel if (tasks.size() > 1)
    {
      LeastSquares solver;
#pragma omp for schedule(dynamic, 1)
      for (size_t i = 0; i < tasks.size(); i++) {
        auto [c, n] = tasks[i];
        try {
          c->check(solver, c->data, n);
        } catch (...) {
          errors[i] = current_exception();
        }
      }
    }
    for (auto &e : errors)
      if (e)
        rethrow_exception(e);
    for (size_t i = 0; i < rows.size(); i++)
      if (auto &c = rows[i]) {
        if (c->failed.load(memory_order_relaxed))
          for (auto key : {"lsa_span_mean", "lsa_span_std"})
            c->row.at(key) = numeric_limits<double>::quiet_NaN();
        emit(i, move(c->row));
      }
  }
};
