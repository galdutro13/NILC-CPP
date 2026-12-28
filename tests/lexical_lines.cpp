#include "lexical_lines.hpp"
#include <sstream>
#include <stdexcept>
#include <vector>

using namespace std;
using namespace nilc::lexical;

void compare(const string &text) {
  istringstream expected(text), actual(text);
  vector<string> rows;
  for (string s; getline(expected, s);)
    rows.push_back(s);
  size_t i = 0;
  if (!read_lexical_lines(actual,
                          [&](string_view s) {
                            if (s != rows.at(i++))
                              throw runtime_error("different lexical row");
                          }) ||
      i != rows.size())
    throw runtime_error("incomplete lexical input");
}

int main() {
  compare("");
  compare("\n");
  compare("\n\nfim");
  compare("campo\tquebra\r\n\0x\n"s);
  for (int n : {1, 2, 5}) {
    for (int delta = -2; delta <= 2; ++delta) {
      string row(n * int(lexical_block_size) + delta, 'x');
      compare(row);
      compare(row + "\n");
      compare(row + "çã\t1\n\npróximo\nfim");
      compare("aaa\n" + row + "\n\n" + row);
    }
  }
  for (auto state : {ios::failbit, ios::badbit, ios::badbit | ios::eofbit}) {
    istringstream in("invalid");
    in.setstate(state);
    if (read_lexical_lines(in, [](string_view) {}))
      throw runtime_error("input failure ignored");
  }
}
