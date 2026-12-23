#pragma once
#include "embedding.hpp"
struct Pool {
  Vec sum{};
  array<float, 300> small{};
  size_t n = 0;
  bool promoted = false;
  static bool include(string_view word) {
    // Validated UTF-8. The original keeps words with > 2 code points.
    if (word.size() < 3)
      return false;
    if ((static_cast<unsigned char>(word[0]) |
         static_cast<unsigned char>(word[1])) < 128)
      return true;
    int count = 0;
    for (unsigned char c : word)
      if ((c & 192) != 128 && ++count == 3)
        return true;
    return false;
  }
  void add(const lexical::Index &lex, uint32_t pos) {
    ++n;
    if (pos == UINT32_MAX) {
      promoted = true;
      for (auto &x : sum)
        x += .001;
    } else {
      const auto &v = lex.vectors[pos];
      for (int j = 0; j < 300; j++)
        sum[j] += v[j];
      if (!promoted)
        for (int j = 0; j < 300; j++)
          small[j] += float(v[j]);
    }
  }
  Embedding get() const {
    Embedding v;
    if (n) {
      v.single = !promoted;
      for (int j = 0; j < 300; j++)
        v.x[j] = promoted ? sum[j] / n : small[j] / float(n);
      v.measure();
    }
    return v;
  }
};
#include "projection.hpp"
#include "pairs.hpp"
struct Basis {
  vector<Vec> q;
  double residual(Vec &x) const {
    for (int pass = 0; pass < 2; pass++)
      for (auto &v : q) {
        double a = dot(x, v);
        for (int j = 0; j < 300; j++)
          x[j] -= a * v[j];
      }
    return sqrt(dot(x, x));
  }
  double project(const Vec &x, bool insert, bool single = false) {
    double n = sqrt(dot(x, x));
    if (!n)
      return 0;
    if (q.size() == 300)
      return 1;
    Vec y = x;
    double rem = residual(y);
    if (insert && rem > n * 1e-12) {
      Vec unit = y;
      for (auto &a : unit)
        a /= rem;
      q.push_back(unit);
    }
    for (int j = 0; j < 300; j++)
      y[j] = x[j] - y[j];
    double den = sqrt(dot(y, y)) * (single ? sqrt(sdot(x, x)) : n);
    return den ? dot(x, y) / den : 0;
  }
};
#include "householder.hpp"
struct Semantics {
  Pool history, paragraph;
  vector<uint32_t> delayed;
  vector<size_t> endings;
  vector<Embedding> sentences, paras;
  size_t start = 0;
  vector<double> within, adj, given, span;
  void add(const Lexicon &l, const vector<string> &words,
           const vector<uint32_t> &ids) {
    Detail::Lap lap(detail);
    Pool p;
    auto before = history.get();
    for (size_t k = 0; k < words.size(); k++) {
      if (!Pool::include(words[k]))
        continue;
      auto pos = l.index.words[ids[k]].embedding;
      p.add(l.index, pos);
      history.add(l.index, pos);
      paragraph.add(l.index, pos);
      delayed.push_back(pos);
    }
    endings.push_back(delayed.size());
    auto v = p.get();
    lap.mark(Detail::Pooling);
    size_t i = sentences.size();
    if (i) {
      given.push_back(cosine(v, before));
      if (start == i)
        adj.push_back(cosine(sentences.back(), v));
      for (size_t j = start; j < i; j++) {
        double c = cosine(sentences[j], v);
        if (j + 1 == i)
          adj.push_back(c);
        within.push_back(c);
      }
    }
    lap.mark(Detail::Within);
    sentences.push_back(v);
    lap.mark(Detail::History);
  }
  void stable(const Lexicon &l, vector<double> &result,
              bool singlesOnly) const {
    Basis basis;
    SingleSolver solver;
    Pool prefix;
    size_t cursor = 0;
    bool allSingle = true;
    for (size_t i = 0; i < sentences.size(); i++) {
      auto &v = sentences[i];
      if (singlesOnly && (i >= 300 || !v.single))
        break;
      // At 300 sentences NILC replaces just the first column, retaining all
      // others.
      double score = 0;
      if (i < 300) {
        score = basis.project(v.x, true, v.single);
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
            basis.project(sentences[j].x, true);
        } else {
          if (basis.q.size() < 300)
            while (cursor < endings[i - 301])
              prefix.add(l.index, delayed[cursor++]);
        }
        auto rank = basis.q.size();
        if (rank < 300 && prefix.n)
          basis.project(prefix.get().x, true);
        if (rank == basis.q.size()) {
          score = basis.project(v.x, true, v.single);
        } else {
          score = basis.project(v.x, false, v.single);
          basis.q.resize(rank);
          basis.project(v.x, true);
        }
      }
      if (getenv("NILC_SPAN"))
        cerr << i << " " << score << " " << basis.q.size() << " " << v.single
             << "\n";
      if (i)
        result[i - 1] = score;
    }
  }
  void project(const Lexicon &l) {
    if (sentences.size() < 2)
      return;
    span.resize(sentences.size() - 1);
    bool use = sentences.size() >= 24 && !getenv("NILC_SPAN") &&
               !getenv("NILC_LEGACY_SPAN");
    bool fast =
        use && Householder{}.run(sentences, l.index, delayed, endings, span);
    stable(l, span, fast);
    auto unsafe = [](double x) {
      double a = x * 1e5;
      return !(abs(a - (floor(a) + .5)) > 1e-3);
    };
    bool repeat = fast && (unsafe(avg(span)) || unsafe(deviation(span)));
    if (getenv("NILC_SPAN_REPORT"))
      osyncstream(cerr) << "qr " << sentences.size() << " " << use << " "
                        << fast << " " << repeat << "\n";
    if (fast && (repeat || getenv("NILC_VERIFY_QR"))) {
      vector<double> original(span.size());
      stable(l, original, false);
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
          throw logic_error("Householder projection mismatch");
      }
    }
  }
  void close() {
    paras.push_back(paragraph.get());
    paragraph = {};
    start = sentences.size();
  }
  void publish(Result &m, const Lexicon &l) {
    Detail::Lap spanLap(detail);
    project(l);
    spanLap.mark(Detail::Span);
    vector<double> pairs;
    for (size_t i = 1; i < paras.size(); i++)
      pairs.push_back(cosine(paras[i - 1], paras[i]));
    auto metrics = [&](string key, vector<double> &v) {
      m["lsa_" + key + "_mean"] = avg(v);
      m["lsa_" + key + "_std"] = deviation(v);
    };
    metrics("adj", adj);
    metrics("paragraph", pairs);
    metrics("givenness", given);
    metrics("span", span);
    Detail::Lap lap(detail);
    m["lsa_all_mean"] = meanCosine(sentences);
    m["lsa_all_std"] = deviation(within);
    lap.mark(Detail::Pairs);
  }
};
