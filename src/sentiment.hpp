#pragma once
// One anchored UTF-8 trie traversal. Only a literal ending at the final
// byte or a wildcard followed exclusively by letters licenses a category.
struct Sentiment {
  struct Node {
    uint8_t literal = 0, prefix = 0;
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
    for (size_t p = 0; p < trie.size(); ++p) {
      nodes[p] = trie[p].match;
      for (auto [ch, child] : trie[p].child)
        table[p * width + symbol[static_cast<unsigned char>(ch)]] = child;
    }
  }
  static bool letters(string_view tail) {
    for (size_t i = 0; i < tail.size();) {
      UChar32 cp;
      U8_NEXT_UNSAFE(tail.data(), i, cp);
      if (!u_isalpha(cp))
        return false;
    }
    return true;
  }
  void count(string_view word, double *scores) const {
    uint32_t p = 0;
    uint8_t seen = 0;
    for (size_t i = 0; i < word.size(); ++i) {
      p = table[p * width + symbol[static_cast<unsigned char>(word[i])]];
      if (!p)
        break;
      auto node = nodes[p];
      if (i + 1 == word.size())
        seen |= node.literal;
      if ((node.prefix & ~seen) && letters(word.substr(i + 1)))
        seen |= node.prefix;
      if (seen == 3)
        break;
    }
    scores[0] = seen & 1;
    scores[1] = (seen >> 1) & 1;
  }
};
