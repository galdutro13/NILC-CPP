#pragma once
#include "embedding.hpp"
struct Pool {
  Vec sum{};
  array<float, 300> small{};
  size_t n = 0;
  bool promoted = false;
  void add(const lexical::Index &lex, uint32_t pos) {
    ++n;
    if (pos == UINT32_MAX) {
      promoted = true;
      for (auto &x : sum)
        x += .001;
    } else {
      auto include = [&](const auto &v) {
        for (int j = 0; j < 300; j++)
          sum[j] += v[j];
        if (!promoted)
          for (int j = 0; j < 300; j++)
            small[j] += float(v[j]);
      };
      if (lex.compact)
        include(lex.compact[pos]);
      else
        include(lex.vectors[pos]);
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
