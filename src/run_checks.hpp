#pragma once
// Only the two span fields need delayed publication. Each checked system
// includes the original columns, even in singular or repeated histories.
// Keep document-level state local to this batch.
struct RunChecks {
  struct Candidate {
    vector<Embedding> data;
    vector<int> runs;
    vector<SpanAnalysis::Recheck> dynamic;
    vector<double> scores;
    Result row;
    atomic<bool> failed{false};
    void check(LeastSquares &solver, std::span<const Embedding> columns, int n,
               const Embedding *replacement) {
      if (failed.load(memory_order_relaxed))
        return;
      try {
        if (replacement)
          scores[n - 1] =
              solver.project(columns.first(n), columns[n], replacement);
        else
          solver.solve(columns.first(n), columns[n]);
      } catch (const NonConvergence &err) {
        failed.store(true, memory_order_relaxed);
        if (getenv("NILC_SOLVE_TRACE"))
          osyncstream(cerr)
              << "gel_failed " << err.n << " " << err.info << "\n";
      }
    }
    void publish() {
      if (failed.load(memory_order_relaxed)) {
        for (auto key : {"lsa_span_mean", "lsa_span_std"})
          row.at(key) = numeric_limits<double>::quiet_NaN();
      } else if (!scores.empty()) {
        auto rounded = [](double x) { return nearbyint(x * 1e5) / 1e5; };
        row.at("lsa_span_mean") = rounded(avg(scores));
        row.at("lsa_span_std") = rounded(deviation(scores));
      }
    }
  };
  struct Task {
    Candidate *job;
    int n;
    const Embedding *replacement;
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
  void capture(size_t index, SpanAnalysis &s) {
    const auto &sentences = s.sentences;
    if (s.reference ||
        (s.checks.empty() && (!limit || sentences.size() <= limit)))
      return;
    auto &c = rows[index];
    size_t count = 0, run = 0;
    // On long runs of identical nonzero columns the original occasionally
    // fails to converge. Check those systems directly before the switch
    // after 300. Never synthesize an exception from the run length.
    for (size_t i = 1; limit && i < min(sentences.size(), size_t(301)); ++i) {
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
        c->runs.push_back(i);
        count = i + 1;
      }
    }
    if (!s.checks.empty()) {
      if (!c)
        c = make_unique<Candidate>();
      count = s.checks.back().n + 1;
      c->dynamic = move(s.checks);
      c->scores = move(s.span);
    }
    if (!c)
      return;
    if (getenv("NILC_RANK_TRACE"))
      osyncstream(cerr) << "checked " << sentences.size() << " "
                        << c->runs.size() << " " << c->dynamic.size() << "\n";
    auto size = count * sizeof(Embedding) +
                c->dynamic.capacity() * sizeof(SpanAnalysis::Recheck) +
                c->scores.capacity() * sizeof(double);
    if (bytes.fetch_add(size, memory_order_relaxed) + size <= budget) {
      c->data.assign(sentences.begin(), sentences.begin() + count);
    } else {
      // Bound the copied matrices even on adversarial batches. If the
      // budget is exhausted, solve against the available data in place.
      LeastSquares solver;
      for (int n : c->runs)
        c->check(solver, sentences, n, nullptr);
      for (auto &r : c->dynamic)
        c->check(solver, sentences, r.n, &r.first);
      c->runs.clear();
      vector<SpanAnalysis::Recheck>().swap(c->dynamic);
    }
  }
  template <class Emit> void finish(Emit &emit) {
    if (!bytes.load(memory_order_relaxed))
      return;
    vector<Task> tasks;
    for (auto &c : rows)
      if (c) {
        for (int n : c->runs)
          tasks.push_back({c.get(), n, nullptr});
        // Replay in increasing order. If the original fails, later jobs
        // of the same document need no further numerical work.
        for (auto &r : c->dynamic)
          tasks.push_back({c.get(), int(r.n), &r.first});
      }
    vector<exception_ptr> errors(tasks.size());
#pragma omp parallel if (tasks.size() > 1)
    {
      LeastSquares solver;
#pragma omp for schedule(dynamic, 1)
      for (size_t i = 0; i < tasks.size(); i++) {
        auto [c, n, x] = tasks[i];
        try {
          c->check(solver, c->data, n, x);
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
        c->publish();
        emit(i, move(c->row));
      }
  }
};
