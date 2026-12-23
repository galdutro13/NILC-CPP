#pragma once
#include "pool.hpp"
#include "pooling.hpp"
#include "projection.hpp"
#include "pairs.hpp"
#include "basis.hpp"
#include "householder.hpp"
#include "cholesky.hpp"
// Only the state needed to finish a projection may outlive the
// document. No views into a tokenizer, a batch or a lexical cache.
struct RebuildSpan {};
struct SpanAnalysis {
  struct Recheck {
    size_t n;
    Embedding first;
  };
  vector<Recheck> checks;
  bool reference = false;
  vector<uint32_t> delayed;
  vector<size_t> endings;
  vector<Embedding> sentences;
  vector<Vec> saved;
  vector<double> span;
  void stable(const Lexicon &l, vector<double> &result, bool singlesOnly,
              bool deferChecks = true) {
    Basis basis;
    SingleSolver solver;
    Pool prefix;
    size_t cursor = 0;
    bool allSingle = true;
    double history2 = 0;
    // Resolve an ambiguous insertion with the same SVD rank test as
    // NumPy. Rechecking rank, rather than accepting a nonzero residual
    // from a badly conditioned basis, also repairs all later projections.
    LeastSquares probe;
    auto insert = [&](size_t begin, size_t i) {
      const auto &v = sentences[i];
      auto before = basis.q.size();
      double score = basis.project(v.x, true, v.single);
      if (basis.uncertain && i + 1 < sentences.size()) {
        auto cols = std::span(sentences).subspan(begin, i - begin + 1);
        try {
          probe.solve(cols, sentences[i + 1]);
        } catch (const NonConvergence &) {
          throw RebuildSpan{};
        }
        if (getenv("NILC_RANK_TRACE"))
          osyncstream(cerr) << "probe " << i << " " << before << " "
                            << basis.q.size() << " " << probe.rank << "\n";
        if (probe.rank == int(before))
          basis.q.resize(before);
        else if (probe.rank == int(before + 1)) {
          if (basis.q.size() == before)
            basis.project(v.x, true, v.single, 0.);
        } else
          throw RebuildSpan{};
      }
      return score;
    };
    for (size_t i = 0; i < sentences.size(); i++) {
      auto &v = sentences[i];
      if (singlesOnly && (i >= 300 || !v.single))
        break;
      if (sentences.size() > 300 && i >= 2)
        history2 += sentences[i - 1].norm * sentences[i - 1].norm;
      // At 300 sentences NILC replaces just the first column, retaining all
      // others.
      double score = 0;
      if (i < 300) {
        score = insert(0, i);
        if (allSingle && v.single) {
          Detail::Lap svd(detail);
          score = solver.score(std::span(sentences).first(i), v, basis.q);
          svd.mark(Detail::Svd);
        }
        allSingle &= v.single;
      } else {
        if (i == 300) {
          basis.q.clear();
          for (size_t j = 1; j < i; j++)
            insert(1, j);
        } else {
          if (basis.q.size() < 300)
            while (cursor < endings[i - 301])
              prefix.add(l.index, delayed[cursor++]);
        }
        auto rank = basis.q.size();
        bool uncertain = false;
        if (rank < 300 && prefix.n) {
          auto extra = prefix.get();
          basis.project(extra.x, true);
          uncertain = basis.uncertain ||
                      check_prefix(i, basis.remainder * basis.remainder,
                                   extra.norm * extra.norm, history2);
          if (uncertain) {
            if (deferChecks)
              checks.push_back({i, move(extra)});
            else
              score = probe.project(std::span(sentences).first(i), v, &extra);
          }
        }
        if (uncertain) {
          basis.q.resize(rank);
          insert(1, i);
        } else if (rank == basis.q.size()) {
          score = insert(1, i);
        } else {
          score = basis.project(v.x, false, v.single);
          basis.q.resize(rank);
          insert(1, i);
        }
      }
      if (getenv("NILC_SPAN"))
        cerr << i << " " << setprecision(17) << score << " " << basis.q.size()
             << " " << v.single << "\n";
      if (i)
        result[i - 1] = score;
    }
  }
  void exact(const Lexicon &l) {
    checks.clear();
    reference = true;
    Pool prefix;
    size_t cursor = 0;
    LeastSquares solver;
    for (size_t i = 1; i < sentences.size(); i++) {
      Embedding first;
      if (i > 300) {
        while (cursor < endings[i - 301])
          prefix.add(l.index, delayed[cursor++]);
        first = prefix.get();
      }
      auto cols = std::span(sentences).first(i);
      span[i - 1] =
          solver.project(cols, sentences[i], i >= 300 ? &first : nullptr);
      if (getenv("NILC_SOLVE_TRACE"))
        osyncstream(cerr) << "gel " << i << " " << solver.rank << " "
                          << setprecision(17) << span[i - 1] << " "
                          << solver.singular.front() << " "
                          << (solver.rank ? solver.singular[solver.rank - 1]
                                          : 0.)
                          << "\n";
    }
  }
  // At n=300 the first column is zero (double). At n>300 the moving
  // prefix can be float again. If the retained columns and the target
  // are also float, NumPy casts the minimum-norm coefficients to float
  // before multiplying. In a nearly dependent system this changes the
  // projection substantially, even when the rank itself is correct.
  void checkSinglePrefixes(const Lexicon &l) {
    if (sentences.size() <= 301)
      return;
    auto end = find_if(sentences.begin() + 1, sentences.end(),
                       [](const Embedding &v) { return !v.single; });
    size_t stop = end - sentences.begin();
    if (stop <= 301)
      return;
    Pool prefix;
    size_t cursor = 0, next = 0, original = checks.size();
    for (size_t n = 301; n < stop; ++n) {
      while (cursor < endings[n - 301])
        prefix.add(l.index, delayed[cursor++]);
      if (prefix.promoted)
        break;
      while (next < original && checks[next].n < n)
        ++next;
      if (prefix.n && (next == original || checks[next].n != n))
        checks.push_back({n, prefix.get()});
    }
    if (original && checks.size() != original)
      inplace_merge(checks.begin(), checks.begin() + original, checks.end(),
                    [](auto &a, auto &b) { return a.n < b.n; });
  }
  void project(const Lexicon &l, optional<bool> gpu = nullopt) {
    try {
      if (reference && sentences.size() > 1) {
        span.resize(sentences.size() - 1);
        exact(l);
      } else {
        try {
          incremental(l, gpu);
          checkSinglePrefixes(l);
        } catch (const RebuildSpan &) {
          exact(l);
        }
      }
    } catch (const NonConvergence &e) {
      if (getenv("NILC_SOLVE_TRACE"))
        osyncstream(cerr) << "gel_failed " << e.n << " " << e.info << "\n";
      checks.clear();
      reference = true;
      span.assign(1, numeric_limits<double>::quiet_NaN());
    }
  }
  void incremental(const Lexicon &l, optional<bool> gpu) {
    if (sentences.size() < 2)
      return;
    span.resize(sentences.size() - 1);
    bool adaptive = !getenv("NILC_SPAN") && !getenv("NILC_LEGACY_SPAN");
    bool use = adaptive && sentences.size() >= 24;
    Cholesky trial;
    bool attempt = adaptive && !gpu && sentences.size() >= 8 &&
                   sentences.size() <= 300 && getenv("NILC_CHOLESKY");
    bool accepted = attempt && trial.run(sentences, span);
    if (attempt && !accepted)
      ranges::fill(span, 0.);
    bool fast =
        gpu ? *gpu
            : accepted || (use && Householder{}.run(sentences, l.index, delayed,
                                                    endings, span, saved));
    stable(l, span, fast);
    // A wider replay region applies to normal equations. Both paths
    // still compare the published values at exactly five decimal places.
    auto unsafe = [&](double x) {
      double a = x * 1e5;
      double radius = accepted ? .02 : .001;
      return !(abs(a - (floor(a) + .5)) > radius);
    };
    bool repeat = fast && (unsafe(avg(span)) || unsafe(deviation(span)));
    if (attempt && getenv("NILC_CHOLESKY_REPORT"))
      osyncstream(cerr) << "spd " << sentences.size() << " " << accepted << " "
                        << repeat << " " << trial.smallest << "\n";
    if (getenv("NILC_SPAN_REPORT"))
      osyncstream(cerr) << "qr " << sentences.size() << " " << use << " "
                        << fast << " " << repeat << "\n";
    if (fast && (repeat || getenv("NILC_VERIFY_QR"))) {
      vector<double> original(span.size());
      stable(l, original, false, repeat);
      if (repeat)
        span = move(original);
      else {
        double e = avg(span) - avg(original),
               d = deviation(span) - deviation(original);
        if (getenv("NILC_SPAN_REPORT"))
          osyncstream(cerr) << "error " << e << " " << d << "\n";
        auto eq = [](double a, double b) {
          return nearbyint(a * 1e5) == nearbyint(b * 1e5);
        };
        if (!eq(avg(span), avg(original)) ||
            !eq(deviation(span), deviation(original)))
          throw logic_error("incremental projection mismatch");
      }
    }
  }
};
struct Semantics : SpanAnalysis {
  Pool history, paragraph;
  Pooling planned;
  const PoolRow *deviceRows = nullptr;
  std::span<const PoolStep> deviceSteps;
  size_t deviceStart = 0;
  bool checkDevice = false;
  Embedding deviceRow(size_t index, bool single) const {
    Embedding v;
    v.single = single;
    std::memcpy(v.x.data(), deviceRows[index].x, sizeof(v.x));
    v.measure();
    return v;
  }
  static void checkPool(const Embedding &v, const Pool &p) {
    auto r = p.get();
    if (v.single != r.single ||
        std::memcmp(v.x.data(), r.x.data(), sizeof(v.x)))
      throw logic_error("CUDA pooling mismatch");
  }
  bool deferred = false;
  bool differentLengths = false;
  vector<Embedding> rawSentences;
  size_t save = 0;
  std::span<const size_t> boundaries;
  Within within;
  Embedding previous;
  bool previousSingle = false;
  vector<double> adj, given, para;
  void prepare(size_t n, std::span<const size_t> ends) {
    boundaries = ends;
    // History before sentence j is also the replacement column at
    // j+300. Retain a bounded prefix, then reconstruct lazily if needed.
    if (n > 301 && (deferred || getenv("NILC_SAVE_PREFIX"))) {
      save = min(n - 301, size_t(1024));
      saved.reserve(save);
    }
    sentences.reserve(n);
    given.reserve(n);
    adj.reserve(n);
    endings.reserve(n);
    para.reserve(ends.size());
    within.ends.reserve(ends.size());
  }
  size_t start() const { return within.ends.empty() ? 0 : within.ends.back(); }
  template <bool Para>
  void collect(Pool &p, const lexical::Index &lex, uint32_t pos) {
    static constexpr Vec absent = [] {
      Vec x;
      x.fill(.001);
      return x;
    }();
    p.n++;
    history.n++;
    if constexpr (Para)
      paragraph.n++;
    bool unknown = pos == UINT32_MAX;

    if (unknown) {
      p.promoted = history.promoted = true;
      if constexpr (Para)
        paragraph.promoted = true;
    }
    auto include = [&](const auto &v) {
#pragma omp simd
      for (int j = 0; j < 300; j++) {
        double x = v[j];
        p.sum[j] += x;
        history.sum[j] += x;
        if constexpr (Para)
          paragraph.sum[j] += x;
      }
      if (p.promoted)
        return;
      // The nested pools promote monotonically, from left to right in
      // time. When history is single, the sentence and paragraph are too.
      if (!history.promoted) {
#pragma omp simd
        for (int j = 0; j < 300; j++) {
          float x = float(v[j]);
          p.small[j] += x;
          history.small[j] += x;
          if constexpr (Para)
            paragraph.small[j] += x;
        }
      } else if (Para && !paragraph.promoted) {
#pragma omp simd
        for (int j = 0; j < 300; j++) {
          float x = float(v[j]);
          p.small[j] += x;
          paragraph.small[j] += x;
        }
      } else {
#pragma omp simd
        for (int j = 0; j < 300; j++)
          p.small[j] += float(v[j]);
      }
    };
    if (unknown)
      include(absent);
    else if (lex.compact)
      include(lex.compact[pos]);
    else
      include(lex.vectors[pos]);
  }
  void add(const Lexicon &l, const SentenceTokens &words) {
    Detail::Lap lap(detail);
    if (deviceRows) {
      size_t i = sentences.size();
      auto step = deviceSteps[i];
      auto v = deviceRow(2 * (deviceStart + i), step.flags & PoolStep::Single);
      auto before =
          deviceRow(2 * (deviceStart + i) + 1, step.flags & PoolStep::History);
      if (i && i <= save)
        saved.push_back(before.x);
      if (checkDevice) {
        Pool p;
        checkPool(before, history);
        for (size_t k = 0; k < words.size(); k++) {
          if (!words[k].semantic)
            continue;
          auto id = l.index.words[words[k].key].embedding;
          p.add(l.index, id);
          paragraph.add(l.index, id);
          history.add(l.index, id);
        }
        checkPool(v, p);
      }
      lap.mark(Detail::Pooling);
      if (i) {
        given.push_back(cosine(v, before));
        adj.push_back(cosine(sentences.back(), v));
      }
      lap.mark(Detail::Within);
      sentences.push_back(v);
      lap.mark(Detail::History);
      return;
    }
    Pool p;
    auto before = history.get();
    if (!sentences.empty() && sentences.size() <= save)
      saved.push_back(before.x);
    bool one = boundaries[within.ends.size()] == start() + 1;
    if (!planned.unknown.empty()) {
      auto i = sentences.size(), start = i ? endings[i - 1] : 0;
      planned.reduce(l.index,
                     std::span(delayed).subspan(start, endings[i] - start), i,
                     within.ends.size(), one, p, paragraph, history);
    } else {
      for (size_t k = 0; k < words.size(); k++) {
        differentLengths |= words[k].rawLengthDiff;
        if (!words[k].semantic)
          continue;
        auto pos = l.index.words[words[k].key].embedding;
        if (one)
          collect<false>(p, l.index, pos);
        else
          collect<true>(p, l.index, pos);
        delayed.push_back(pos);
      }
      endings.push_back(delayed.size());
    }
    auto v = p.get();
    lap.mark(Detail::Pooling);
    size_t i = sentences.size();
    if (i) {
      given.push_back(cosine(v, before));
      adj.push_back(cosine(sentences.back(), v));
    }
    lap.mark(Detail::Within);
    sentences.push_back(v);
    lap.mark(Detail::History);
  }
  void close() {
    // Only neighboring paragraphs contribute to the paragraph metric.
    // If the paragraph has one sentence the two embeddings are identical,
    // and two consecutive singletons already have an adjacent cosine.
    size_t begin = start();
    bool one = sentences.size() == begin + 1;
    if (!one) {
      Embedding current;
      if (deviceRows && sentences.size() > begin) {
        auto &step = deviceSteps[sentences.size() - 1];
        if (step.paragraph < 0)
          throw logic_error("missing paragraph row");
        current = deviceRow(step.paragraph, step.flags & PoolStep::Paragraph);
        if (checkDevice)
          checkPool(current, paragraph);
      } else
        current = paragraph.get();
      if (!within.ends.empty())
        para.push_back(
            cosine(previousSingle ? sentences[begin - 1] : previous, current));
      previous = move(current);
      paragraph = {};
    } else if (!within.ends.empty()) {
      para.push_back(previousSingle ? adj.back()
                                    : cosine(previous, sentences.back()));
    }
    if (checkDevice && one)
      paragraph = {};
    previousSingle = one;
    within.close(sentences.size());
  }
  // In NILC-Metrix, the paragraph comparisons and within-paragraph
  // deviation test len(token) > 2 *before* lowercasing. Other LSA
  // metrics test the lowercased token. For example U+0130 expands to
  // two code points. Rebuild only these two streams when the keys differ.
  void originalLengths(const Lexicon &l,
                       std::span<const vector<string>> group) {
    if (!differentLengths)
      return;
    para.clear();
    rawSentences.reserve(group.size());
    Embedding last;
    bool haveLast = false;
    size_t begin = 0;
    for (auto end : boundaries) {
      Pool par;
      for (size_t i = begin; i < end; i++) {
        Pool sentence;
        for (const auto &raw : group[i]) {
          if (!Token::includeLSA(raw))
            continue;
          auto pos = l.index[lower(raw)].embedding;
          par.add(l.index, pos);
          sentence.add(l.index, pos);
        }
        rawSentences.push_back(sentence.get());
      }
      auto current = par.get();
      if (haveLast)
        para.push_back(cosine(last, current));
      haveLast = true;
      last = move(current);
      begin = end;
    }
  }
  void publish(Result &m, const Lexicon &l) {
    Detail::Lap spanLap(detail);
    if (!deferred)
      project(l);
    spanLap.mark(Detail::Span);
    auto metrics = [&](string key, vector<double> &v) {
      m["lsa_" + key + "_mean"] = avg(v);
      m["lsa_" + key + "_std"] = deviation(v);
    };
    metrics("adj", adj);
    metrics("paragraph", para);
    metrics("givenness", given);
    metrics("span", span);
    Detail::Lap lap(detail);
    if (differentLengths) {
      m["lsa_all_mean"] = meanCosine(sentences);
      m["lsa_all_std"] = within.stream(rawSentences);
    } else {
      m["lsa_all_mean"] = meanCosine(sentences, &within);
      m["lsa_all_std"] = within.result(sentences);
    }
    lap.mark(Detail::Pairs);
  }
};
