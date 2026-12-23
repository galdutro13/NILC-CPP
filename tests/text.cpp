#include <bits/stdc++.h>
#define PCRE2_CODE_UNIT_WIDTH 8
#include <pcre2.h>
using namespace std;
#include "regex.hpp"
#include "penn.hpp"
int main() {
  Penn tok;
  for (auto [pattern, replacement] : Penn::expected)
    tok.add(string(pattern), string(replacement));
  mt19937 gen(5673);
  auto test = [&](const string &s) {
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
  vector<string> chars = {
      "",      " ",     "a",    "A",  "É",      "ã",     "1",     ".",
      "...",   ";",     "@",    ":",  ",",      "0",     "!",     "?",
      "%",     ">",     ")",    "]",  "(",      "-",     "--",    "“",
      "£",     "«",     "—",    "'m", "cannot", "GimMe", "gonna", "GOTTA",
      "Wanna", "lemme", "'tis", "\t", "\r",     "\n",    "[",     "}",
      "#",     "/",     "🙂",   "٢",  "°",      "*",     "\u00a0"};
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
