#pragma once
// Only properties of the exact raw token and the fixed language resources
// may be shared across positions. Tags, context and counts stay local.
struct FunctionWord {
  const decltype(Dictionaries::patterns)::mapped_type *patterns = nullptr;
  Conjunctions::Id conjunction = 0;
  int8_t refs[3]{-1, -1, -1};
  int8_t person = -1;
  bool atono = false, dialog = false, personal = false, indefinite = false;
  bool operator==(const FunctionWord &) const = default;
};
struct Token : FunctionWord {
  string form;
  array<double, 2> affect{};
  uint32_t key;
  int syllables;
  int8_t abstract = 0;
  bool suffix = false, skip, semantic, rawLengthDiff, simpleForm = false;
  static bool includeLSA(string_view word) {
    // Validated UTF-8. The original keeps words with > 2 code points.
    if (word.size() < 3)
      return false;
    if ((static_cast<unsigned char>(word[0]) |
         static_cast<unsigned char>(word[1])) < 128)
      return true;
    int count = 0;
    for (unsigned char c : word)
      if ((c & 192) != 128 && ++count == 3)
        return true;
    return false;
  }

  bool operator==(const Token &) const = default;
};
// These quantities depend only on the model's lowercased vocabulary ID
// and the POS label. In particular, the case-sensitive hypernym lookup
// is deliberately kept out of this cache.
struct TaggedFeatures {
  double brwac;
  uint32_t psy, stem;
  int16_t ambiguity;
  bool simple;
  bool operator==(const TaggedFeatures &) const = default;
};
struct Lexicon : Dictionaries {
  static inline atomic<uint64_t> next{1};
  uint64_t revision = next++;
  bool verify = getenv("NILC_VERIFY_WORDS");
  unordered_map<string, FunctionWord> compiled;
  static inline const unordered_set<string> atonos = {
      "me", "te", "o", "a", "nos", "vos", "os", "as", "lhe", "lhes"};
  FunctionWord reference(const string &w) const {
    FunctionWord t;
    for (int j = 0; j < 3; j++) {
      auto it = refs[j].find(w);
      t.refs[j] = it == refs[j].end() ? -1 : it->second;
    }
    if (auto p = patterns.find(w); p != patterns.end())
      t.patterns = &p->second;
    t.conjunction = conjunctions.code(w);
    t.atono = atonos.contains(w);
    t.indefinite = indef.contains(w);
    t.personal = personal.contains(w);
    t.dialog = w == "eu" || w == "tu" || w == "você" || w == "vocês";
    if (w == "eu" || w == "nós")
      t.person = 0;
    if (w == "tu" || w == "você" || w == "vós")
      t.person = 1;
    if (w == "vocês" || w == "ele" || w == "ela" || w == "eles" || w == "elas")
      t.person = 2;
    return t;
  }
  void load(const string &dir, const string &path, bool preferCompact) {
    index.load(dir, path, preferCompact);
    init(dir);
    // Combine all literal dictionaries once. Hyphenated suffixes and
    // predicates that distinguish original case are applied afterwards.
    auto add = [&](const string &w) { compiled.try_emplace(w, reference(w)); };
    for (auto &r : refs)
      for (auto &[w, id] : r)
        add(w);
    for (auto &[w, id] : patterns)
      add(w);
    for (auto &[w, id] : conjunctions.words)
      add(w);
    for (auto *list : {&indef, &personal})
      for (auto &w : *list)
        add(w);
    for (auto &w : atonos)
      add(w);
    for (auto w : {"eu", "nós", "tu", "você", "vós", "vocês", "ele", "ela",
                   "eles", "elas"})
      add(w);
  }
  Token describe(const string &raw) const {
    Token t;
    auto &w = t.form;
    w = lower(raw);
    t.semantic = Token::includeLSA(w);
    t.rawLengthDiff = t.semantic != Token::includeLSA(raw);
    if (auto found = compiled.find(w); found != compiled.end())
      static_cast<FunctionWord &>(t) = found->second;
    if (verify && reference(w) != static_cast<const FunctionWord &>(t))
      throw logic_error("compiled lexical predicate mismatch");
    t.atono &= w == raw;
    t.key = index.find(w);
    // The lowercased cache cannot distinguish Natal, natal and NATAL.
    // Store exact form membership in the raw-token cache only.
    t.simpleForm = index.words[t.key].simple || (raw != w && index[raw].simple);
    t.syllables = syllables(raw);
    sentiment(w, t.affect.data());
    if (raw.contains('-')) {
      if (t.refs[0] < 0)
        for (auto &[end, c] : suffix)
          if (w.ends_with(end)) {
            t.refs[0] = c;
            break;
          }
      for (auto e :
           {"-me", "-te", "-o", "-no", "-lo", "-a", "-na", "-la", "-nos",
            "-vos", "-os", "-los", "-as", "-nas", "-las", "-lhe", "-lhes"})
        t.suffix |= raw.ends_with(e);
    }
    if (!raw.empty() &&
        (raw.back() == 'o' || raw.back() == 'a' || raw.back() == 'm'))
      for (auto e :
           {"mento", "ção", "agem", "ura", "são", "ncia", "dela", "ria"})
        t.abstract += raw.ends_with(e);
    static const Regex dash(R"(^[—–―-]+$)");
    t.skip =
        raw == "&" || ((!raw.empty() && (raw[0] == '-' || raw[0] == '\xe2')) &&
                       !dash.split(raw).empty());
    return t;
  }
  TaggedFeatures tagged(uint32_t id, const lexical::Word &row, int label,
                        const PartOfSpeech &tag) const {
    auto direct = [&]() {
      auto lemma = tag.ambiguity < 4 ? row.lemma(tag.ambiguity) : 0;
      auto psy = tag.content ? index.words[row.lemma(tag.psych)].psy : 0;
      auto stem = row.lemma(tag.context);
      int amb = lemma ? index.words[lemma].tep[tag.ambiguity] : -1;
      return TaggedFeatures{index.brwac(row, label), psy, stem, int16_t(amb),
                            index.words[stem].simple};
    };
    struct Entry {
      uint64_t revision = 0, key = 0;
      TaggedFeatures value{};
    };
    thread_local auto cache = make_unique<Entry[]>(8192);
    uint64_t key = uint64_t(id) * 32 + label;
    auto &e = cache[(key * 11400714819323198485ull) >> 51];
    if (e.revision != revision || e.key != key)
      e = {revision, key, direct()};
    else if (verify && e.value != direct())
      throw logic_error("inconsistent tagged cache");
    return e.value;
  }
  Token lookup(const string &raw) const {
    struct Entry {
      uint64_t revision = 0;
      string raw;
      Token description;
    };
    constexpr size_t size = 16384;
    thread_local auto cache = make_unique<Entry[]>(size);
    if (raw.size() > 96)
      return describe(raw);
    auto &e = cache[hash<string>{}(raw) % size];
    if (e.revision != revision || e.raw != raw) {
      auto value = describe(raw);
      e.raw = raw;
      e.description = move(value);
      e.revision = revision;
    } else if (verify && describe(raw) != e.description)
      throw logic_error("inconsistent lexical cache");
    return e.description;
  }
};
struct SentenceTokens {
  vector<Token> local;
  span<const Token *const> view;
  void prepare(const Lexicon &l, const vector<string> &raw,
               span<const Token *const> cached) {
    view = cached;
    if (view.empty()) {
      local.clear();
      local.reserve(raw.size());
      for (auto &s : raw)
        local.push_back(l.lookup(s));
    } else if (view.size() != raw.size())
      throw logic_error("wrong lexical batch length");
  }
  size_t size() const { return view.empty() ? local.size() : view.size(); }
  const Token &operator[](size_t i) const {
    return view.empty() ? local[i] : *view[i];
  }
};
