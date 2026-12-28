#include <random>
#include "standard.hpp"
#define PCRE2_CODE_UNIT_WIDTH 8
#include <pcre2.h>
#include <unicode/utf8.h>
using namespace std;
#include "regex.hpp"
#include "penn.hpp"
#include "normalizer.hpp"
#include <unicode/uchar.h>
#include <unicode/unistr.h>
#include "clean.hpp"
#include "byte_set.hpp"
#include "punctuation.hpp"
int main() {
  for (auto [input, wanted] :
       vector<pair<string, vector<string>>>{{"1.234.567,89", {}},
                                            {"١.٢,٣", {}},
                                            {"3...4, 1", {"...", ","}},
                                            {"2020, fim.", {",", "."}},
                                            {"- -", {"-", "-"}},
                                            {"- Oi - disse.", {"-", "-", "."}},
                                            {"em–casa—sim", {"–", "—"}},
                                            {"guarda-chuva", {}},
                                            {"a\u180e-\u180eb", {}},
                                            {"a\u1680-\u2000b", {"-"}},
                                            {"a\t-\n-b", {"-", "-"}}}) {
    vector<string> found;
    Punctuation::scan(input, [&](string_view x) { found.emplace_back(x); });
    if (found != wanted || Punctuation::pattern().split(input) != wanted) {
      cerr << "unexpected punctuation for " << input << "\n";
      return 10;
    }
  }
  Penn tok;
  for (auto [pattern, replacement] : Penn::expected)
    tok.add(string(pattern), string(replacement));
  for (const string s : {"casa\u180eescola", "\u180ecasa", "casa\u180e",
                         "a\u180e\u2060\u180eb", "a\u180e\u180eb"}) {
    vector<string> fast, reference, wanted{s};
    tok.append(s, fast);
    tok.reference(s, reference);
    if (fast != wanted || reference != wanted)
      return 11;
  }
  if (Regex(R"(\\s\\S)").split(R"(\s\S)") != vector<string>{R"(\s\S)"})
    return 12;
  if (Regex(R"([|\S]+)").split("|\u180e |") != vector<string>{"|\u180e", "|"})
    return 13;
  if (Regex(R"(\Q[\s]\S\E\s)").split(R"([\s]\S )") !=
      vector<string>{R"([\s]\S )"})
    return 14;
  mt19937 gen(5673);
  Normalizer norm;
  norm.rules = {{"“", " “ "}, {"``", " `` "}, {"´´", " ´´ "}, {"ü", "u"},
                {"ø", "o"},   {"α", "a"},     {"α", "a"},     {"ˆ", ""},
                {"ø", "o"},   {"\ufeff", ""}, {"Â\u00a0", ""}};
  norm.build();
  if (!norm.compiled)
    return 3;
  Normalizer dependent;
  dependent.rules = {{"a", "b"}, {"b", "c"}, {"c", "dd"}};
  dependent.build();
  if (dependent.compiled || dependent.apply("abc") != "dddddd")
    return 4;
  auto test = [&](const string &s) {
    Punctuation p(s, true);
    if (!s.contains('\n') && Clean::apply(s) != Clean::reference(s)) {
      cerr << "KenLM clean " << quoted(s) << "\n";
      exit(6);
    }
    if (norm.apply(s) != norm.reference(s))
      exit(5);
    vector<string> out{"x"}, reference = out;
    tok.append(s, out);
    tok.reference(s, reference);
    if (out != reference) {
      cerr << "input " << quoted(s) << "\n";
      for (auto &t : out)
        cerr << quoted(t) << " ";
      cerr << "\n";
      for (auto &t : reference)
        cerr << quoted(t) << " ";
      cerr << "\n";
      exit(1);
    }
  };
  for (int i = 0; i < 256; i++) {
    string t;
    icu::UnicodeString(i).toUTF8String(t);
    test(t + "a" + t + "1,2" + t);
  }
  vector<string> chars = {
      "",      " ",     "a",    "A",  "É",      "ã",     "1",     ".",
      "...",   ";",     "@",    ":",  ",",      "0",     "!",     "?",
      "%",     ">",     ")",    "]",  "(",      "-",     "--",    "“",
      "£",     "«",     "—",    "'m", "cannot", "GimMe", "gonna", "GOTTA",
      "Wanna", "lemme", "'tis", "\t", "\r",     "\n",    "[",     "}",
      "#",     "/",     "🙂",   "٢",  "°",      "*",     "\u00a0"};
  for (string s : {"Â\ufeff\u00a0", "Âˆ\u00a0", "```´´´üααø”“", "Â", "ø", "α",
                   "ˆ", "´", "`"})
    chars.push_back(s);
  for (string s : {"\"", "''", "'", "»", "”", "‘", "’", "„", "–", "‒", "―", "ß",
                   "ç", "ı", "․․", "——"})
    chars.push_back(s);
  for (auto &x : chars)
    for (auto &y : chars)
      for (auto &z : chars)
        test(x + y + z);
  for (int j = 0; j < 100000; j++) {
    string s;
    auto n = gen() % 80;
    for (size_t i = 0; i < n; i++) {
      auto c = gen() % (j % 2 ? chars.size() : 24);
      s += chars[c];
    }
    test(s);
  }
  Regex whitespace(R"([\s\x1c-\x1f])"), positive(R"(\s)"), negative(R"(\S)");
  for (UChar32 c = 0; c <= 0x10ffff; ++c) {
    if (c >= 0xd800 && c <= 0xdfff)
      continue;
    char text[4];
    int n = 0;
    U8_APPEND_UNSAFE(text, n, c);
    auto matches = [&](const Regex &r) {
      bool found = false;
      r.scan(string_view(text, n), [&](auto, int) { found = true; });
      return found;
    };
    // Python adds four information separators. Segmentation maps them
    // before regular expression matching, punctuation sees the raw input.
    const bool unicode = u_isUWhiteSpace(c);
    const bool python = unicode || (c >= 0x1c && c <= 0x1f);
    if (matches(positive) != unicode || matches(negative) == unicode ||
        matches(whitespace) != python || Punctuation::space(c) != python)
      return 9;
  }
  vector<string> ws = {" ",      "\t",     "\n",     "\r",     "\f",
                       "\v",     "\u00a0", "\u1680", "\u180e", "\u2000",
                       "\u2028", "\u2029", "\u202f", "\u205f", "\u3000",
                       "\ufeff", "\u001c", "\u0085"};
  unordered_map<uint32_t, string> seen;
  string t;
  for (auto &w : ws)
    for (auto &v : ws)
      t += w + "-" + v + "-–.,.?!:)—...(-" + v + "--" + w + "........";
  Punctuation p(t, true);
  auto matches = Punctuation::pattern().split(t);
  for (size_t i = 0; i < p.ids.size(); ++i) {
    if (p.ids[i] >= p.vocabulary() ||
        seen.try_emplace(p.ids[i], matches[i]).first->second != matches[i])
      return 7;
  }
  mt19937 rng(2718);
  for (int j = 0; j < 300; ++j) {
    nilc::ByteSet bs;
    for (int i = 0; i < 127; ++i)
      bs.add(rng() & 255);
    string bytes;
    for (int i = 0; i < 512 + j; ++i)
      bytes.push_back(char(rng()));
    vector<size_t> actual, expected;
    bs.each(bytes, [&](size_t i) { actual.push_back(i); });
    for (size_t i = 0; i < bytes.size(); ++i)
      if (bs.contains(bytes[i]))
        expected.push_back(i);
    if (actual != expected)
      return 8;
  }
  // An arbitrary change to the exported rules must disable specialization.
  tok.add("x", "y");
  vector<string> out;
  tok.append("x", out);
  if (out != vector<string>{"y"})
    return 2;
}
