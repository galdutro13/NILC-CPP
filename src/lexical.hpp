#pragma once
struct Term {
  string word;
  vector<string> tags;
};
#include "rules.hpp"
#include "conjunction.hpp"
struct Dictionaries : Language {
  unordered_map<string, double> data[5];
  unordered_set<string> simple, indef, personal;
  vector<string> names;
  Conjunctions conjunctions;
  unordered_map<string, vector<pair<size_t, vector<Term>>>> patterns;
  void init(string dir) {
    string files[] = {"freq", "brwac", "bra", "tep", "hyp"};
    for (int i = 0; i < 5; i++) {
      ifstream f(dir + "/" + files[i] + ".tsv");
      if (!f)
        throw runtime_error(files[i]);
      string line;
      while (getline(f, line)) {
        auto p = line.rfind('\t');
        double x;
        if (p == string::npos ||
            from_chars(line.data() + p + 1, line.data() + line.size(), x).ec !=
                errc{})
          throw runtime_error(files[i]);
        data[i].insert_or_assign(line.substr(0, p), x);
      }
    }
    unique_ptr<json_object, decltype(&json_object_put)> doc(
        json_object_from_file((dir + "/patterns.json").c_str()),
        json_object_put);
    linguistic(dir, doc.get());
    auto fill = [&](auto &target, const char *key) {
      J v = at(doc.get(), key);
      for (size_t i = 0; i < json_object_array_length(v); i++)
        target.insert(target.end(), str(item(v, i)));
    };
    fill(indef, "indef");
    fill(personal, "personal");
    fill(simple, "simple");
    for (int i = 0; i < 2; i++) {
      vector<string> list;
      fill(list, i ? "hard" : "easy");
      for (auto &c : list)
        conjunctions.add(c, i);
    }
    json_object_object_foreach(at(doc.get(), "patterns"), k, v) {
      names.push_back(k);
      for (size_t i = 0; i < json_object_array_length(v); i++) {
        vector<Term> pat;
        J row = item(v, i);
        for (size_t j = 0; j < json_object_array_length(row); j++) {
          J t = item(row, j), a = item(t, 1);
          Term term{str(item(t, 0)), {}};
          if (json_object_is_type(a, json_type_array)) {
            for (size_t z = 0; z < json_object_array_length(a); z++)
              term.tags.push_back(str(item(a, z)));
          } else if (str(a) != "NO_POS")
            term.tags.push_back(str(a));
          pat.push_back(move(term));
        }
        auto key = pat.at(0).word;
        patterns[key].emplace_back(names.size() - 1, move(pat));
      }
    }
  }
  double get(int id, const string &key) const {
    auto it = data[id].find(key);
    return it == data[id].end() ? 0 : it->second;
  }
};
struct Overlap {
  unordered_map<string, double> prev, all, cur;
  double adj = 0, total = 0;
  void next() {
    for (auto &[w, n] : cur) {
      adj += n * prev[w];
      total += n * all[w];
      all[w] += n;
    }
    prev.swap(cur);
    cur.clear();
  }
};
