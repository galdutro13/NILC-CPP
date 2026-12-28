#pragma once
struct Term {
  string word;
  vector<string> tags;
};
#include "rules.hpp"
#include "conjunction.hpp"
struct Dictionaries : Language {
  unordered_set<string> indef, personal;
  vector<string> names;
  Conjunctions conjunctions;
  unordered_map<string, vector<pair<size_t, vector<Term>>>> patterns;
  void init(string dir) {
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
    static const Regex spaces(R"(\s+)");
    for (int i = 0; i < 2; i++) {
      vector<string> list;
      fill(list, i ? "hard" : "easy");
      for (auto &c : list)
        conjunctions.add(spaces.sub(lower(c), " "), i);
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
          // Older exports transposed two letters in this one rule.
          if (names.back() == "logic_operators" && term.word == "nenhum")
            for (auto &tag : term.tags)
              if (tag == "PROAJD")
                tag = "PROADJ";
          pat.push_back(move(term));
        }
        auto key = pat.at(0).word;
        patterns[key].emplace_back(names.size() - 1, move(pat));
      }
    }
  }
};
