#pragma once
#include <istream>
#include <memory>
#include <string>
#include <string_view>

namespace nilc::lexical {
// Same records as getline(..., '\n'), including empty lines and a final
// unterminated record. Only copy rows that cross a block boundary. The
// receiver must consume the view before returning.
inline constexpr std::size_t lexical_block_size = 32768;
template <class F> bool read_lexical_lines(std::istream &input, F &&consume) {
  auto block = std::make_unique_for_overwrite<char[]>(lexical_block_size);
  std::string prefix;
  while (input) {
    input.read(block.get(), lexical_block_size);
    std::string_view rest(block.get(), std::size_t(input.gcount()));
    while (!rest.empty()) {
      auto end = rest.find('\n');
      if (end == std::string_view::npos) {
        prefix += rest;
        break;
      }
      if (prefix.empty()) {
        consume(rest.substr(0, end));
      } else {
        prefix += rest.substr(0, end);
        consume(std::string_view(prefix));
        prefix.clear();
      }
      rest.remove_prefix(end + 1);
    }
  }
  if (!input.eof() || input.bad())
    return false;
  if (!prefix.empty())
    consume(std::string_view(prefix));
  return true;
}
} // namespace nilc::lexical
