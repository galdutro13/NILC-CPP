#pragma once
#include "sentiment.hpp"
using Vec = array<double, 300>;
struct Language {
  lexical::Index index;
  unordered_map<string, int> refs[3];
  unordered_map<string, int> paired;
  static constexpr array<string_view, 4> articles = {"o", "a", "os", "as"};
  vector<pair<string, int>> suffix;
  unordered_map<int, int> letters;
  vector<string> table;
  struct Node {
    unordered_map<char, int> child;
    Sentiment::Node match;
  };
  vector<Node> trie{1};
  Sentiment automaton;
  bool verifyRules = getenv("NILC_VERIFY_RULES");
  uint8_t ceci[256][256]{};
  void prepareCeci() {
    for (unsigned x = 0; x < 256; x++)
      for (unsigned y = 0; y < 256; y++) {
        int a = u_tolower(x), b = u_tolower(y);
        int op = !u_isalpha(a)   ? 2
                 : !u_isalpha(b) ? 3
                 : letters.contains(a) && letters.contains(b)
                     ? table.at(letters.at(a)).at(letters.at(b))
                     : 0;
        bool consonant =
            u32string_view(U"aáãâeéêiíoóôõuúü").find(a) == string::npos;
        ceci[x][y] = op + 8 * consonant;
      }
  }
  static int category(const string &g) {
    static const vector<string> keys = {"ms", "fs", "mp", "fp", "as", "ap"};
    return ranges::find(keys, g) - keys.begin();
  }
  void linguistic(string dir, J patterns) {
    unique_ptr<json_object, decltype(&json_object_put)> doc(
        json_object_from_file((dir + "/rules.json").c_str()), json_object_put);
    auto a = at(doc.get(), "table");
    for (size_t i = 0; i < json_object_array_length(a); i++) {
      auto u = icu::UnicodeString::fromUTF8(str(item(a, i)));
      if (!i)
        for (int j = 0; j < u.length(); j++)
          letters[u[j]] = j;
      string row;
      for (int j = 0; j < u.length(); j++)
        row += u[j] < '0' || u[j] > '4' ? 0 : u[j] - '0';
      table.push_back(row);
    }
    for (int i = 0; i < 3; i++) {
      json_object_object_foreach(item(at(doc.get(), "refs"), i), k, v) {
        string s = k;
        s = s.substr(1, s.size() - 2);
        auto code = str(v);
        // Legacy codes were reversed and "sm" denoted two different
        // inventories. Resolve by spelling, never by a global substitution.
        if (i == 1) {
          if (s == "naquilo" && code == "sm")
            code = "ms";
          if (s == "tal" && code == "sm")
            code = "as";
          if (s == "tais" && code == "sp")
            code = "ap";
        }
        int id = category(code);
        if (id >= 6)
          throw runtime_error("unknown agreement category in rules.json");
        if (auto sep = s.find(' '); i == 1 && sep != string::npos) {
          // The second word encodes the gender and number of the article.
          if (id >= 4 || s.substr(0, sep) != articles[id] ||
              !paired.emplace(s.substr(sep + 1), id).second)
            throw runtime_error("invalid demonstrative pair in rules.json");
        } else if (s.starts_with(".*"))
          suffix.emplace_back(s.substr(2), id);
        else
          refs[i][s] = id;
      }
    }
    for (int i = 0; i < 2; i++) {
      J list = at(patterns, i ? "negative" : "positive");
      for (size_t j = 0; j < json_object_array_length(list); j++) {
        string pattern = str(item(list, j));
        bool wild = false;
        // Both exported suffixes mean zero or more Unicode letters. New
        // exports also quote literal metacharacters such as a hyphen.
        for (string_view end : {R"([^\W\d_]*)", "[A-Za-z]*"})
          if (pattern.ends_with(end)) {
            wild = true;
            pattern.resize(pattern.size() - end.size());
            break;
          }
        string literal;
        for (size_t k = 0; k < pattern.size(); ++k) {
          if (pattern[k] == '\\' && k + 1 < pattern.size())
            ++k;
          literal += pattern[k];
        }
        if (literal.empty())
          throw runtime_error("empty LIWC stem");
        int pos = 0;
        for (char c : lower(literal)) {
          auto [it, newNode] = trie[pos].child.try_emplace(c, trie.size());
          pos = it->second;
          if (newNode)
            trie.emplace_back();
        }
        auto &match = trie[pos].match;
        (wild ? match.prefix : match.literal) |= 1 << i;
      }
    }
    prepareCeci();
    automaton.build(trie);
    if (!verifyRules)
      vector<Node>().swap(trie);
  }
  void sentiment(const string &w, double *scores) const {
    automaton.count(w, scores);
    if (!verifyRules)
      return;
    // Independent sparse traversal for the verification mode.
    uint8_t expected = 0;
    int p = 0;
    for (size_t i = 0; i < w.size(); ++i) {
      auto it = trie[p].child.find(w[i]);
      if (it == trie[p].child.end())
        break;
      p = it->second;
      const auto &match = trie[p].match;
      if (i + 1 == w.size())
        expected |= match.literal;
      if (match.prefix) {
        auto tail = icu::UnicodeString::fromUTF8(w.substr(i + 1));
        bool letters = true;
        for (int j = 0; j < tail.length();) {
          UChar32 cp = tail.char32At(j);
          letters &= u_isalpha(cp);
          j += U16_LENGTH(cp);
        }
        if (letters)
          expected |= match.prefix;
      }
    }
    if (expected != scores[0] + 2 * scores[1])
      throw logic_error("sentiment mismatch");
  }
  int syllables(const string &word) const {
    // All input is already validated UTF-8. Two-byte Latin-1 scalars
    // have a C2 or C3 lead byte. Defer other scripts to ICU intact.
    size_t pos = 0;
    auto read = [&]() -> int {
      if (pos == word.size()) {
        ++pos;
        return ' ';
      }
      unsigned char c = word[pos++];
      if (c < 128)
        return c;
      if (c > 195)
        return -1;
      return (int(c) - 192) * 64 + (word[pos++] & 63);
    };
    int a = read();
    if (a < 0)
      return originalSyllables(word);
    if (a == U'à' || a == U'À')
      a = 'a';
    int n = 1;
    bool start = true;
    while (pos <= word.size()) {
      int b = read();
      if (b < 0)
        return originalSyllables(word);
      auto entry = ceci[a][b];
      int op = entry & 7;
      if (!op || (op == 4 && start && n == 1))
        start = false;
      else {
        n += !(start && n > 1 &&
               (op == 2 || op == 4 || (op == 3 && (entry & 8))));
        start = true;
      }
      a = b;
    }
    if (verifyRules && n - 1 != originalSyllables(word))
      throw logic_error("CECI mismatch");
    return n - 1;
  }
  int originalSyllables(const string &word) const {
    auto u = icu::UnicodeString::fromUTF8(word);
    int n = 1;
    bool start = true;
    // In the pinned Python runtime U+0130 is the only character whose
    // lowercase expands. "i" + COMBINING DOT ABOVE fails str.isalpha()
    // in CECI, while ICU simple lowercase would classify it as a vowel.
    auto symbol = [](UChar32 c) {
      return c == 0x130 ? UChar32(0) : u_tolower(c);
    };
    int a = symbol(u.char32At(0));
    if (a == U'à')
      a = 'a';
    for (int i = U16_LENGTH(a); i <= u.length();) {
      int b = i < u.length() ? symbol(u.char32At(i)) : ' ';
      int op = !u_isalpha(a)   ? 2
               : !u_isalpha(b) ? 3
               : letters.contains(a) && letters.contains(b)
                   ? table.at(letters.at(a)).at(letters.at(b))
                   : 0;
      if (!op || (op == 4 && start && n == 1))
        start = false;
      else {
        bool consonant =
            u32string_view(U"aáãâeéêiíoóôõuúü").find(a) == string::npos;
        if (start && n > 1 && (op == 2 || op == 4 || (op == 3 && consonant)))
          n--;
        n++;
        start = true;
      }
      i += U16_LENGTH(b);
      a = b;
    }
    return n - 1;
  }
};
