// Minimal consumer of the public C++ API. Read a single UTF-8 text from stdin.
#include "nilc/engine.hpp"
#include <iomanip>
#include <iostream>
#include <iterator>
#include <stdexcept>

int main(int argc, char **argv) try {
  if (argc != 2)
    throw std::invalid_argument("usage: nilc-text MODELS < text.txt");
  std::string text(std::istreambuf_iterator<char>(std::cin), {});
  nilc::Engine engine(argv[1]);
  const auto rows = engine.process_batch({text});
  std::cout << std::fixed << std::setprecision(5);
  for (const auto &[name, value] : rows.at(0)) {
    std::cout << name << '\t';
    if (nilc::is_query_error(value))
      std::cout << "query_error";
    else if (nilc::is_syntax_error(value))
      std::cout << "syntax_error";
    else if (nilc::is_missing(value))
      std::cout << "missing";
    else
      std::cout << value;
    std::cout << '\n';
  }
} catch (const std::exception &e) {
  std::cerr << e.what() << '\n';
  return 1;
}
