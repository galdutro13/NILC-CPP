#pragma once
#include "lsa.hpp"
#include "readability.hpp"
struct Extra {
  Readability read;
  Semantics lsa;
  Mean freqs[5], mins[5], amb[5], hyp;
  Overlap ov[3];
  uint32_t sentenceId = 0;
  vector<uint32_t> prep, indef;
  vector<string> w;
  vector<uint32_t> ids;
  vector<double> counts;
  double simple = 0, abstract = 0, dialog = 0, tokens = 0, oblique = 0;
  string last, prevtag;
  void sentence(const Lexicon &l, const vector<string> &words,
                const vector<int> &labels, const vector<string> &tags) {
    counts.resize(l.names.size());
    tokens += words.size();
    Detail::Lap lap(detail);
    w.clear();
    ids.clear();
    ++sentenceId;
    for (auto &s : words) {
      w.push_back(lower(s));
      ids.push_back(l.index.find(w.back()));
    }
    lap.mark(Detail::Lower);
    read.sentence(l, w, ids, labels, tags);
    lap.mark(Detail::Read);
    lsa.add(l, w, ids);
    lap.mark(Detail::Semantics);
    for (size_t i = 0; i < w.size(); i++) {
      auto p = l.patterns.find(w[i]);
      if (p == l.patterns.end())
        continue;
      for (auto &[id, pat] : p->second) {
        bool ok = !pat.front().tags.empty() || i + pat.size() <= w.size();
        for (size_t j = 0; ok && j < pat.size() && i + j < w.size(); j++) {
          auto &t = pat[j];
          ok = w[i + j] == t.word &&
               (t.tags.empty() ||
                ranges::find(t.tags, tags[labels[i + j]]) != t.tags.end());
        }
        counts[id] += ok;
      }
    }
    lap.mark(Detail::Pattern);
  }
  void add(const Lexicon &l, Vocabulary &vocab, uint32_t id,
           const lexical::Word &row, const string &raw, const string &w,
           const string &tag, bool noun, bool pro, bool cw, int tagId) {
    read.add(l, raw, row, cw);
    static const unordered_set<string> atonos = {
        "me", "te", "o", "a", "nos", "vos", "os", "as", "lhe", "lhes"};
    bool suffix = false;
    if (last.contains('-'))
      for (auto e :
           {"-me", "-te", "-o", "-no", "-lo", "-a", "-na", "-la", "-nos",
            "-vos", "-os", "-los", "-as", "-nas", "-las", "-lhe", "-lhes"})
        suffix |= last.ends_with(e);
    oblique += suffix ||
               (atonos.contains(last) ? tag == "V" && !raw.ends_with('r')
                                      : prevtag == "PREP" && tag == "PROPESS");
    last = raw;
    prevtag = tag;
    if (tag.starts_with("PREP"))
      prep.push_back(id);
    if (pro && l.indef.contains(w))
      indef.push_back(id);
    dialog += w == "eu" || w == "tu" || w == "você" || w == "vocês";
    if (noun)
      for (auto e :
           {"mento", "ção", "agem", "ura", "são", "ncia", "dela", "ria"})
        abstract += raw.ends_with(e);
    if (noun || pro)
      ov[0].add(vocab.types[id].overlap[0], sentenceId);
    double br = l.index.brwac(row, tagId), bra = row.bra;
    freqs[3].add(br);
    freqs[4].add(bra);
    if (!cw)
      return;
    freqs[0].add(row.frequency);
    freqs[1].add(br);
    freqs[2].add(bra);
    simple += l.index.words[row.stem].simple;
    auto stemId = row.stem ? vocab.known(row.stem) : id;
    ov[1].add(vocab.types[stemId].overlap[1], sentenceId);
    ov[2].add(vocab.types[id].overlap[2], sentenceId);
    if (tag == "V" || tag == "PCP") {
      int x = l.index[raw].hypernyms;
      if (x >= 0)
        hyp.add(x);
    }
    int i = tag == "V"                          ? 0
            : noun                              ? 1
            : tag == "ADJ"                      ? 2
            : tag == "ADV" || tag == "PREP+ADV" ? 3
                                                : 4;
    if (i < 4) {
      auto lemma = row.lemma(i);
      if (lemma) {
        double x = l.index.words[lemma].tep[i];
        amb[i].add(x);
        amb[4].add(x);
      }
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
    m["oblique_pronouns_ratio"] = div(oblique, pro);
    m["dialog_pronoun_ratio"] =
        div(dialog, st.persons[0] + st.persons[1] + st.persons[2]);
    static const Regex punct(R"(\.\.+|\s+\-|\-\s+|[.!(),:;?—–])");
    Detail::Lap lap(detail);
    auto marks = punct.split(raw);
    m["punctuation_diversity"] = mattr(marks);
    m["punctuation_ratio"] = div(marks.size(), tokens);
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
      hits += l.personal.contains(words[i]);
      if (i >= win)
        hits -= l.personal.contains(words[i - win]);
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
