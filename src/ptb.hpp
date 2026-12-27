#pragma once
// Match the pinned LX parser's -tokenized PTBEscapingProcessor. The Penn
// tokenizer already defined the input positions, including punctuation.
struct PTB {
  static void escape(vector<string> &tokens) {
    if (tokens.empty())
      return;
    constexpr string_view brackets = "()[]{}";
    constexpr string_view names[] = {"-LRB-", "-RRB-", "-LSB-",
                                     "-RSB-", "-LCB-", "-RCB-"};
    // A final standalone quote is a closing quote, including for odd counts.
    bool backwards = tokens.back() == "\"", opening = !backwards;
    for (size_t i = 0; i < tokens.size(); ++i) {
      auto &token = tokens[backwards ? tokens.size() - i - 1 : i];
      if (token == "\"") {
        token = opening ? "``" : "''";
        opening = !opening;
        continue;
      }
      if (token.find_first_of("()[]{}*/") == string::npos)
        continue;
      string out;
      for (size_t j = 0; j < token.size(); ++j) {
        char c = token[j];
        if (auto k = brackets.find(c); k != string_view::npos) {
          out += names[k];
          continue;
        }
        if (c == '*' || c == '/')
          out += '\\';
        out += c;
        if (c == '\\' && j + 1 < token.size() &&
            !brackets.contains(token[j + 1]))
          out += token[++j];
      }
      token = move(out);
    }
  }
};
