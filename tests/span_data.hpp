#if defined(__AVX512F__)
#include <immintrin.h>
#endif
#pragma once
#include <random>
#include "standard.hpp"
#include "index.hpp"
#include "conditioning.hpp"
using namespace std;
namespace lexical = nilc::lexical;
using Vec = lexical::Vector;
#include "aggregate.hpp"
#include "pool.hpp"
#include "basis.hpp"
#include "householder.hpp"

struct Series {
  vector<Vec> raw;
  lexical::Index index;
  vector<uint32_t> words;
  vector<size_t> ends;
  vector<Embedding> v;
  Series(size_t n, int mode) : raw(n) {
    mt19937 gen(1430);
    normal_distribution<float> normal;
    index.vectors = raw;
    for (size_t i = 0; i < n; i++) {
      auto &x = raw[i];
      for (auto &d : x)
        d = normal(gen);
      if (mode == 1 && i && i % 3)
        x = raw[gen() % i];
      if (mode == 2 && i > 3) {
        if (i % 5 == 0)
          x = {};
        else if (i % 13 == 0)
          x.fill(.001);
        else if (i % 3 == 0)
          x = raw[i / 3];
      }
      if (mode == 3 && i > 1 && i % 5 == 0)
        for (int j = 0; j < 300; j++)
          x[j] = raw[i - 1][j] + raw[i - 2][j];
      if (mode == 4 && i == 1)
        for (int j = 0; j < 300; j++)
          x[j] = raw[0][j] + 2e-12 * x[j];
      if (mode == 5 && i > 0 && i % 4 == 0)
        x.fill(.001);
      // Rank 299, repeated singles and a varying prefix which completes
      // the basis. Promote norms as in the span-only stage.
      if (mode == 6 && i >= 300)
        x = raw[1];
      words.push_back(i);
      ends.push_back(i + 1);
      Embedding p;
      p.x = x;
      p.single = i % 3 == 1;
      p.measure();
      p.promoteForSpan();
      v.push_back(p);
    }
  }
  // Two-pass modified Gram-Schmidt. The first vector stays in the
  // original basis through target 300. The first prefix is nonempty.
  vector<double> original() {
    Basis b;
    vector<double> s;
    Pool prefix;
    for (size_t i = 0; i < v.size(); i++) {
      if (i == 301) {
        b.q.clear();
        for (size_t j = 1; j < i; j++)
          b.project(v[j].x, true);
      }
      size_t rank = b.q.size();
      if (i > 300 && rank < 300) {
        prefix.add(index, words[i - 301]);
        b.project(prefix.get().x, true);
      }
      bool temporary = b.q.size() > rank;
      auto value = b.project(v[i].x, !temporary);
      if (temporary) {
        b.q.resize(rank);
        b.project(v[i].x, true);
      }
      if (i)
        s.push_back(value);
    }
    return s;
  }
  bool run(vector<double> &s) {
    return Householder{}.run(v, index, words, ends, s);
  }
};
