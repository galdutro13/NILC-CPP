#pragma once
// Each list entry is an independent non-overlapping search in the original
// space-delimited text. A match consumes the space after its last word,
// so consecutive identical phrases cannot share that delimiter.
struct Conjunctions {
  using Id = uint32_t;
  struct Phrase {
    size_t id, group;
    vector<Id> tail;
  };
  unordered_map<string, Id> words;
  vector<vector<Phrase>> starters{1};
  size_t size = 0;
  Id intern(const string &w) {
    if (words.size() >= UINT32_MAX)
      throw length_error("conjunction lexicon");
    auto [it, inserted] = words.try_emplace(w, Id(words.size() + 1));
    if (inserted)
      starters.emplace_back();
    return it->second;
  }
  Id code(const string &w) const {
    auto it = words.find(w);
    return it == words.end() ? 0 : it->second;
  }
  void add(const string &expression, size_t group) {
    istringstream in(expression);
    string word;
    if (!(in >> word))
      return;
    if (word.starts_with("\xef\xbb\xbf"))
      word.erase(0, 3);
    if (word.empty() && !(in >> word))
      return;
    Id first = intern(word);
    Phrase p{size, group, {}};
    while (in >> word)
      p.tail.push_back(intern(word));
    for (const auto &item : starters[first])
      if (item.group == group && item.tail == p.tail)
        return;
    ++size;
    starters[first].push_back(move(p));
  }
  // A zero code cannot occur in a pattern. Only the code is needed
  // outside the sentence, avoiding a copy of every token in a document.
  array<double, 2> count(const vector<Id> &text) const {
    vector<size_t> next(size);
    array<double, 2> hits{};
    for (size_t i = 0; i < text.size(); i++) {
      if (!text[i])
        continue;
      for (const auto &p : starters[text[i]]) {
        if (next[p.id] > i || p.tail.size() >= text.size() - i)
          continue;
        if (equal(p.tail.begin(), p.tail.end(), text.begin() + i + 1)) {
          hits[p.group]++;
          next[p.id] = i + 2 + p.tail.size();
        }
      }
    }
    return hits;
  }
};
