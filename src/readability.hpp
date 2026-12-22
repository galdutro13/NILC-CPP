#pragma once
struct Readability {
  double syll = 0, content = 0, complex = 0, familiar = 0, affect[2]{};
  deque<array<int, 6>> history;
  Mean ana[4];
  void sentence(const Lexicon &l, const vector<string> &w,
                const vector<int> &labels, const vector<string> &tags) {
    array<int, 6> nouns{};
    for (size_t i = 0; i < w.size(); i++) {
      auto &tag = tags[labels[i]];
      if (tag == "N" || tag == "NPROP") {
        auto it = l.gender.find(w[i]);
        if (it != l.gender.end()) {
          int k = l.category(it->second);
          if (k < 4) {
            nouns[k]++;
            nouns[4 + k / 2]++;
          }
        }
      }
      if (history.empty())
        continue;
      for (int j = 0; j < 3; j++) {
        auto it = l.refs[j].find(w[i]);
        int k = it == l.refs[j].end() ? -1 : it->second;
        if (!j && k < 0 && w[i].contains('-'))
          for (auto &[s, c] : l.suffix)
            if (w[i].ends_with(s)) {
              k = c;
              break;
            }
        if (k < 0)
          continue;
        ana[j].add(k < 6 ? history.back().at(k) : 0);
        if (!j) {
          int n = 0;
          for (auto &h : history)
            n += h.at(k);
          ana[3].add(n);
        }
      }
    }
    history.push_back(nouns);
    if (history.size() > 5)
      history.pop_front();
  }
  void add(const Lexicon &l, const string &raw, const string &w, bool cw) {
    int n = l.syllables(raw);
    syll += n;
    complex += n >= 3;
    if (cw) {
      content += n;
      l.sentiment(raw, affect);
    }
    auto it = l.lemma.find(w);
    familiar += it != l.lemma.end() && l.simple.contains(it->second);
  }
  void publish(Result &m, double cw) {
    double n = m["words"], avg = m["words_per_sentence"];
    m["flesch"] = n ? 248.835 - 1.015 * avg - 84.6 * (syll / n) : 0;
    m["syllables_per_content_word"] = cw ? content / cw : 0;
    m["gunning_fox"] = n ? .4 * (avg + 100 * complex / n) : 0;
    double unfamiliar = n ? (n - familiar) / n * 100 : 0;
    m["dalechall_adapted"] =
        .1579 * unfamiliar + .0496 * avg + (unfamiliar > 5 ? 3.6365 : 0.);
    m["positive_words"] = cw ? affect[0] / cw : 0;
    m["negative_words"] = cw ? affect[1] / cw : 0;
    m["adjacent_refs"] = ana[0].value();
    m["anaphoric_refs"] = ana[3].value();
    m["demonstrative_pronoun_ratio"] = ana[1].value();
    m["coreference_pronoun_ratio"] = ana[2].value();
  }
};
