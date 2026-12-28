#pragma once
// The Java exporters write space-delimited numbers and terminate every row.
// Reject a partial final row even if its last field is still a valid number.
struct ModelFields {
  string_view data;
  const char *file;
  [[noreturn]] void fail() const {
    throw runtime_error(string(file) + ": invalid or incomplete model");
  }
  void require(bool condition) const {
    if (!condition)
      fail();
  }
  void space() {
    auto i = data.find_first_not_of(" \t");
    data.remove_prefix(i == string_view::npos ? data.size() : i);
  }
  bool more() {
    space();
    return !data.empty();
  }
  void end() { require(!more()); }
  template <typename T = int> T number(bool logScore = false) {
    require(more());
    const auto *begin = data.data(), *last = begin + data.size();
    T value{};
    auto [next, ec] = from_chars(begin, last, value);
    require(ec == errc{} && (next == last || *next == ' ' || *next == '\t'));
    if constexpr (is_floating_point_v<T>)
      require(isfinite(value) || (logScore && value == -INFINITY));
    data.remove_prefix(next - begin);
    return value;
  }
  int index(int size) {
    int i = number();
    require(i >= 0 && i < size);
    return i;
  }
};
