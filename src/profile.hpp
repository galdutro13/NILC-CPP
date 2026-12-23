#pragma once
// Optional fine-grained measurements. Each thread writes only its own
// document. No text or IDs are emitted. These intervals can be nested.
struct Detail {
  enum Part {
    Features,
    Dense,
    Decode,
    Lower,
    Read,
    Semantics,
    Pooling,
    Within,
    Span,
    Svd,
    History,
    Pattern,
    Words,
    Finish,
    StatsPublish,
    Pairs,
    ExtraPublish,
    Punctuation,
    Conjunction,
    Round,
    Normalize,
    Segment,
    Tokenize,
    Clean,
    Score,
    Count
  };
  static constexpr const char *labels[] = {
      "features",  "dense",   "decode",   "lower",       "read",
      "semantics", "pooling", "within",   "span",        "svd",
      "history",   "pattern", "words",    "finish",      "stats",
      "pairs",     "extra",   "punct",    "conjunction", "rounding",
      "normalize", "segment", "tokenize", "clean",       "score"};
  static_assert(size(labels) == Count);
  bool on = getenv("NILC_DETAIL");
  double time[Count]{};
  struct Lap {
    Detail &detail;
    double last;
    explicit Lap(Detail &d) : detail(d), last(d.on ? omp_get_wtime() : 0.) {}
    void mark(Part p) {
      if (!detail.on)
        return;
      double now = omp_get_wtime();
      detail.time[p] += now - last;
      last = now;
    }
  };
  void write(size_t bytes, size_t sentences, size_t tokens) {
    if (!on)
      return;
    osyncstream out(cerr);
    out << "detail bytes=" << bytes << " sents=" << sentences
        << " tokens=" << tokens;
    for (size_t i = 0; i < Count; i++)
      out << " " << labels[i] << "=" << time[i];
    out << "\n";
    ranges::fill(time, 0.);
  }
};
thread_local Detail detail;
