#include <bits/stdc++.h>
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
int main() {
  Penn tok;
  for (auto [pattern, replacement] : Penn::expected)
    tok.add(string(pattern), string(replacement));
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
  for (auto &x : chars)
    for (auto &y : chars)
      for (auto &z : chars)
        test(x + y + z);
  for (int j = 0; j < 50000; j++) {
    string s;
    auto n = gen() % 80;
    for (size_t i = 0; i < n; i++) {
      auto c = gen() % (j % 2 ? chars.size() : 24);
      s += chars[c];
    }
    test(s);
  }
  // An arbitrary change to the exported rules must disable specialization.
  tok.add("x", "y");
  vector<string> out;
  tok.append("x", out);
  if (out != vector<string>{"y"})
    return 2;
}
