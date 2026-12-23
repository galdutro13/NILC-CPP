#pragma once
// Prepare each original sentence for KenLM. The numerator receives a
// null-terminated UTF-8 string and the denominator counts Unicode scalars.
struct Clean {
  string text;
  size_t characters = 0;
  bool operator==(const Clean &) const = default;
  static Clean reference(const string &sent) {
    static const Regex quotes("``"), nums(R"(\d+([,.]\d*)?)"),
        parens(R"(\(.*?\))"), invalid(R"([^\x{0}-\x{FF}]|(?!(?:%))\p{P})"),
        spaces(R"([ \t]+)"), trim(R"(^\s+|\s+$)");
    Clean r;
    r.text = trim.sub(
        spaces.sub(
            invalid.sub(
                parens.sub(nums.sub(quotes.sub(sent, "\""), "<NUM>"), " "),
                " "),
            " "),
        "");
    r.characters = icu::UnicodeString::fromUTF8(r.text).countChar32();
    return r;
  }
  static Clean apply(const string &sent) {
    static const auto punct = [] {
      array<bool, 256> p{};
      for (int i = 0; i < 256; i++)
        p[i] = i != '%' && u_ispunct(i);
      return p;
    }();
    Clean r;
    r.text.reserve(sent.size());
    bool pending = false, noMoreClose = false;
    for (size_t i = 0; i < sent.size();) {
      size_t start = i;
      UChar32 c;
      U8_NEXT_UNSAFE(sent.data(), i, c);
      // Outside Latin-1 accept only General Punctuation, where no
      // decimal digit can extend a neighboring number.
      if (c > 255 && (c < 0x2000 || c > 0x206f))
        return reference(sent);
      if (c == 0x85 || c == 0xa0 || (c >= 10 && c <= 13))
        return reference(sent);
      if (c == '(' && !noMoreClose) {
        auto end = sent.find(')', i);
        if (end != string::npos)
          i = end + 1;
        else
          noMoreClose = true;
      }
      if (c == 96 && i < sent.size() && sent[i] == 96) {
        ++i;
        c = '"';
      }
      if (c > 255 || c == ' ' || c == '\t' || punct[c]) {
        pending = !r.text.empty();
        continue;
      }
      if (pending) {
        r.text += ' ';
        r.characters++;
        pending = false;
      }
      if (c >= '0' && c <= '9') {
        auto digits = [&] {
          while (i < sent.size() && sent[i] >= '0' && sent[i] <= '9')
            ++i;
        };
        digits();
        if (i < sent.size() && (sent[i] == ',' || sent[i] == '.')) {
          ++i;
          digits();
        }
        r.text += "<NUM>";
        r.characters += 5;
      } else {
        if (c < 128)
          r.text += char(c);
        else
          r.text.append(sent, start, i - start);
        r.characters++;
      }
    }
    return r;
  }
};
