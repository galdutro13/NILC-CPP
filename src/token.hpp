#pragma once
// Only properties of the exact raw token and the fixed language resources
// may be shared across positions. Tags, context and counts stay local.
struct Token {
  string form;
  uint32_t key;
  int syllables;
  Conjunctions::Id conjunction;
  const decltype(Dictionaries::patterns)::mapped_type *patterns = nullptr;
  array<double, 2> affect{};
  int8_t refs[3]{};
  int8_t person = -1, abstract = 0;
  bool atono, suffix = false, skip, dialog, personal, indefinite;
  bool operator==(const Token &) const = default;
};
struct Lexicon : Dictionaries {
  static inline atomic<uint64_t> next{1};
  uint64_t revision = next++;
  bool verify = getenv("NILC_VERIFY_WORDS");
  void load(const string &dir, const string &path) {
    index.load(dir, path);
    init(dir);
  }
  Token describe(const string &raw) const {
    Token t;
    auto &w = t.form;
    w = lower(raw);
    t.key = index.find(w);
    t.conjunction = conjunctions.code(w);
    t.syllables = syllables(raw);
    sentiment(raw, t.affect.data());
    for (int j = 0; j < 3; j++) {
      auto it = refs[j].find(w);
      t.refs[j] = it == refs[j].end() ? -1 : it->second;
    }
    if (t.refs[0] < 0 && w.contains('-'))
      for (auto &[end, c] : suffix)
        if (w.ends_with(end)) {
          t.refs[0] = c;
          break;
        }
    if (auto p = patterns.find(w); p != patterns.end())
      t.patterns = &p->second;
    static const unordered_set<string> atonos = {
        "me", "te", "o", "a", "nos", "vos", "os", "as", "lhe", "lhes"};
    t.atono = atonos.contains(raw);
    if (raw.contains('-'))
      for (auto e :
           {"-me", "-te", "-o", "-no", "-lo", "-a", "-na", "-la", "-nos",
            "-vos", "-os", "-los", "-as", "-nas", "-las", "-lhe", "-lhes"})
        t.suffix |= raw.ends_with(e);
    for (auto e : {"mento", "ção", "agem", "ura", "são", "ncia", "dela", "ria"})
      t.abstract += raw.ends_with(e);
    static const Regex dash(R"(^[—–―-]+$)");
    t.skip =
        raw == "&" || ((!raw.empty() && (raw[0] == '-' || raw[0] == '\xe2')) &&
                       !dash.split(raw).empty());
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
