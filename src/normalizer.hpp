#pragma once
// Compile independent Unicode substitutions into a single pass. The final
// rule is deliberately kept separate: earlier deletions can bring its two
// characters together, e.g. U+00C2, U+FEFF, U+00A0.
struct Normalizer {
  vector<pair<string, string>> rules;
  array<uint16_t, 65536> action{};
  bool compiled = false, verify = getenv("NILC_VERIFY_TEXT");
  static void replace(string &s, const pair<string, string> &rule) {
    const auto &[a, b] = rule;
    size_t i = 0;
    while ((i = s.find(a, i)) != string::npos) {
      s.replace(i, a.size(), b);
      i += b.size();
    }
  }
  void build() {
    if (rules.empty() || rules.size() > UINT16_MAX)
      return;
    for (auto &[a, b] : rules)
      if (a.empty())
        throw invalid_argument("empty replacement");
    for (size_t i = 0; i + 1 < rules.size(); i++) {
      auto &source = rules[i].first;
      int pos = 0;
      UChar32 c;
      U8_NEXT(source.data(), pos, int(source.size()), c);
      if (c < 0 || c >= int(action.size()))
        return;
      string first = source.substr(0, pos);
      bool pair = source.size() != first.size();
      if (pair && source != first + first)
        return;
      if (action[c] && source != rules[action[c] - 1].first)
        return;
      // No replacement can create a match for a later rule. In
      // particular do not move a two-character rule across a deletion.
      for (size_t j = 0; j < i; j++)
        if (rules[j].second.contains(first) ||
            (pair && rules[j].second.empty()))
          return;
      if (!action[c])
        action[c] = i + 1;
    }
    compiled = true;
  }
  string reference(string s) const {
    for (auto &rule : rules)
      replace(s, rule);
    return s;
  }
  string apply(const string &s) const {
    if (!compiled || s.size() > INT_MAX)
      return reference(s);
    string result;
    result.reserve(s.size());
    size_t pos = 0, prev = 0;
    while (pos < s.size()) {
      auto begin = pos;
      UChar32 c;
      U8_NEXT_UNSAFE(s.data(), pos, c);
      if (c >= int(action.size()) || !action[c])
        continue;
      auto &[a, b] = rules[action[c] - 1];
      if (a.size() > pos - begin && s.compare(begin, a.size(), a))
        continue;
      result.append(s, prev, begin - prev);
      result += b;
      prev = pos = begin + a.size();
    }
    result.append(s, prev);
    replace(result, rules.back());
    if (verify && result != reference(s))
      throw logic_error("replacement differential failed");
    return result;
  }
};
