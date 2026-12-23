#include "byte_set.hpp"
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
    while (pos < s.size()) {
      if (string_view("])}> '").contains(s[pos]))
        ++pos;
      else if (s.substr(pos).starts_with("»"))
        pos += 2;
      else if (s.substr(pos).starts_with("”") || s.substr(pos).starts_with("’"))
        pos += 3;
      else
        break;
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
  static constexpr auto interesting = [] {
    nilc::ByteSet t;
    for (auto c : string_view(" \t\n\r\v\f;@#$%&?!*[](){}<>-,:.\x27\x22\x60"
                              "cCgGlLwW"))
      t.add(c);
    t.add(0xc2);
    // Continuation bytes and the remaining Latin-1 letters cannot
    // change the class of a token. Consult other leading bytes below.
    for (int c = 0xc4; c < 256; ++c)
      t.add(c);
    return t;
  }();
  static bool scan(string_view s, vector<string> &out) {
    size_t start = 0;
    bool ok = interesting.visit(s, [&](size_t i) {
      if (i < start)
        return true;
      size_t last = i + 1;
      unsigned char c = s[i];
      bool emit = true;
      bool opener = false;
      switch (c) {
      case ' ':
      case '\t':
      case '\r':
      case '\n':
      case '\v':
      case '\f':
        emit = false;
        break;
      case 34:
      case 39:
        // Normalized double quotes isolated by spaces select rule 1
        // or 3. Unpaired cases must go through all contraction rules.
        if ((i && s[i - 1] != ' ') || (last < s.size() && s[last] != ' '))
          return false;
        opener = c == 34;
        break;
      case 96:
        if (last == s.size() || s[last] != 96 || (i && s[i - 1] != ' ') ||
            (last + 1 < s.size() && s[last + 1] != ' '))
          return false;
        ++last;
        break;
      case 0xc2:
        if (s[last] == '\x85' || s[last] == '\xa0')
          return false;
        if (s[last] != '\xab' && s[last] != '\xbb')
          return true;
        ++last;
        break;
      case 0xe2: {
        if (s[last] != '\x80')
          return false;
        unsigned char d = s[last + 1];
        if (!((d >= 0x92 && d <= 0x95) || d == 0x98 || d == 0x99 || d == 0x9c ||
              d == 0x9d || d == 0x9e))
          return false;
        last += 2;
        break;
      }
      case 'c':
      case 'C':
      case 'g':
      case 'G':
      case 'l':
      case 'L':
      case 'w':
      case 'W':
        return !contraction(s.substr(i));
      case '-':
        if (last == s.size() || s[last] != '-')
          return true;
        ++last;
        break;
      case ':':
      case ',':
        // Rule 6 consumes the next character as part of the match.
        if (last < s.size()) {
          if (s[last] == ',' || s[last] == ':' ||
              static_cast<unsigned char>(s[last]) >= 0xc4)
            return false;
          if (s[last] >= '0' && s[last] <= '9')
            return true;
        }
        break;
      case '.':
        while (last < s.size() && s[last] == '.')
          ++last;
        if (last == i + 1 && !terminal(s, last))
          return true;
        break;
      default:
        if (c >= 128)
          return false;
      }
      if (i > start)
        out.emplace_back(s.substr(start, i - start));
      if (opener)
        out.emplace_back("`"
                         "`");
      else if (emit)
        out.emplace_back(s.substr(i, last - i));
      start = last;
      return true;
    });
    if (ok && start < s.size())
      out.emplace_back(s.substr(start));
    return ok;
  }
  void append(string_view s, vector<string> &out) const {
    auto n = out.size();
    if (!n && s.size() >= 15)
      out.reserve(min(size_t(256), s.size() / 5));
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
