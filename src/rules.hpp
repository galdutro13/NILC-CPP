#pragma once
using Vec = array<double, 300>;
struct Language {
  unordered_map<string, string> gender;
  unordered_map<string, int> refs[3];
  vector<pair<string, int>> suffix;
  unordered_map<int, int> letters;
  vector<string> table;
  struct Node {
    unordered_map<char, int> child;
    int count[2][2]{};
  };
  vector<Node> trie{1};
  unordered_map<string, size_t> vocab;
  vector<Vec> vectors;
  static int category(const string &g) {
    static const vector<string> keys = {"ms", "fs", "mp", "fp", "as", "ap"};
    return ranges::find(keys, g) - keys.begin();
  }
  void linguistic(string dir, J patterns) {
    ifstream f(dir + "/nouns.tsv");
    string line;
    if (!f)
      throw runtime_error("nouns");
    while (getline(f, line)) {
      auto p = line.find('\t');
      gender.try_emplace(line.substr(0, p), line.substr(p + 1));
    }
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
        int id = category(str(v));
        if (s.starts_with(".*"))
          suffix.emplace_back(s.substr(2), id);
        else
          refs[i][s] = id;
      }
    }
    for (int i = 0; i < 2; i++) {
      J list = at(patterns, i ? "negative" : "positive");
      for (size_t j = 0; j < json_object_array_length(list); j++) {
        string s = str(item(list, j));
        bool wild = s.ends_with("[A-Za-z]*");
        if (wild)
          s.resize(s.size() - 9);
        int pos = 0;
        for (char c : s) {
          auto [it, newNode] = trie[pos].child.try_emplace(c, trie.size());
          pos = it->second;
          if (newNode)
            trie.emplace_back();
        }
        trie[pos].count[i][wild]++;
      }
    }
    ifstream dict(dir + "/lsa.words"), values(dir + "/lsa.vec", ios::binary);
    if (!dict || !values)
      throw runtime_error("lsa");
    vectors.reserve(300000);
    while (getline(dict, line)) {
      vocab[line] = vectors.size();
      if (!values.read((char *)vectors.emplace_back().data(), sizeof(Vec)))
        throw runtime_error("lsa.vec");
    }
  }
  void sentiment(const string &w, double *scores) const {
    // Each findall is independent. Suppress overlapping hits of the same
    // pattern only.
    unordered_map<int, size_t> end;
    for (size_t i = 0; i < w.size(); i++) {
      int p = 0;
      for (size_t j = i; j < w.size(); j++) {
        auto it = trie[p].child.find(w[j]);
        if (it == trie[p].child.end())
          break;
        p = it->second;
        for (int wild = 0; wild < 2; wild++) {
          auto &cnt = trie[p].count;
          if (!(cnt[0][wild] + cnt[1][wild]))
            continue;
          auto &next = end[2 * p + wild];
          if (next > i)
            continue;
          next = j + 1;
          if (wild)
            while (next < w.size() && isalpha((unsigned char)w[next]))
              next++;
          for (int k = 0; k < 2; k++)
            scores[k] += cnt[k][wild];
        }
      }
    }
  }
  int syllables(const string &word) const {
    auto u = icu::UnicodeString::fromUTF8(word);
    int n = 1;
    bool start = true;
    int a = u_tolower(u.char32At(0));
    if (a == U'à')
      a = 'a';
    for (int i = U16_LENGTH(a); i <= u.length();) {
      int b = i < u.length() ? u_tolower(u.char32At(i)) : ' ';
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
