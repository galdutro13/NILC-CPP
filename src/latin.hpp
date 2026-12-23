#pragma once
// In Latin-1, Unicode root lowercasing preserves UTF-8 byte lengths and is
// context independent. Anything else goes through ICU on the entire word.
struct Latin {
  unsigned char lower;
  bool letter, lo, up;
  static const array<Latin, 256> &table() {
    static const auto entries = [] {
      array<Latin, 256> result{};
      for (int c = 0; c < 256; c++)
        result[c] = {static_cast<unsigned char>(u_tolower(c)),
                     bool(u_isalpha(c)), bool(u_isULowercase(c)),
                     bool(u_isUUppercase(c))};
      return result;
    }();
    return entries;
  }
  static bool fold(string &dest) {
    auto &info = table();
    for (size_t i = 0; i < dest.size(); i++) {
      auto c = static_cast<unsigned char>(dest[i]);
      if (c < 128) {
        dest[i] = char(info[c].lower);
        continue;
      }
      if ((c != 194 && c != 195) || i + 1 == dest.size())
        return false;
      auto next = static_cast<unsigned char>(dest[++i]);
      if ((next & 192) != 128)
        return false;
      auto ch = info[(c - 192) * 64 + (next - 128)].lower;
      dest[i - 1] = char(192 + (ch >> 6));
      dest[i] = char(128 + (ch & 63));
    }
    return true;
  }
};
