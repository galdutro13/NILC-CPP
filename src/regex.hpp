#pragma once
struct Regex {
  shared_ptr<pcre2_code> re;
  uint32_t groups = 0;
  bool jit = false;
  // PCRE2_UCP includes U+180E in \s via \h. Use the Unicode White_Space
  // set for the tokenizer instead. The four extra Python separators are
  // handled before segmentation and explicitly in the punctuation class.
  // Expand only once, without modifying the text, offsets or capture groups.
  static void expandWhitespace(string &pattern) {
    constexpr string_view space = R"([\x09-\x0d\x85\p{Z}])";
    constexpr string_view other = R"([\S\x{180e}])";
    bool inClass = false;
    for (size_t i = 0; i < pattern.size(); ++i) {
      if (pattern[i] == '[')
        inClass = true;
      else if (pattern[i] == ']')
        inClass = false;
      else if (pattern[i] == '\\' && i + 1 < pattern.size()) {
        char escape = pattern[++i];
        if (escape == 'Q') {
          auto end = pattern.find(R"(\E)", i + 1);
          if (end == string::npos)
            break;
          i = end + 1;
          continue;
        }
        if (escape != 's' && escape != 'S')
          continue;
        auto replacement = escape == 's' ? space : other;
        if (inClass)
          replacement = replacement.substr(1, replacement.size() - 2);
        pattern.replace(i - 1, 2, replacement);
        i += replacement.size() - 2;
      }
    }
  }
  Regex(string p) {
    expandWhitespace(p);
    int err;
    size_t pos;
    re.reset(pcre2_compile((PCRE2_SPTR)p.data(), p.size(),
                           PCRE2_UTF | PCRE2_UCP, &err, &pos, nullptr),
             pcre2_code_free);
    if (!re)
      throw runtime_error(p);
    if (pcre2_pattern_info(re.get(), PCRE2_INFO_CAPTURECOUNT, &groups))
      throw runtime_error("PCRE captures");
    ++groups;
    jit = pcre2_jit_compile(re.get(), PCRE2_JIT_COMPLETE) == 0;
  }
  // scan() callbacks can recursively invoke other regexes. One scratch
  // buffer per nesting level keeps all offsets alive until the callback
  // returns. A heap allocation is needed only for a new high water mark.
  struct Scratch {
    using Buffer =
        unique_ptr<pcre2_match_data, decltype(&pcre2_match_data_free)>;
    static inline thread_local vector<Buffer> arena;
    static inline thread_local size_t depth = 0;
    pcre2_match_data *ptr;
    explicit Scratch(uint32_t count) {
      if (depth == arena.size())
        arena.emplace_back(nullptr, pcre2_match_data_free);
      auto &slot = arena[depth];
      if (!slot || pcre2_get_ovector_count(slot.get()) < count) {
        slot.reset(pcre2_match_data_create(max(count, 8u), nullptr));
        if (!slot)
          throw bad_alloc();
      }
      ptr = slot.get();
      ++depth;
    }
    ~Scratch() { --depth; }
    Scratch(const Scratch &) = delete;
  };
  template <class F> void scan(string_view s, F f) const {
    if (s.empty())
      return;
    Scratch d(groups);
    for (size_t i = 0; i < s.size();) {
      int n = jit ? pcre2_jit_match(re.get(), (PCRE2_SPTR)s.data(), s.size(), i,
                                    PCRE2_NO_UTF_CHECK, d.ptr, nullptr)
                  : pcre2_match(re.get(), (PCRE2_SPTR)s.data(), s.size(), i,
                                PCRE2_NO_UTF_CHECK, d.ptr, nullptr);
      if (n == PCRE2_ERROR_NOMATCH)
        return;
      if (n <= 0)
        throw runtime_error("PCRE " + to_string(n));
      auto o = pcre2_get_ovector_pointer(d.ptr);
      if (o[1] <= i)
        throw runtime_error("empty PCRE match");
      f(o, n);
      i = o[1];
    }
  }
  string sub(string_view s, string_view replacement) const {
    string r;
    size_t last = 0;
    scan(s, [&](auto o, int n) {
      r.append(s, last, o[0] - last);
      last = o[1];
      for (size_t i = 0; i < replacement.size(); i++) {
        if (replacement[i] == '$') {
          int k = replacement[++i] - '0';
          if (k < n && o[k * 2] != string::npos)
            r.append(s, o[k * 2], o[k * 2 + 1] - o[k * 2]);
        } else
          r += replacement[i];
      }
    });
    r.append(s, last);
    return r;
  }
  vector<string> split(string_view s) const {
    vector<string> ret;
    scan(s,
         [&](auto o, int) { ret.emplace_back(s.substr(o[0], o[1] - o[0])); });
    return ret;
  }
};
