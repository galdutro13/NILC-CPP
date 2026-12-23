#pragma once
// Each CPU worker can dispatch a full bucket to an idle card. If every
// card is busy, keep computing projections on the CPU instead of waiting.
// A queue belongs to one batch and never reorders the output rows.
struct SpanQueue {
  struct Pending {
    size_t index;
    SpanAnalysis data;
    Result values;
  };
  RunChecks &checks;
  vector<SpanDevice *> free;
  static constexpr size_t limits[] = {32,  48,  64,  96,  128, 160, 192,  240,
                                      300, 350, 420, 512, 640, 800, 1024, 1325};
  vector<Pending> buckets[size(limits)];
  size_t minimum, maximum, batch;
  bool report = getenv("NILC_CUDA_STATS");
  bool verify = getenv("NILC_VERIFY_QR");
  mutex protect;
  size_t calls = 0, submitted = 0, bypassed = 0;
  atomic<size_t> rejected{0};
  static size_t option(const char *name, size_t fallback) {
    auto *p = getenv(name);
    return p ? stoul(p) : fallback;
  }
  SpanQueue(const vector<shared_ptr<SpanDevice>> &devices, RunChecks &checks)
      : checks(checks) {
    for (auto &d : devices)
      free.push_back(d.get());
    minimum = clamp(option("NILC_CUDA_QR", 64), size_t(24),
                    size_t(SpanDevice::capacity));
    maximum =
        min(option("NILC_CUDA_QR_MAX", 384), size_t(SpanDevice::capacity));
    batch = clamp(option("NILC_CUDA_QR_BATCH", 32), size_t(1), size_t(64));
    if (getenv("NILC_LEGACY_SPAN") || getenv("NILC_SPAN"))
      maximum = 0;
  }
  bool want(size_t n) const { return n >= minimum && n <= maximum; }
  template <class Emit>
  void finish(Pending &p, const Lexicon &l, Emit &emit,
              optional<bool> valid = {}) {
    if (valid && !*valid)
      rejected++;
    p.data.project(l, valid);
    auto rounded = [](double x) { return nearbyint(x * 1e5) / 1e5; };
    p.values.at("lsa_span_mean") = rounded(avg(p.data.span));
    p.values.at("lsa_span_std") = rounded(deviation(p.data.span));
    checks.capture(p.index, p.data);
    emit(p.index, move(p.values));
  }
  template <class Emit>
  void dispatch(vector<Pending> &group, SpanDevice &device, const Lexicon &l,
                Emit &emit) {
    vector<SpanJob> jobs;
    jobs.reserve(group.size());
    for (auto &p : group) {
      auto &s = p.data;
      auto n = s.sentences.size();
      s.span.resize(n - 1);
      static_assert(offsetof(Embedding, x) == 0 &&
                    sizeof(Vec) == 300 * sizeof(double));
      if (n > 301 && s.saved.size() != n - 301)
        throw logic_error("missing LSA prefixes");
      jobs.push_back({s.sentences.data(), sizeof(Embedding),
                      offsetof(Embedding, norm), s.saved.data(), int(n),
                      s.span.data()});
    }
    device.run(jobs);
    {
      lock_guard guard(protect);
      calls++;
      submitted += jobs.size();
      free.push_back(&device);
    }
    for (size_t i = 0; i < jobs.size(); i++)
      finish(group[i], l, emit, jobs[i].safe);
  }
  template <class Emit> void add(Pending p, const Lexicon &l, Emit &emit) {
    size_t n = p.data.sentences.size();
    auto bin = ranges::lower_bound(limits, n) - begin(limits);
    auto maxRows = limits[bin] + (limits[bin] > 301 ? limits[bin] - 301 : 0);
    size_t goal = min(batch, 65536 / maxRows);
    SpanDevice *dev = nullptr;
    vector<Pending> group;
    {
      lock_guard guard(protect);
      auto &b = buckets[bin];
      if (b.size() + 1 < goal) {
        b.push_back(move(p));
        return;
      }
      if (!free.empty()) {
        b.push_back(move(p));
        group.swap(b);
        dev = free.back();
        free.pop_back();
      } else
        bypassed++;
    }
    if (dev)
      dispatch(group, *dev, l, emit);
    else
      finish(p, l, emit);
  }
  template <class Emit> void flush(const Lexicon &l, Emit &emit) {
    vector<Pending> tail;
    for (auto &b : buckets) {
      if (b.empty())
        continue;
      if (verify) {
        auto *dev = free.back();
        free.pop_back();
        dispatch(b, *dev, l, emit);
      } else
        for (auto &p : b)
          tail.push_back(move(p));
    }
    vector<exception_ptr> errors(tail.size());
#pragma omp parallel for schedule(dynamic, 1) if (tail.size() > 1)
    for (size_t i = 0; i < tail.size(); i++) {
      try {
        finish(tail[i], l, emit);
      } catch (...) {
        errors[i] = current_exception();
      }
    }
    for (auto &e : errors)
      if (e)
        rethrow_exception(e);
    if (report)
      osyncstream(cerr) << "gpu_qr launches=" << calls
                        << " documents=" << submitted
                        << " rank_repeat=" << rejected.load()
                        << " busy=" << bypassed << " tail=" << tail.size()
                        << "\n";
  }
};
