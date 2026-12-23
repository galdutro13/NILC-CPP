#pragma once
// Aho-Corasick on the UTF-8 bytes. Its output chain includes every
// matching suffix; the original evaluates each regex independently.
struct Sentiment {
  struct Node {
    uint32_t output = 0, shorter = 0, length = 0;
    int count[2][2]{};
  };
  array<uint32_t, 256> symbol{};
  size_t width = 1;
  vector<Node> nodes;
  vector<uint32_t> table;
  template <class Trie> void build(const Trie &trie) {
    for (const auto &node : trie)
      for (auto [ch, to] : node.child) {
        auto &s = symbol[static_cast<unsigned char>(ch)];
        if (!s)
          s = width++;
      }
    nodes.resize(trie.size());
    table.resize(nodes.size() * width);
    vector<uint32_t> failure(nodes.size());
    vector<uint32_t> order{0};
    order.reserve(nodes.size());
    for (size_t i = 0; i < order.size(); i++) {
      uint32_t p = order[i];
      auto &node = nodes[p];
      node.output = node.shorter = nodes[failure[p]].output;
      for (int k = 0; k < 2; k++)
        for (int z = 0; z < 2; z++) {
          node.count[k][z] = trie[p].count[k][z];
          if (node.count[k][z])
            node.output = p;
        }
      auto row = table.data() + p * width;
      if (p)
        copy_n(table.data() + failure[p] * width, width, row);
      for (auto [ch, child] : trie[p].child) {
        auto index = symbol[static_cast<unsigned char>(ch)];
        nodes[child].length = node.length + 1;
        failure[child] = p ? row[index] : 0;
        row[index] = child;
        order.push_back(child);
      }
    }
  }
  void count(string_view word, double *scores) const {
    struct Match {
      uint32_t key;
      size_t end;
    };
    array<Match, 8> small;
    size_t used = 0;
    unordered_map<uint32_t, size_t> overflow;
    auto cursor = [&](uint32_t key) -> size_t & {
      for (size_t i = 0; i < used; i++)
        if (small[i].key == key)
          return small[i].end;
      if (used < small.size()) {
        small[used] = {key, 0};
        return small[used++].end;
      }
      return overflow[key];
    };
    uint32_t p = 0;
    for (size_t i = 0; i < word.size();) {
      p = table[p * width + symbol[static_cast<unsigned char>(word[i++])]];
      for (auto k = nodes[p].output; k; k = nodes[k].shorter) {
        auto &node = nodes[k];
        for (int wild = 0; wild < 2; wild++) {
          if (!(node.count[0][wild] + node.count[1][wild]))
            continue;
          auto &next = cursor(2 * k + wild);
          if (i - node.length < next)
            continue;
          next = i;
          if (wild)
            while (next < word.size() && isalpha((unsigned char)word[next]))
              next++;
          for (int j = 0; j < 2; j++)
            scores[j] += node.count[j][wild];
        }
      }
    }
  }
};
