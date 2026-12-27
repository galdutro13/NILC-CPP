#include <random>
#include "standard.hpp"
#include <unicode/utf8.h>
#define PCRE2_CODE_UNIT_WIDTH 8
#include <pcre2.h>
using namespace std;
#include "byte_set.hpp"
#include "regex.hpp"
#include "markup.hpp"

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
  Regex r(R"((?s)<(.*)>.*?</\1>|<.*?>|\[...\]|\(\)|•)");
  auto check = [&](const string &input) {
    auto a = Markup::strip(input), b = r.sub(input, "");
    if (a != b) {
      cerr << quoted(input) << " => " << quoted(a) << " != " << quoted(b)
           << "\n";
      exit(1);
    }
  };
  for (auto s : {"<a>x</a>", "<a>b>1</a>2</a>b>", "<[>[]cc]", "<a>j</a>k</a>",
                 "<><//>", "<>z</>", "///<<<//>>", "[a\nç]", "<title>•</title>",
                 "<[>()[ab]", "<a>b></a>b></a>b>", "<//a><x></x>"})
    check(s);
  mt19937 gen(20261223);
  vector<string> parts = {
      "<", ">", "a",  "x", "/", "</", "<a>", "</a>", "<x>", "</x>",
      "[", "]", "()", "•", "ç", "🍀", "!",   "\n",   " ",   string(1, '\0')};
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
  if (Markup::strip(text) != string(50000, 'm'))
    return 4;
}
