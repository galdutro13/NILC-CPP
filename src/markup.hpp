#pragma once
// The first alternative in Text captures the longest name, which may
// itself contain a '>'. Among matches with that length it removes up to
// the *first* matching close. Ordinary HTML parsing changes the result.
struct Markup {
  static constexpr auto special = [] {
    nilc::ByteSet t;
    for (auto c : string_view("[(<\xe2"))
      t.add(c);
    return t;
  }();
  struct Index {
    unordered_map<string_view, vector<size_t>> close;
    explicit Index(string_view s) {
      size_t right = 0;
      for (size_t j = s.find("</"); j != string_view::npos;
           j = s.find("</", j + 2)) {
        if (right < j + 2)
          right = s.find('>', j + 2);
        if (right == string_view::npos)
          break;
        // A greedy name may extend beyond this first '>', but its
        // shortest possible prefix must match through that byte.
        close[s.substr(j + 2, right - j - 1)].push_back(j);
      }
    }
    size_t match(string_view s, size_t i, size_t end) const {
      auto key = s.substr(i + 1, end - i);
      auto it = close.find(key);
      if (it == close.end())
        return end + 1;
      auto &positions = it->second;
      size_t best = 0, after = end + 1;
      for (auto it = lower_bound(positions.begin(), positions.end(), end + 1);
           it != positions.end(); ++it) {
        size_t j = *it;
        auto upper = min(j - i - 1, s.size() - j - 2);
        if (upper <= best) {
          if (s.size() - j - 2 <= best)
            break;
          continue;
        }
        if (!best) {
          best = key.size();
          after = j + 2 + best;
        }
        for (size_t k = key.size(); k < upper && s[i + 1 + k] == s[j + 2 + k];
             ++k)
          if (s[i + 1 + k] == '>' && k + 1 > best) {
            best = k + 1;
            after = j + 2 + best;
          }
      }
      return after;
    }
  };
  static string strip(string_view s) {
    optional<Index> index;
    string result;
    size_t prev = 0;
    bool noMore = false;
    special.each(s, [&](size_t i) {
      if (i < prev)
        return;
      auto rest = s.substr(i);
      size_t after = i + 1;
      switch (s[i]) {
      case '[':
        for (int k = 0; k < 3; ++k) {
          if (after >= s.size())
            return;
          U8_FWD_1_UNSAFE(s.data(), after);
        }
        if (after >= s.size() || s[after] != ']')
          return;
        ++after;
        break;
      case '(':
        if (!rest.starts_with("()"))
          return;
        ++after;
        break;
      case '<': {
        if (noMore)
          return;
        auto end = s.find('>', after);
        if (end == string_view::npos) {
          noMore = true;
          return;
        }
        if (!index)
          index.emplace(s);
        after = index->match(s, i, end);
        break;
      }
      default:
        if (!rest.starts_with("•"))
          return;
        after = i + 3;
      }
      if (!prev)
        result.reserve(s.size());
      result.append(s, prev, i - prev);
      prev = after;
    });
    result.append(s, prev);
    return result;
  }
};
