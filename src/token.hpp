#pragma once
// Only properties of the exact raw token and the fixed language resources
// may be shared across positions. Tags, context and counts stay local.
struct FunctionWord {
  const decltype(Dictionaries::patterns)::mapped_type *patterns = nullptr;
  Conjunctions::Id conjunction = 0;
  int8_t refs[3]{-1, -1, -1};
  int8_t paired = -1;
  int8_t person = -1;
  bool oblique = false, afterPrep = false, dialog = false, personal = false,
       indefinite = false;
  bool operator==(const FunctionWord &) const = default;
};
struct Token : FunctionWord {
  string form;
  array<double, 2> affect{};
  uint32_t key;
  int syllables;
  int8_t abstract = 0;
  enum class Bound : uint8_t { none, needsVerb, knownVerb };
  Bound bound = Bound::none;
  bool skip, semantic, rawLengthDiff, simpleForm = false;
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
// and the POS label.
struct TaggedFeatures {
  double brwac;
  uint32_t psy, stem;
  uint8_t ambiguity;
  bool simple;
  bool operator==(const TaggedFeatures &) const = default;
};
struct Lexicon : Dictionaries {
  static inline atomic<uint64_t> next{1};
  uint64_t revision = next++;
  bool verify = getenv("NILC_VERIFY_WORDS");
  bool mesoclisis = false, infinitive = false;
  unordered_map<string, FunctionWord> compiled;
  static inline const unordered_set<string> obliques = {
      "me", "te", "o", "a", "nos", "vos", "os", "as", "lhe", "lhes",
      "mim", "ti", "si", "se", "comigo", "contigo", "consigo", "conosco",
      "convosco"};
  static inline const unordered_set<string> afterPrep = {
      "ela", "ele", "elas", "eles", "nós", "vós"};
  Token::Bound clitic(string_view w) const {
    auto pos = w.rfind('-');
    if (!pos || pos == string_view::npos)
      return Token::Bound::none;
    if (mesoclisis) {
      static const unordered_set<string_view> inflections = {
          "ei", "ás", "á", "emos", "eis", "ão", "ia", "ias", "íamos", "íeis",
          "iam"};
      if (inflections.contains(w.substr(pos + 1))) {
        w = w.substr(0, pos);
        pos = w.rfind('-');
        if (!pos || pos == string_view::npos)
          return Token::Bound::none;
      }
    }
    static const unordered_set<string_view> endings = {
        "me", "te", "o", "a", "os", "as", "no", "na", "nos", "nas",
        "lo", "la", "los", "las", "lhe", "lhes", "se", "vos"};
    if (!endings.contains(w.substr(pos + 1)))
      return Token::Bound::none;
    // Require a real V entry. A fallback lemma from another class cannot
    // supply the verbal evidence missing from the context.
    return index[w.substr(0, pos)].lemmas[0] ? Token::Bound::knownVerb
                                            : Token::Bound::needsVerb;
  }
  FunctionWord reference(const string &w) const {
    FunctionWord t;
    for (int j = 0; j < 3; j++) {
      auto it = refs[j].find(w);
      t.refs[j] = it == refs[j].end() ? -1 : it->second;
    }
    if (auto p = patterns.find(w); p != patterns.end())
      t.patterns = &p->second;
    if (auto p = paired.find(w); p != paired.end())
      t.paired = p->second;
    t.conjunction = conjunctions.code(w);
    t.oblique = obliques.contains(w);
    t.afterPrep = afterPrep.contains(w);
    t.indefinite = indef.contains(w);
    t.personal = personal.contains(w);
    t.dialog = w == "eu" || w == "tu" || w == "você" || w == "vocês";
    if (w == "eu" || w == "nós")
      t.person = 0;
    // Discourse person, independent of third-person verbal agreement.
    if (w == "tu" || w == "você" || w == "vós" || w == "vocês")
      t.person = 1;
    if (w == "ele" || w == "ela" || w == "eles" || w == "elas")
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
    for (auto &[w, id] : paired)
      add(w);
    for (auto &[w, id] : conjunctions.words)
      add(w);
    for (auto *list : {&indef, &personal})
      for (auto &w : *list)
        add(w);
    for (const auto *list : {&obliques, &afterPrep})
      for (const auto &w : *list)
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
      t.bound = clitic(w);
    }
    if (!w.empty() && (w.back() == 'o' || w.back() == 'a' || w.back() == 'm'))
      for (auto e :
           {"mento", "ção", "agem", "ura", "são", "ncia", "dela", "ria"})
        t.abstract += w.ends_with(e);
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
      uint8_t amb = lemma ? index.words[lemma].tep[tag.ambiguity] : 0;
      return TaggedFeatures{index.brwac(row, label), psy, stem, amb,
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
  int reference(size_t i, int family, const vector<int> &labels,
                const vector<PartOfSpeech> &tags) const {
    const auto &token = (*this)[i];
    if (family != 1 || token.refs[1] >= 0 || token.paired < 0 || !i)
      return token.refs[family];
    // Check original neighbors, including punctuation. No pair can cross
    // a sentence. An immediately following noun makes the pair adnominal
    // under this local heuristic. Omit both its count and its denominator.
    if ((*this)[i - 1].form != Language::articles[token.paired] ||
        (i + 1 < size() && tags[labels[i + 1]].noun))
      return -1;
    return token.paired;
  }
};
