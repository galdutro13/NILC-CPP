#include <random>
#include "standard.hpp"
using namespace std;
#include "conjunction.hpp"
int main() {
  Conjunctions c;
  vector<string> phrases = {"e",    "e e",           "e",    "se",
                            "se e", "a não ser que", "se e", "que se",
                            "se", "e"};
  c.add("\xef\xbb\xbf" "e", 0);
  c.add("se\te", 0);
  for (size_t i = 0; i < phrases.size(); i++)
    c.add(phrases[i], i % 2);
  mt19937 gen(17);
  vector<string> vocab = {"e", "se", "a", "não", "ser", "que", "e", "e", "é"};
  for (int n = 0; n < 501; n++) {
    vector<string> tokens;
    string text = "  ";
    for (int i = 0; i < n; i++) {
      tokens.push_back(vocab[gen() % vocab.size()]);
      text += tokens.back() + " ";
    }
    text += " ";
    array<double, 2> expected{};
    set<pair<size_t, string>> seen;
    for (size_t i = 0; i < phrases.size(); i++) {
      if (!seen.emplace(i % 2, phrases[i]).second)
        continue;
      string pattern = " " + phrases[i] + " ";
      for (auto j = text.find(pattern); j != string::npos;
           j = text.find(pattern, j + pattern.size()))
        expected[i % 2]++;
    }
    vector<uint32_t> codes;
    for (auto &token : tokens)
      codes.push_back(c.code(token));
    if (c.count(codes) != expected)
      return 1;
  }
}
