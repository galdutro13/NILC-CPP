#pragma once
// The scanner below specializes these exported Penn Treebank rules only.
// On any change in spelling, order, flags or substitution use PCRE2.
struct Penn {
  static constexpr pair<string_view, string_view> expected[] = {
      {"([«“‘„]|[`]+)", " $1 "},
      {"^\\\"", "``"},
      {"(``)", " $1 "},
      {"([ \\(\\[{<])(\\\"|\\'{2})", "$1 `` "},
      {"(?i)(?i)(\\')(?!re|ve|ll|m|t|s|d|n)(\\w)\\b", "$1 $2"},
      {"([^\\.])(\\.)([\\]\\)}>\"\\'»”’ ]*)\\s*$", "$1 $2 $3 "},
      {"([:,])([^\\d])", " $1 $2"},
      {"([:,])$", " $1 "},
      {"\\.{2,}", " $0 "},
      {"[;@#$%&]", " $0 "},
      {"[‒-―]", " $0 "},
      {"([^\\.])(\\.)([\\]\\)}>\"\\']*)\\s*$", "$1 $2$3 "},
      {"[?!]", " $0 "},
      {"([^'])' ", "$1 ' "},
      {"[*]", " $0 "},
      {"[\\]\\[\\(\\)\\{\\}\\<\\>]", " $0 "},
      {"--", " -- "},
      {"", ""},
      {"([»”’])", " $1 "},
      {"''", " '' "},
      {"\"", " '' "},
      {"\\s+", " "},
      {"([^' ])('[sS]|'[mM]|'[dD]|') ", "$1 $2 "},
      {"([^' ])('ll|'LL|'re|'RE|'ve|'VE|n't|N'T) ", "$1 $2 "},
      {"(?i)(?i)\\b(can)(?#X)(not)\\b", " $1 $2 "},
      {"(?i)(?i)\\b(d)(?#X)('ye)\\b", " $1 $2 "},
      {"(?i)(?i)\\b(gim)(?#X)(me)\\b", " $1 $2 "},
      {"(?i)(?i)\\b(gon)(?#X)(na)\\b", " $1 $2 "},
      {"(?i)(?i)\\b(got)(?#X)(ta)\\b", " $1 $2 "},
      {"(?i)(?i)\\b(lem)(?#X)(me)\\b", " $1 $2 "},
      {"(?i)(?i)\\b(more)(?#X)('n)\\b", " $1 $2 "},
      {"(?i)(?i)\\b(wan)(?#X)(na)(?=\\s)", " $1 $2 "},
      {"(?i)(?i) ('t)(?#X)(is)\\b", " $1 $2 "},
      {"(?i)(?i) ('t)(?#X)(was)\\b", " $1 $2 "},
  };
  vector<pair<Regex, string>> rules;
  bool pinned = true, verify = getenv("NILC_VERIFY_TEXT");
  void add(const string &pattern, const string &replacement) {
    auto i = rules.size();
    if (i >= size(expected) || pattern != expected[i].first ||
        replacement != expected[i].second)
      pinned = false;
    rules.emplace_back(Regex(pattern.empty() ? "(?!)" : pattern), replacement);
  }
  void reference(string s, vector<string> &out) const {
    int i = 0;
    for (auto &[r, to] : rules) {
      if (i++ == 17)
        s = " " + s + " ";
      else
        s = r.sub(s, to);
    }
    static const Regex space(R"(\S+)");
    space.scan(s, [&](auto o, int) { out.emplace_back(s, o[0], o[1] - o[0]); });
  }
  static bool terminal(string_view s, size_t pos) {
    for (; pos < s.size() && string_view("])}> ").contains(s[pos]); pos++) {
    }
    for (; pos < s.size() && string_view(" \t\n\v\f\r").contains(s[pos]);
         pos++) {
    }
    return pos == s.size();
  }
  static bool contraction(string_view s) {
    if (s.size() < 5)
      return false;
    auto starts = [&](string_view word) {
      if (s.size() < word.size())
        return false;
      for (size_t i = 1; i < word.size(); i++)
        if ((s[i] | 32) != word[i])
          return false;
      return true;
    };
    switch (s[0] | 32) {
    case 'c':
      return starts("cannot");
    case 'g':
      return starts("gimme") || starts("gonna") || starts("gotta");
    case 'l':
      return starts("lemme");
    case 'w':
      return starts("wanna");
    default:
      return false;
    }
  }
  // Cases requiring the quote/contraction rules and non-Latin-1
  // segments are intentionally delegated in their entirety.
  static bool scan(string_view s, vector<string> &out) {
    size_t start = 0;
    for (size_t i = 0; i < s.size();) {
      unsigned char c = s[i];
      size_t last = i + 1;
      bool emit = true;
      switch (c) {
      case '\'':
      case '"':
      case 96:
        return false;
      case 0xc2: {
        unsigned char y = s[last];
        if (y == 0xab || y == 0xbb || y == 0x85 || y == 0xa0)
          return false;
        i += 2;
        continue;
      }
      case 0xc3:
        i += 2;
        continue;
      case ' ':
      case '\t':
      case '\v':
      case '\r':
      case '\f':
      case '\n':
        emit = false;
        break;
      case ';':
      case '@':
      case '#':
      case '$':
      case '%':
      case '&':
      case '?':
      case '!':
      case '*':
      case '[':
      case ']':
      case '(':
      case ')':
      case '{':
      case '}':
      case '<':
      case '>':
        break;
      case '-':
        if (last == s.size() || s[last] != '-') {
          i++;
          continue;
        }
        last++;
        break;
      case ',':
      case ':':
        // Consecutive separators can be consumed as the second
        // capture of rule 6. Do not split those independently.
        if (last < s.size()) {
          if (s[last] == ',' || s[last] == ':')
            return false;
          if (s[last] >= '0' && s[last] <= '9') {
            i++;
            continue;
          }
        }
        break;
      case '.':
        while (last < s.size() && s[last] == '.')
          last++;
        if (last == i + 1 && !terminal(s, last)) {
          i++;
          continue;
        }
        break;
      default:
        if (c >= 128 || contraction(s.substr(i)))
          return false;
        i++;
        continue;
      }
      if (i > start)
        out.emplace_back(s.substr(start, i - start));
      if (emit)
        out.emplace_back(s.substr(i, last - i));
      i = start = last;
    }
    if (start < s.size())
      out.emplace_back(s.substr(start));
    return true;
  }
  void append(string_view s, vector<string> &out) const {
    auto n = out.size();
    if (!pinned || rules.size() != size(expected) || !scan(s, out)) {
      out.resize(n);
      reference(string(s), out);
    } else if (verify) {
      vector<string> expected;
      reference(string(s), expected);
      if (!equal(out.begin() + n, out.end(), expected.begin(), expected.end()))
        throw logic_error("tokenizer differential failed");
    }
  }
};
