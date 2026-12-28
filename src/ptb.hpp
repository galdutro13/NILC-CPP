#pragma once
// The pinned LX parser applies WhitespaceTokenizer and PTBEscapingProcessor
// even with -tokenized. Only LX sees these extra word boundaries.
struct PTB {
  static optional<vector<string>> split(string_view line) {
    // All other separators recognized by the jar are already token boundaries.
    // Do not allocate or copy token strings on the common path.
    if (!line.contains("\u200b") && !line.contains("\u2060") &&
        !line.contains("\u180e"))
      return nullopt;
    vector<string> words;
    size_t first = 0;
    for (size_t i = 0; i < line.size();) {
      auto next = line.substr(i, 3);
      if (line[i] != ' ' && next != "\u200b" && next != "\u2060" &&
          next != "\u180e") {
        ++i;
        continue;
      }
      if (i > first)
        words.emplace_back(line.substr(first, i - first));
      i += line[i] == ' ' ? 1 : 3;
      first = i;
    }
    if (first < line.size())
      words.emplace_back(line.substr(first));
    return words;
  }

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
