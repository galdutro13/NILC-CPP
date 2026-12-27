#include "standard.hpp"
#include <random>
#include <unicode/uchar.h>
#include <unicode/utf8.h>
#define PCRE2_CODE_UNIT_WIDTH 8
#include <pcre2.h>
using namespace std;
#include "byte_set.hpp"
#include "markup.hpp"
#include "regex.hpp"

int main(int argc, char **argv) {
  // Binary framing also permits embedded newlines and zero bytes.
  if (argc == 2 && string_view(argv[1]) == "--pipe") {
    uint32_t n;
    while (cin.read(reinterpret_cast<char *>(&n), sizeof(n))) {
      string s(n, '\0');
      if (!cin.read(s.data(), n))
        return 2;
      auto stripped = Markup::strip(s);
      n = stripped.size();
      cout.write(reinterpret_cast<char *>(&n), sizeof(n));
      cout.write(stripped.data(), n);
    }
    return cin.eof() ? 0 : 3;
  }
  Regex r(R"((?s)<(title|subtitle|url)>.*?</\1>|\[\.\.\.\]|\(\)|•)");
  Regex left(R"([\p{L}\p{Nd}]\p{M}*\z)"), right(R"(\A[\p{L}\p{Nd}])");
  auto check = [&](const string &input) {
    auto a = Markup::strip(input);
    string b;
    size_t last = 0;
    auto keep = [&](size_t end) {
      auto chunk = string_view(input).substr(last, end - last);
      if (last && !chunk.empty() && !left.split(b).empty() &&
          !right.split(chunk).empty())
        b += ' ';
      b.append(chunk);
    };
    r.scan(input, [&](auto pos, int) {
      keep(pos[0]);
      last = pos[1];
    });
    keep(input.size());
    if (a != b) {
      cerr << quoted(input) << " => " << quoted(a) << " != " << quoted(b)
           << "\n";
      exit(1);
    }
  };
  for (auto s : {"[ONU] chegou.", "[12a] 5 < 6 e 7 > 3", "a<em>fim</em>",
                 "ação[...]fim", "a\u0301[...]()é", "12•3", "A［...］B",
                 "a•\nb", "a•.b", "a () b", "x<title>um\ndois</title>2",
                 "a<subtitle>t</subtitle><url>u</url>b", "<Title>x</Title>",
                 "<title>incompleto", "<title>A<title>B</title>C</title>"})
    check(s);
  for (auto s : {"<a>x</a>", "<a>b>1</a>2</a>b>", "<[>[]cc]", "<a>j</a>k</a>",
                 "<><//>", "<>z</>", "///<<<//>>", "[a\nç]", "<title>•</title>",
                 "<[>()[ab]", "<a>b></a>b></a>b>", "<//a><x></x>"})
    check(s);
  mt19937 gen(20261223);
  vector<string> parts = {
      "<title>", "</title>",     "[...]", "<",    ">",   "a",    "x",
      "/",       "</",           "<a>",   "</a>", "<x>", "</x>", "[",
      "]",       "()",           "•",     "ç",    "🍀",  "!",    "\n",
      " ",       string(1, '\0')};
  for (int i = 0; i < 90000; ++i) {
    string t;
    int n = gen() % 52;
    for (int j = 0; j < n; ++j)
      t += parts[gen() % parts.size()];
    check(t);
  }
  string text;
  for (size_t i = 0; i < 50000; ++i)
    text += "<a" + to_string(i) + ">m";
  if (Markup::strip(text) != text)
    return 4;
}
