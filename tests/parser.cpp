#include <unicode/unistr.h>
#include <random>
#include "standard.hpp"
using namespace std;
using Result = map<string, double>;
#include "aggregate.hpp"
#include "timing.hpp"
#include "lx.hpp"
int main(int argc, char **argv) {
  if (argc != 2)
    return 2;
  if (string(argv[1]) == "--ptb-escapes") {
    // Extracted independently with PTBEscapingProcessor from LXParser.
    auto check = [](vector<string> input, const vector<string> &expected) {
      PTB::escape(input);
      return input == expected;
    };
    return !check({"a+b", "e/ou", "(a)[b]{c}", "*/", R"(\*)", R"(\/)",
                   R"(\\*)", R"(\()", "%", "ação", "\"", "fim"},
                  {"a+b", R"(e\/ou)", "-LRB-a-RRB--LSB-b-RSB--LCB-c-RCB-",
                   R"(\*\/)", R"(\*)", R"(\/)", R"(\\\*)", R"(\-LRB-)", "%",
                   "ação", "``", "fim"}) ||
           !check({"\"", "a", "\"", "b", "\""},
                  {"''", "a", "``", "b", "''"}) ||
           !check({}, {});
  }
  if (string(argv[1]) == "--empty-terminal") {
    LX::Tree empty{"N", {}, 0};
    LX::Tree noun{"NP", {empty}};
    LX::Tree regular{"NP", {{"N", {}}, {"PNT", {}}, empty}};
    Syntax syntax;
    syntax.add({"ROOT", {{"S", {noun, regular}}}});
    Result result;
    syntax.publish(result);
    return result.at("min_noun_phrase") != 1 ||
           result.at("max_noun_phrase") != 1 ||
           result.at("mean_noun_phrase") != 1;
  }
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
