// This header is injected only into an isolated single-thread diagnostic build.
// Timers nest. A caller's time includes any subordinate operation.
struct RecheckProbe {
  enum Kind {
    AllPairs, MeanReplay, StdReplay, SpanTotal, Quick, Stable, Single,
    Replay, Rebuild, Solve, Deferred, Count
  };
  static unsigned long long now() {
    timespec t{};
    if (clock_gettime(CLOCK_THREAD_CPUTIME_ID, &t))
      std::abort();
    return 1000000000ULL * t.tv_sec + t.tv_nsec;
  }
  unsigned long long calls[Count]{}, ns[Count]{};
  size_t sentences = 0, attempted = 0, accepted = 0;
  struct Timer {
    Kind kind;
    unsigned long long start;
    explicit Timer(Kind k) : kind(k), start(now()) {}
    ~Timer();
  };
  void write(size_t n) {
    if (n != 1 || omp_get_max_threads() != 1)
      throw std::logic_error("probe requires a single document and thread");
    std::cerr << "counts " << sentences << " " << attempted << " " << accepted;
    for (int i = 0; i < Count; ++i)
      std::cerr << " " << calls[i] << " " << ns[i];
    std::cerr << "\n";
    *this = {};
  }
};
thread_local RecheckProbe rechecks;
RecheckProbe::Timer::~Timer() {
  rechecks.ns[kind] += now() - start;
  rechecks.calls[kind]++;
}
