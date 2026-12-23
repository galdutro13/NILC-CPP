#pragma once
// The original arrays start in single precision. An unknown entry
// promotes the whole corresponding array, including all earlier entries.
// Look ahead at token IDs only. This lets a sentence/paragraph use one
// accumulator, and the running history keep both only until promotion.
struct Pooling {
  enum Kind { Unused, Single, Double, Both };
  vector<uint8_t> unknown, promotes;
  size_t first = SIZE_MAX;
  bool verify = false;
  unique_ptr<array<Pool, 2>> reference;

  template <class Get>
  void plan(const lexical::Index &lex, size_t n, Get get,
            std::span<const size_t> boundaries, vector<uint32_t> &ids,
            vector<size_t> &ends, bool &different) {
    verify = getenv("NILC_VERIFY_POOL");
    if (verify)
      reference = make_unique<array<Pool, 2>>();
    unknown.resize(n);
    promotes.resize(boundaries.size());
    ids.reserve(n * 6);
    size_t paragraph = 0;
    for (size_t i = 0; i < n; ++i) {
      while (boundaries[paragraph] <= i)
        ++paragraph;
      for (auto *word : get(i)) {
        different |= word->rawLengthDiff;
        if (!word->semantic)
          continue;
        auto pos = lex.words[word->key].embedding;
        ids.push_back(pos);
        if (pos == UINT32_MAX) {
          first = min(first, i);
          unknown[i] = promotes[paragraph] = true;
        }
      }
      ends.push_back(ids.size());
    }
  }
  template <Kind A, Kind B, Kind C, class T>
  static void collect(Pool &sentence, Pool &paragraph, Pool &history,
                      const T *table, std::span<const uint32_t> ids) {
    for (auto pos : ids) {
      // Only double accumulators can contain a missing embedding.
      if constexpr (A == Double) {
        if (pos == UINT32_MAX) {
#pragma omp simd
          for (int j = 0; j < 300; ++j) {
            sentence.sum[j] += .001;
            if constexpr (B == Double)
              paragraph.sum[j] += .001;
            history.sum[j] += .001;
          }
          continue;
        }
      }
      const auto &v = table[pos];
#pragma omp simd
      for (int j = 0; j < 300; ++j) {
        auto x = v[j];
        if constexpr (A == Double)
          sentence.sum[j] += x;
        else
          sentence.small[j] += float(x);
        if constexpr (B == Double)
          paragraph.sum[j] += x;
        if constexpr (B == Single)
          paragraph.small[j] += float(x);
        if constexpr (C != Single)
          history.sum[j] += x;
        if constexpr (C != Double)
          history.small[j] += float(x);
      }
    }
  }
  void reduce(const lexical::Index &lex, std::span<const uint32_t> ids,
              size_t i, size_t group, bool one, Pool &p, Pool &par,
              Pool &hist) {
    p.n = ids.size();
    p.promoted = unknown[i];
    hist.n += ids.size();
    hist.promoted = i >= first;
    if (!one) {
      par.n += ids.size();
      par.promoted = promotes[group];
    }
    auto apply = [&]<Kind A, Kind B, Kind C>() {
      if (lex.compact)
        collect<A, B, C>(p, par, hist, lex.compact.get(), ids);
      else
        collect<A, B, C>(p, par, hist, lex.vectors.data(), ids);
    };
    if (first == SIZE_MAX) {
      if (one)
        apply.template operator()<Single, Unused, Single>();
      else
        apply.template operator()<Single, Single, Single>();
    } else if (p.promoted) {
      if (one)
        apply.template operator()<Double, Unused, Double>();
      else
        apply.template operator()<Double, Double, Double>();
    } else {
      auto known = [&]<Kind C>() {
        if (one)
          apply.template operator()<Single, Unused, C>();
        else if (par.promoted)
          apply.template operator()<Single, Double, C>();
        else
          apply.template operator()<Single, Single, C>();
      };
      if (hist.promoted)
        known.template operator()<Double>();
      else
        known.template operator()<Both>();
    }
    if (verify) {
      Pool sentence;
      auto &[para, history] = *reference;
      if (!one && ids.size() == par.n)
        para = {};
      for (auto pos : ids) {
        sentence.add(lex, pos);
        history.add(lex, pos);
        if (!one)
          para.add(lex, pos);
      }
      auto equal = [](const Pool &a, const Pool &b) {
        return a.n == b.n && (a.promoted ? a.sum == b.sum : a.small == b.small);
      };
      if (!equal(p, sentence) || !equal(hist, history) ||
          (!one && !equal(par, para)))
        throw logic_error("LSA pool mismatch");
    }
  }
};
