#pragma once
// Each list entry is an independent non-overlapping search in the original
// space-delimited text. A match consumes the space after its last word,
// so consecutive identical phrases cannot share that delimiter.
struct Conjunctions {
  struct Phrase {
    size_t id, group;
    vector<string> tail;
  };
  unordered_map<string, vector<Phrase>> starters;
  size_t size = 0;
  void add(const string &expression, size_t group) {
    istringstream in(expression);
    string word;
    if (!(in >> word))
      throw invalid_argument("empty conjunction");
    auto &p = starters[word].emplace_back(Phrase{size++, group, {}});
    while (in >> word)
      p.tail.push_back(word);
  }
  array<double, 2> count(const vector<string> &words) const {
    vector<size_t> next(size);
    array<double, 2> hits{};
    for (size_t i = 0; i < words.size(); i++) {
      auto it = starters.find(words[i]);
      if (it == starters.end())
        continue;
      for (const auto &p : it->second) {
        if (next[p.id] > i || p.tail.size() >= words.size() - i)
          continue;
        if (equal(p.tail.begin(), p.tail.end(), words.begin() + i + 1)) {
          hits[p.group]++;
          next[p.id] = i + 2 + p.tail.size();
        }
      }
    }
    return hits;
  }
};
