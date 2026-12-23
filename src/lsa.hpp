#pragma once
// The original model contains float32 vectors. An unknown word or an empty
// sentence promotes the reduction to double, as in numpy.array(...).mean(0).
struct Embedding {
  Vec x{};
  bool single = false;
  double norm = 0;
  void measure();
};
struct Pool {
  Vec sum{};
  array<float, 300> small{};
  size_t n = 0;
  bool promoted = false;
  void add(const Lexicon &lex, const string &w) {
    if (icu::UnicodeString::fromUTF8(w).countChar32() <= 2)
      return;
    auto it = lex.vocab.find(w);
    n++;
    if (it == lex.vocab.end()) {
      promoted = true;
      for (auto &x : sum)
        x += .001;
    } else {
      auto &v = lex.vectors[it->second];
      for (int j = 0; j < 300; j++) {
        sum[j] += v[j];
        small[j] += float(v[j]);
      }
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
inline double dot(const Vec &a, const Vec &b) {
  double r = 0;
#pragma omp simd reduction(+ : r)
  for (int j = 0; j < 300; j++)
    r += a[j] * b[j];
  return r;
}
float sdot(const Vec &a, const Vec &b) {
  float r = 0;
  for (int k = 0; k < 300; k++)
    r += float(a[k]) * float(b[k]);
  return r;
}
void Embedding::measure() {
  norm = single ? double(sqrt(sdot(x, x))) : sqrt(dot(x, x));
}
double cosine(const Embedding &a, const Embedding &b) {
  double denom = a.norm * b.norm;
  if (!denom)
    return 0;
  if (a.single && b.single)
    return sdot(a.x, b.x) / float(denom);
  return dot(a.x, b.x) / denom;
}
#include "projection.hpp"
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
struct Semantics {
  Pool history, paragraph, prefix;
  deque<vector<string>> delayed;
  bool allSingle = true;
  vector<Embedding> sentences, paras;
  size_t start = 0;
  vector<double> within, adj, given, span;
  Mean all;
  Basis basis;
  void add(const Lexicon &l, const vector<string> &words) {
    Pool p;
    for (auto &w : words) {
      p.add(l, w);
      paragraph.add(l, w);
    }
    auto v = p.get();
    size_t i = sentences.size();
    if (i) {
      given.push_back(cosine(v, history.get()));
      for (size_t j = 0; j < i; j++) {
        double c = cosine(sentences[j], v);
        all.add(c);
        if (j + 1 == i)
          adj.push_back(c);
        if (j >= start)
          within.push_back(c);
      }
    }
    // At 300 sentences NILC replaces just the first column, retaining all
    // others.
    double score = 0;
    if (i < 300) {
      score = basis.project(v.x, true, v.single);
      if (i && allSingle && v.single)
        score = singleProjection(sentences, v);
      allSingle &= v.single;
    } else {
      if (i == 300) {
        basis.q.clear();
        for (size_t j = 1; j < i; j++)
          basis.project(sentences[j].x, true);
      } else {
        for (auto &w : delayed.front())
          prefix.add(l, w);
        delayed.pop_front();
      }
      auto rank = basis.q.size();
      basis.project(prefix.get().x, true);
      score = basis.project(v.x, false, v.single);
      basis.q.resize(rank);
      basis.project(v.x, true);
    }
    delayed.push_back(words);
    if (getenv("NILC_SPAN"))
      cerr << i << " " << score << " " << basis.q.size() << " " << v.single
           << "\n";
    if (i)
      span.push_back(score);
    for (auto &w : words)
      history.add(l, w);
    sentences.push_back(v);
  }
  void close() {
    paras.push_back(paragraph.get());
    paragraph = {};
    start = sentences.size();
  }
  void publish(Result &m) {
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
    m["lsa_all_mean"] = all.value();
    m["lsa_all_std"] = deviation(within);
  }
};
