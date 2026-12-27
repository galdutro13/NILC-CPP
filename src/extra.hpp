#pragma once
#include "lsa.hpp"
#include "readability.hpp"
#include "punctuation.hpp"
struct Extra {
  Readability read;
  Semantics lsa;
  Mean freqs[5], mins[5], amb[5], hyp;
  Overlap ov[3];
  uint32_t sentenceId = 0;
  vector<uint32_t> prep, indef;
  SentenceTokens w;
  vector<double> counts;
  double simple = 0, abstract = 0, dialog = 0, tokens = 0, oblique = 0;
  size_t attached = 0;
  void sentence(const Lexicon &l, const vector<string> &words,
                const vector<int> &labels, const vector<string> &tags,
                const vector<PartOfSpeech> &classes,
                span<const Token *const> prepared) {
    counts.resize(l.names.size());
    tokens += words.size();
    Detail::Lap lap(detail);
    ++sentenceId;
    w.prepare(l, words, prepared);
    lap.mark(Detail::Lower);
    read.sentence(l, w, labels, classes);
    lap.mark(Detail::Read);
    lsa.add(l, w);
    lap.mark(Detail::Semantics);
    for (size_t i = 0; i < w.size(); i++) {
      // Adjacency includes punctuation and never crosses a sentence.
      // Attached pronouns are extra observations only for this ratio.
      const auto &tag = classes[labels[i]];
      if (tag.pronoun) {
        if (tag.personal && !w[i].skip) {
          if (w[i].oblique)
            ++oblique;
          else if (w[i].afterPrep && i && classes[labels[i - 1]].prep) {
            bool subject = false;
            if (l.infinitive && w[i - 1].form == "de" && i + 1 < w.size() &&
                classes[labels[i + 1]].verb) {
              const auto &next = w[i + 1].form;
              for (auto end : {"r", "res", "rmos", "rdes", "rem"})
                subject |= next.ends_with(end);
            }
            oblique += !subject;
          }
        }
      } else if (w[i].bound == Token::Bound::knownVerb ||
                 (w[i].bound == Token::Bound::needsVerb && tag.context == 0))
        ++attached;
      auto p = w[i].patterns;
      if (!p)
        continue;
      for (auto &[id, pat] : *p) {
        if (pat.size() > w.size() - i)
          continue;
        bool ok = true;
        for (size_t j = 0; ok && j < pat.size(); j++) {
          auto &t = pat[j];
          ok = w[i + j].form == t.word &&
               (t.tags.empty() ||
                ranges::find(t.tags, tags[labels[i + j]]) != t.tags.end());
        }
        counts[id] += ok;
      }
    }
    lap.mark(Detail::Pattern);
  }
  void add(Vocabulary &vocab, uint32_t id,
           const lexical::Word &row, const Token &word,
           const PartOfSpeech &tag, const TaggedFeatures &features) {
    bool noun = tag.noun, pro = tag.pronoun, cw = tag.content;
    read.add(word, features, cw);
    if (tag.anyPrep)
      prep.push_back(id);
    if (pro && word.indefinite)
      indef.push_back(id);
    dialog += word.dialog;
    if (noun)
      abstract += word.abstract;
    if (noun || pro)
      ov[0].add(vocab.types[id].overlap[0], sentenceId);
    double br = features.brwac, bra = row.bra;
    freqs[3].add(br);
    freqs[4].add(bra);
    if (!cw)
      return;
    freqs[0].add(row.frequency);
    freqs[1].add(br);
    freqs[2].add(bra);
    // A case-protected form licenses its lemma only if they agree. Unlike
    // Dale–Chall, a familiar surface form alone does not suffice here.
    simple += features.simple ||
              (word.simpleForm && features.stem && features.stem == word.key);
    auto stemId = features.stem ? vocab.known(features.stem) : id;
    ov[1].add(vocab.types[stemId].overlap[1], sentenceId);
    ov[2].add(vocab.types[id].overlap[2], sentenceId);
    // Reuse the normalized lookup. Only a negative level denotes absence.
    if (tag.verbal && row.hypernyms >= 0)
      hyp.add(row.hypernyms);
    int i = tag.ambiguity;
    // Per class: all eligible tokens, including missing lemmas. Pooled:
    // only tokens with at least one recorded sense in this class.
    if (i < 4) {
      amb[i].add(features.ambiguity);
      if (features.ambiguity)
        amb[4].add(features.ambiguity);
    }
  }
  void finish() {
    for (int i = 0; i < 5; i++)
      if (isfinite(freqs[i].least)) {
        mins[i].add(freqs[i].least);
        freqs[i].least = INFINITY;
      }
  }
  void publish(Result &m, const Lexicon &l, const Stats &st,
               const string &raw) {
    auto div = [](double x, double y) { return y ? x / y : 0.; };
    read.publish(m, st.words[5].size());
    lsa.publish(m, l);
    double n = m["words"], ns = m["sentences"], pro = st.words[4].size();
    string names[] = {"cw_freq", "cw_freq_brwac", "cw_freq_bra", "freq_brwac",
                      "freq_bra"};
    string am[] = {"verbs", "nouns", "adjectives", "adverbs", "content_words"};
    for (int i = 0; i < 5; i++) {
      m[names[i]] = freqs[i].value();
      m["min_" + names[i]] = mins[i].value();
      m[am[i] + "_ambiguity"] = amb[i].value();
    }
    counts.resize(l.names.size());
    for (size_t i = 0; i < counts.size(); i++)
      m[l.names[i]] = div(counts[i], n);
    m["hypernyms_verbs"] = hyp.value();
    m["simple_word_ratio"] = div(simple, st.words[5].size());
    m["abstract_nouns_ratio"] = div(abstract, n);
    m["indefinite_pronoun_ratio"] = div(indef.size(), pro);
    m["indefinite_pronouns_diversity"] =
        mattr(indef, st.vocabulary.types.size());
    m["preposition_diversity"] = mattr(prep, st.vocabulary.types.size());
    m["oblique_pronouns_ratio"] = div(oblique + attached, pro + attached);
    m["dialog_pronoun_ratio"] =
        div(dialog, st.persons[0] + st.persons[1] + st.persons[2]);
    Detail::Lap lap(detail);
    if (getenv("NILC_LEGACY_PUNCT")) {
      auto marks = Punctuation::pattern().split(raw);
      m["punctuation_diversity"] = mattr(marks);
      m["punctuation_ratio"] = div(marks.size(), tokens);
    } else {
      bool verify = getenv("NILC_VERIFY_TEXT");
      Punctuation p(raw, verify);
      auto score = mattr(p.ids, p.vocabulary());
      if (verify && mattr(Punctuation::pattern().split(raw)) != score)
        throw logic_error("punctuation diversity mismatch");
      m["punctuation_diversity"] = score;
      m["punctuation_ratio"] = div(p.ids.size(), tokens);
    }
    lap.mark(Detail::Punctuation);
    string types[] = {"arg", "stem", "cw"};
    for (int i = 0; i < 3; i++) {
      m["adj_" + types[i] + "_ovl"] = div(ov[i].adj, ns - 1);
      if (i < 2)
        m[types[i] + "_ovl"] = div(ov[i].total, ns * (ns - 1) / 2);
    }
    Detail::Lap conjTimer(detail);
    vector<double> ratios;
    double hits = 0;
    auto &words = st.text;
    size_t win = min(words.size(), size_t(100));
    for (size_t i = 0; i < words.size(); i++) {
      hits += st.personal[i];
      if (i >= win)
        hits -= st.personal[i - win];
      if (i + 1 >= win)
        ratios.push_back(hits / win);
    }
    m["personal_pronouns"] = avg(ratios);
    auto matches = l.conjunctions.count(words);
    m["easy_conjunctions_ratio"] = div(matches[0], n);
    m["hard_conjunctions_ratio"] = div(matches[1], n);
    conjTimer.mark(Detail::Conjunction);
  }
};
