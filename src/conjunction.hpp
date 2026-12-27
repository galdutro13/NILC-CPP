#pragma once
// Each distinct expression may start at each word of a sentence, including
// adjacent repetitions and overlaps with an earlier occurrence.
struct Conjunctions {
  using Id = uint32_t;
  struct Phrase {
    size_t group;
    vector<Id> tail;
  };
  unordered_map<string, Id> words;
  vector<vector<Phrase>> starters{1};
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
    Phrase p{group, {}};
    while (in >> word)
      p.tail.push_back(intern(word));
    for (const auto &item : starters[first])
      if (item.group == group && item.tail == p.tail)
        return;
    starters[first].push_back(std::move(p));
  }
  // Zero denotes a word absent from both inventories.
  array<double, 2> count(const vector<Id> &text) const {
    array<double, 2> hits{};
    for (size_t i = 0; i < text.size(); i++) {
      if (!text[i])
        continue;
      for (const auto &p : starters[text[i]]) {
        if (p.tail.size() >= text.size() - i)
          continue;
        if (equal(p.tail.begin(), p.tail.end(), text.begin() + i + 1))
          hits[p.group]++;
      }
    }
    return hits;
  }
};
