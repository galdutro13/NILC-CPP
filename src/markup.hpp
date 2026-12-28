#pragma once
// The public input is plain text. Only the three paired metadata fields
// and the literal editorial markers have special meaning.
struct Markup {
  static constexpr auto special = [] {
    nilc::ByteSet t;
    for (auto c : string_view("[(<\xe2"))
      t.add(c);
    return t;
  }();

  static bool separates(string_view left, string_view right) {
    if (left.empty() || right.empty())
      return false;
    UChar32 c;
    size_t i = 0;
    U8_NEXT_UNSAFE(right.data(), i, c);
    if (!u_isalnum(c))
      return false;
    i = left.size();
    do {
      U8_PREV_UNSAFE(left.data(), i, c);
      if (!(U_GET_GC_MASK(c) & U_GC_M_MASK))
        return u_isalnum(c);
    } while (i);
    return false;
  }

  static string strip(string_view s) {
    string result;
    // After the last missing close, further openings cannot match either.
    static constexpr string_view open[] = {"<title>", "<subtitle>", "<url>"};
    static constexpr string_view close[] = {"</title>", "</subtitle>",
                                            "</url>"};
    bool exhausted[3]{};
    size_t prev = 0;
    auto keep = [&](size_t end) {
      auto part = s.substr(prev, end - prev);
      if (prev && separates(result, part))
        result += ' ';
      result.append(part);
    };
    special.each(s, [&](size_t i) {
      if (i < prev)
        return;
      auto rest = s.substr(i);
      size_t length = 0;
      if (s[i] == '<') {
        for (size_t j = 0; j < size(open); ++j) {
          if (exhausted[j] || !rest.starts_with(open[j]))
            continue;
          auto end = rest.find(close[j], open[j].size());
          if (end == string_view::npos) {
            exhausted[j] = true;
            return;
          }
          length = end + close[j].size();
          break;
        }
      } else if (rest.starts_with("[...]"))
        length = 5;
      else if (rest.starts_with("()"))
        length = 2;
      else if (rest.starts_with("•"))
        length = 3;
      if (length) {
        if (!prev)
          result.reserve(s.size());
        keep(i);
        prev = i + length;
      }
    });
    keep(s.size());
    return result;
  }
};
