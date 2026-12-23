#pragma once
// Match python/score_sentence.cc including the float accumulation, BOS,
// EOS, whitespace and the first embedded NUL. The order-3 model can use
// small per-thread caches. Other models always have the original scorer.
struct Entropy {
  using Native = lm::ngram::ProbingModel;
  using State = lm::ngram::State;
  using Word = lm::WordIndex;
  static inline atomic<uint64_t> next{1};
  uint64_t version = next++;
  unique_ptr<lm::base::Model> base;
  const Native *model = nullptr;
  bool verify = getenv("NILC_VERIFY_LM");
  int mode = 0;
  void load(const string &path) {
    base.reset(lm::ngram::LoadVirtual(path.c_str()));
    model = dynamic_cast<const Native *>(base.get());
    if (model && model->Order() != 3)
      model = nullptr;
    if (const char *p = getenv("NILC_LM_MODE"))
      mode = stoi(p);
    if (mode < 0)
      model = nullptr;
  }
  Word lookup(const StringPiece &word) const {
    struct Slot {
      uint64_t version = 0;
      string raw;
      Word index;
    };
    const auto &vocab = model->GetVocabulary();
    if (!(mode & 1) || word.size() > 96)
      return vocab.Index(word);
    thread_local auto cache = make_unique<Slot[]>(16384);
    string_view text(word.data(), word.size());
    auto &slot = cache[hash<string_view>{}(text) % 16384];
    if (slot.version != version || slot.raw != text) {
      slot.raw = text;
      slot.index = vocab.Index(word);
      slot.version = version;
    }
    return slot.index;
  }
  float step(const State &prev, Word word, State &out) const {
    if (!(mode & 2))
      return model->Score(prev, word, out);
    struct Slot {
      uint64_t version = 0;
      Word word;
      Word history[2];
      float backoff[2];
      uint8_t length;
      float value;
      State next;
    };
    thread_local auto cache = make_unique<Slot[]>(8192);
    unsigned n = prev.Length();
    uint64_t h = word;
    for (unsigned j = 0; j < n; j++)
      h = h * 1048583 + prev.words[j];
    auto &slot = cache[(h * 11400714819323198485ull) >> 51];
    if (slot.version == version && slot.word == word && slot.length == n &&
        equal(prev.words, prev.words + n, slot.history) &&
        !memcmp(prev.backoff, slot.backoff, n * sizeof(float))) {
      out = slot.next;
      return slot.value;
    }
    float v = model->Score(prev, word, out);
    slot.word = word;
    slot.length = n;
    copy_n(prev.words, n, slot.history);
    copy_n(prev.backoff, n, slot.backoff);
    slot.next = out;
    slot.value = v;
    slot.version = version;
    return v;
  }
  float score(const char *text) const {
    auto direct = [&] { return lm::base::ScoreSentence(base.get(), text); };
    if (!model)
      return direct();
    State states[2]{};
    states[0] = model->BeginSentenceState();
    int current = 0;
    float result = 0;
    for (util::TokenIter<util::BoolCharacter, true> it(text, util::kSpaces); it;
         ++it) {
      auto id = lookup(*it);
      result += step(states[current], id, states[current ^ 1]);
      current ^= 1;
    }
    result += step(states[current], model->GetVocabulary().EndSentence(),
                   states[current ^ 1]);
    if (verify && bit_cast<uint32_t>(result) != bit_cast<uint32_t>(direct()))
      throw logic_error("KenLM score mismatch");
    return result;
  }
};
