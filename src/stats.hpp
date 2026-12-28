#include "aggregate.hpp"
#pragma once
#include "lexical.hpp"
#include "types.hpp"
#include "token.hpp"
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
  Vocabulary vocabulary;
  vector<Conjunctions::Id> sentence;
  array<double, 2> matches{};
  vector<uint8_t> personal;
  vector<uint32_t> words[8];
  vector<double> fractions[7], scores[4];
  size_t exactVerbs = 0;
  array<size_t, 8> last{};
  double persons[3] = {}, bins[4] = {};
  void add(const Lexicon &lex, uint32_t id, const TaggedFeatures &features,
           const Token &word, const PartOfSpeech &tag) {
    vocabulary.observe(id);
    sentence.push_back(word.conjunction);
    personal.push_back(word.personal);
    for (int i = 0; i < tag.count; i++)
      words[tag.lists[i]].push_back(id);
    words[7].push_back(id);
    exactVerbs += tag.verb;
    if (word.person >= 0)
      persons[word.person]++;
    if (!tag.content)
      return;
    auto psy = features.psy;
    if (psy)
      for (int i = 0; i < 4; i++)
        // Preserve the raw prediction in the index. Means, population
        // deviations and bins all consume the same bounded observation.
        scores[i].push_back(clamp(lex.index.scores[psy][i], 1., 7.));
  }
  void finish(const Conjunctions &conjunctions) {
    auto hits = conjunctions.count(sentence);
    for (size_t i = 0; i < hits.size(); ++i)
      matches[i] += hits[i];
    sentence.clear();
    auto growth = [&](int i) {
      size_t total = words[i].size();
      return double(total - exchange(last[i], total));
    };
    double n = growth(7);
    bins[n < 12 ? 0 : n < 14 ? 1 : n < 16 ? 2 : 3]++;
    fractions[6].push_back(n);
    // Diversity includes participles and auxiliaries. Sentence frequency
    // counts only V. No word means no observation for any class. A missing
    // class in a sentence with words, on the other hand, contributes zero.
    auto verbs = exchange(exactVerbs, 0);
    if (!n)
      return;
    fractions[0].push_back(verbs / n);
    for (int i = 1; i <= 5; i++)
      fractions[i].push_back(growth(i) / n);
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
      m[divs[i]] = mattr(words[i], vocabulary.types.size());
    string prefixes[] = {"verbs",          "nouns",    "adjectives",
                         "adverbs",        "pronouns", "content_word",
                         "sentence_length"};
    for (int i = 0; i < 7; i++) {
      auto &v = fractions[i];
      auto s = prefixes[i];
      double absent = i < 6 ? nilc::missing_value : NAN;
      m[s + "_min"] = v.empty() ? absent : *min_element(v.begin(), v.end());
      m[s + "_max"] = v.empty() ? absent : *max_element(v.begin(), v.end());
      m[s + "_standard_deviation"] = v.empty() ? absent : deviation(v);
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
      for (auto x : v)
        counts[x < 2.5 ? 0 : x < 4 ? 1 : x < 5.5 ? 2 : 3]++;
      for (int j = 0; j < 4; j++)
        m[s + "_" + labels[j] + "_ratio"] =
            v.empty() ? 0 : counts[j] / v.size();
    }
    double n = words[7].size(), types = vocabulary.distinct,
           single = vocabulary.singles;
    m["brunet"] = n ? pow(n, pow(types, -.165)) : 0;
    m["honore"] = n ? 100 * (log(n) / log(10.)) /
                          (single == types ? .1 : 1 - single / types)
                    : 0;
  }
};
