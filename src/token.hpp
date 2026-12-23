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
  bool suffix = false, skip;
  bool operator==(const Token &) const = default;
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
  void load(const string &dir, const string &path) {
    index.load(dir, path);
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
    if (auto found = compiled.find(w); found != compiled.end())
      static_cast<FunctionWord &>(t) = found->second;
    if (verify && reference(w) != static_cast<const FunctionWord &>(t))
      throw logic_error("compiled lexical predicate mismatch");
    t.atono &= w == raw;
    t.key = index.find(w);
    t.syllables = syllables(raw);
    sentiment(raw, t.affect.data());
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
