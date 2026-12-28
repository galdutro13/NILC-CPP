#pragma once
// psycopg rejects strings containing U+0000. Propagate that error only to
// columns whose actual SQL lookup would receive the offending token. The
// token itself is retained for the model, word counts, vectors and entropy.
struct QueryErrors {
  bool word = false, content = false, verb = false, clitic = false;
  bool ambiguous[4]{}, references[4]{};
  size_t lastNoun = 0;
  void sentence(size_t index, const vector<string> &tokens,
                const vector<int> &labels, const vector<PartOfSpeech> &classes,
                const SentenceTokens &words) {
    bool noun = false;
    for (size_t i = 0; i < tokens.size(); ++i) {
      const auto &w = words[i];
      if (lastNoun) {
        size_t distance = index + 1 - lastNoun;
        if (distance == 1)
          for (int j = 0; j < 3; ++j)
            references[j] |= words.reference(i, j, labels, classes) >= 0;
        if (distance <= 5 && w.refs[0] >= 0)
          references[3] = true;
      }
      const auto &tag = classes[labels[i]];
      if (w.bound == Token::Bound::needsVerb && !tag.pronoun &&
          tag.context != 0 && tokens[i].contains('\0'))
        clitic = true;
      if (tag.punctuation || w.skip || !tokens[i].contains('\0'))
        continue;
      word = true;
      noun |= tag.noun;
      content |= tag.content;
      verb |= tag.verbal;
      if (tag.ambiguity < 4)
        ambiguous[tag.ambiguity] = true;
    }
    if (noun)
      lastNoun = index + 1;
  }
  void publish(Result &m, size_t sentences) const {
    auto fail = [&](const char *name) { m.at(name) = nilc::query_error; };
    if (word)
      fail("dalechall_adapted");
    if (verb)
      fail("hypernyms_verbs");
    if (clitic)
      fail("oblique_pronouns_ratio");
    if (content) {
      fail("cw_freq");
      fail("min_cw_freq");
      fail("simple_word_ratio");
      if (sentences > 1) {
        fail("stem_ovl");
        fail("adj_stem_ovl");
      }
      for (auto &[k, v] : m)
        if (k.starts_with("concretude_") || k.starts_with("idade_aquisicao_") ||
            k.starts_with("familiaridade_") || k.starts_with("imageabilidade_"))
          v = nilc::query_error;
    }
    static constexpr const char *ambiguity[] = {
        "verbs_ambiguity", "nouns_ambiguity", "adjectives_ambiguity", "adverbs_ambiguity"};
    static constexpr const char *ana[] = {"adjacent_refs","demonstrative_pronoun_ratio",
        "coreference_pronoun_ratio","anaphoric_refs"};
    for (int i = 0; i < 4; ++i) {
      if (ambiguous[i]) {
        fail(ambiguity[i]);
        fail("content_words_ambiguity");
      }
      if (references[i])
        fail(ana[i]);
    }
  }
};
