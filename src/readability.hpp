#pragma once
struct Readability {
  double syll = 0, content = 0, complex = 0, familiar = 0, affect[2]{};
  deque<array<int, 6>> history;
  Mean ana[4];
  void sentence(const Lexicon &l, const SentenceTokens &w,
                const vector<int> &labels, const vector<PartOfSpeech> &tags) {
    array<int, 6> nouns{};
    for (size_t i = 0; i < w.size(); i++) {
      auto &tag = tags[labels[i]];
      if (tag.noun) {
        int k = l.index.words[w[i].key].gender;
        if (k >= 0 && k < 4) {
          nouns[k]++;
          nouns[4 + k / 2]++;
        }
      }
      if (history.empty())
        continue;
      for (int j = 0; j < 3; j++) {
        int k = w.reference(i, j, labels, tags);
        if (k < 0)
          continue;
        ana[j].add(history.back().at(k));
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
  void add(const Token &word, const TaggedFeatures &features, bool cw) {
    int n = word.syllables;
    syll += n;
    complex += n >= 3;
    if (cw)
      content += n;
    for (int i = 0; i < 2; i++)
      affect[i] += word.affect[i];
    // Dale–Chall counts each familiar word once. The separate simple-word
    // ratio uses only the contextual lemma of a content word.
    familiar += word.simpleForm || features.simple;
  }
  void publish(Result &m, double cw) {
    double n = m["words"], avg = m["words_per_sentence"];
    m["flesch"] = n ? 248.835 - 1.015 * avg - 84.6 * (syll / n) : 0;
    m["syllables_per_content_word"] = cw ? content / cw : 0;
    m["gunning_fox"] = n ? .4 * (avg + 100 * complex / n) : 0;
    double unfamiliar = n ? (n - familiar) / n * 100 : 0;
    m["dalechall_adapted"] =
        .1579 * unfamiliar + .0496 * avg + (unfamiliar > 5 ? 3.6365 : 0.);
    m["positive_words"] = n ? affect[0] / n : 0;
    m["negative_words"] = n ? affect[1] / n : 0;
    m["adjacent_refs"] = ana[0].value();
    m["anaphoric_refs"] = ana[3].value();
    m["demonstrative_pronoun_ratio"] = ana[1].value();
    m["coreference_pronoun_ratio"] = ana[2].value();
  }
};
