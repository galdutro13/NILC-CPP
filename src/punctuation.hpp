#pragma once
// A match owns only the punctuation bytes. Whitespace on either side
// of a dialogue hyphen may also qualify the next hyphen.
struct Punctuation {
  static const Regex &pattern() {
    static const Regex r(
        R"(\.\.+|(?<=[\s\x1c-\x1f])-|-(?=[\s\x1c-\x1f])|(?<!\d)[.,]|[.,](?!\d)|[!():;?—–])");
    return r;
  }
  static bool space(UChar32 x) {
    if (x >= 0x1c && x <= 0x1f)
      return true;
    // PCRE2 also treats the Mongolian vowel separator as horizontal
    // whitespace on the pinned runtime. Probe it for other builds.
    if (x != 0x180e)
      return u_isUWhiteSpace(x);
    static const bool mvs = !Regex(R"(\s)").split("\u180e").empty();
    return mvs;
  }
  static constexpr auto candidates = [] {
    nilc::ByteSet t;
    for (auto c : string_view(".!(),:;?-\xe2"))
      t.add(c);
    return t;
  }();
  template <class F> static void scan(string_view raw, F emit) {
    size_t end = 0;
    candidates.each(raw, [&](size_t i) {
      if (i < end)
        return;
      size_t a = i, b = i + 1;
      unsigned char c = raw[i];
      if (c == 0xe2) {
        // Input was checked for valid UTF-8 before normalization.
        if (raw[i + 1] != '\x80' ||
            (raw[i + 2] != '\x94' && raw[i + 2] != '\x93'))
          return;
        b += 2;
      } else if (c == '.' || c == ',' || c == '-') {
        if (c == '.')
          while (b < raw.size() && raw[b] == '.')
            ++b;
        if (b == i + 1) {
          UChar32 left = -1, right = -1;
          size_t pos = i;
          if (i)
            U8_PREV_UNSAFE(raw.data(), pos, left);
          pos = b;
          if (b < raw.size())
            U8_NEXT_UNSAFE(raw.data(), pos, right);
          if (c == '-') {
            if (!space(left) && !space(right))
              return;
          } else if (u_isdigit(left) && u_isdigit(right))
            return;
        }
      }
      emit(raw.substr(a, b - a));
      end = b;
    });
  }
  vector<uint32_t> ids;
  // Give longer ellipses an ID by exact length.
  unordered_map<string_view, uint32_t> other;
  static constexpr uint32_t dots = 64, enDash = dots + 3, base = enDash + 2;
  uint32_t code(string_view token) {
    if (token.size() == 1)
      return token[0];
    if (token.front() == '.' && token.size() <= 4)
      return dots + token.size() - 2;
    if (token.front() == '\xe2' && token.size() == 3 &&
        (token.back() == '\x94' || token.back() == '\x93'))
      return enDash + (token.back() == '\x94');
    return other.try_emplace(token, base + other.size()).first->second;
  }
  explicit Punctuation(string_view raw, bool verify) {
    ids.reserve(raw.size() / 52);
    vector<string> reference;
    if (verify)
      reference = pattern().split(raw);
    scan(raw, [&](string_view text) {
      if (verify &&
          (ids.size() >= reference.size() || reference[ids.size()] != text))
        throw logic_error("punctuation match mismatch");
      ids.push_back(code(text));
    });
    if (verify && ids.size() != reference.size())
      throw logic_error("punctuation count mismatch");
  }
  size_t vocabulary() const { return base + other.size(); }
};
