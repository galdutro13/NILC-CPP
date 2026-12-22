#include <unicode/unistr.h>
#include <bits/stdc++.h>
using namespace std;
using Result = map<string, double>;
#include "aggregate.hpp"
#include "timing.hpp"
#include "lx.hpp"
int main(int argc, char **argv) {
  if (argc != 2)
    return 2;
  LX parser;
  parser.load(argv[1]);
  string line;
  while (getline(cin, line)) {
    istringstream s(line);
    string w;
    vector<string> tokens;
    while (s >> w)
      tokens.push_back(w);
    Syntax x;
    x.add(parser.parse(tokens));
  }
}
