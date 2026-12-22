#pragma once
#include "lexical.hpp"
struct Lexicon : Dictionaries {
  unordered_map<string, string> lemma;
  unordered_map<string, array<double, 4>> psy;
  void load(string dir) {
    init(dir);
    ifstream a(dir + "/delaf.tsv"), b(dir + "/psy.tsv");
    if (!a || !b)
      throw runtime_error("Missing dictionaries");
    string line;
    while (getline(a, line)) {
      auto p = line.find('\t'), q = line.rfind('\t');
      auto l = line.substr(q + 1);
      lemma.try_emplace(line.substr(0, p), l);
      lemma.try_emplace(line.substr(0, q), l);
    }
    while (getline(b, line)) {
      istringstream s(line);
      string k;
      getline(s, k, '\t');
      auto &scores = psy[k];
      for (double &x : scores)
        if (!(s >> x))
          throw runtime_error("invalid psy");
    }
  }
};
double pairSum(const double *p, size_t n) {
  if (n < 8)
    return accumulate(p, p + n, 0.);
  if (n > 128) {
    auto h = n / 2 / 8 * 8;
    return pairSum(p, h) + pairSum(p + h, n - h);
  }
  double a[8] = {};
  size_t i = 0;
  for (; i + 8 <= n; i += 8)
    for (int j = 0; j < 8; j++)
      a[j] += p[i + j];
  return accumulate(p + i, p + n,
                    ((a[0] + a[1]) + (a[2] + a[3])) +
                        ((a[4] + a[5]) + (a[6] + a[7])));
}
double avg(const vector<double> &v) {
  return v.empty() ? 0. : pairSum(v.data(), v.size()) / v.size();
}
double deviation(vector<double> v) {
  double m = avg(v);
  for (auto &x : v)
    x = (x - m) * (x - m);
  return sqrt(avg(v));
}
double mattr(const vector<string> &t) {
  if (t.empty())
    return 0;
  unordered_map<string, int> counts;
  vector<double> ratios;
  size_t w = min(t.size(), size_t(100));
  for (size_t i = 0; i < t.size(); i++) {
    if (i >= w && !--counts[t[i - w]])
      counts.erase(t[i - w]);
    counts[t[i]]++;
    if (i + 1 >= w)
      ratios.push_back(double(counts.size()) / w);
  }
  return avg(ratios);
}
struct Stats {
  vector<string> words[8];
  vector<double> fractions[7], scores[4];
  array<double, 7> freq{};
  double persons[3] = {}, bins[4] = {};
  bool zero = false;
  void add(const Lexicon &lex, string w, const string &tag, bool v, bool noun,
           bool adj, bool ad, bool pro, bool cw, bool fw) {
    bool keep[] = {v, noun, adj, ad, pro, cw, fw, true};
    for (int i = 0; i < 8; i++)
      if (keep[i])
        words[i].push_back(w);
    for (int i = 0; i < 6; i++)
      freq[i] += i == 0 ? tag == "V" : keep[i];
    freq[6]++;
    if (w == "eu" || w == "nós")
      persons[0]++;
    if (w == "tu" || w == "você" || w == "vós")
      persons[1]++;
    if (w == "vocês" || w == "ele" || w == "ela" || w == "eles" || w == "elas")
      persons[2]++;
    if (!cw)
      return;
    auto l = lex.lemma.find(w + '\t' + (tag == "ADJ" ? "A" : tag));
    if (l == lex.lemma.end())
      l = lex.lemma.find(w);
    if (l != lex.lemma.end()) {
      auto p = lex.psy.find(l->second);
      if (p != lex.psy.end())
        for (int i = 0; i < 4; i++)
          scores[i].push_back(p->second[i]);
    }
  }
  void finish(size_t tokens) {
    double n = freq[6];
    zero |= n == 0;
    bins[n < 12 ? 0 : n < 14 ? 1 : n < 16 ? 2 : 3]++;
    for (int i = 0; i < 6; i++)
      fractions[i].push_back(i == 5 ? freq[i] / tokens : n ? freq[i] / n : 0);
    fractions[6].push_back(n);
    freq.fill(0);
  }
  void publish(Result &m) {
    string divs[] = {"verb_diversity",
                     "noun_diversity",
                     "adjective_diversity_ratio",
                     "adverbs_diversity_ratio",
                     "pronoun_diversity",
                     "content_word_diversity",
                     "function_word_diversity",
                     "ttr"};
    for (int i = 0; i < 8; i++)
      m[divs[i]] = mattr(words[i]);
    string prefixes[] = {"verbs",          "nouns",    "adjectives",
                         "adverbs",        "pronouns", "content_word",
                         "sentence_length"};
    for (int i = 0; i < 7; i++) {
      auto &v = fractions[i];
      auto s = prefixes[i];
      bool empty = zero && i < 5;
      m[s + "_min"] = v.empty() ? NAN
                      : empty   ? 0
                                : *min_element(v.begin(), v.end());
      m[s + "_max"] = v.empty() ? NAN
                      : empty   ? 0
                                : *max_element(v.begin(), v.end());
      m[s + "_standard_deviation"] = v.empty() ? NAN : empty ? 0 : deviation(v);
    }
    string pron[] = {"first", "second", "third"};
    auto total = persons[0] + persons[1] + persons[2];
    for (int i = 0; i < 3; i++)
      m[pron[i] + "_person_pronouns"] = total ? persons[i] / total : 0;
    string len[] = {"short", "medium_short", "medium_long", "long"};
    string feats[] = {"concretude", "imageabilidade", "familiaridade",
                      "idade_aquisicao"};
    string labels[] = {"1_25", "25_4", "4_55", "55_7"};
    for (int i = 0; i < 4; i++) {
      m[len[i] + "_sentence_ratio"] =
          m["sentences"] ? bins[i] / m["sentences"] : 0;
      auto &v = scores[i];
      auto s = feats[i];
      m[s + "_mean"] = avg(v);
      m[s + "_std"] = deviation(v);
      double counts[4] = {};
      for (auto x : v) if(x<7)
        counts[x < 2.5 ? 0 : x < 4 ? 1 : x < 5.5 ? 2 : 3]++;
      for (int j = 0; j < 4; j++)
        m[s + "_" + labels[j] + "_ratio"] =
            v.empty() ? 0 : counts[j] / v.size();
    }
    unordered_map<string, int> counter;
    for (auto &w : words[7])
      counter[w]++;
    double n = words[7].size(), types = counter.size(),
           single = count_if(counter.begin(), counter.end(),
                             [](auto &p) { return p.second == 1; });
    m["brunet"] = n ? pow(n, pow(types, -.165)) : 0;
    m["honore"] = n ? 100 * (log(n) / log(10.)) /
                          (single == types ? .1 : 1 - single / types)
                    : 0;
  }
};
