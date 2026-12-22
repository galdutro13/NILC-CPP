#pragma once
// Offline export of the five deterministic lexer tables from the pinned JAR.
// JFlex uses UTF-16 offsets, including for its trailing-context lookahead.
struct PTB {
  unordered_map<string, string> spellings;
  vector<int> cmap, action, row, trans, attr;
  void load(const string &dir) {
    ifstream mapping(dir + "/ptb-spellings.tsv");
    string from, to;
    while (mapping >> from >> to)
      spellings.emplace(from, to);
    if (spellings.empty())
      throw runtime_error("PTB spellings");
    ifstream f(dir + "/ptb.bin", ios::binary);
    for (auto v : {&cmap, &action, &row, &trans, &attr}) {
      int n;
      if (!f.read((char *)&n, 4) || n <= 0 || n > 10000000)
        throw runtime_error("PTB table size");
      v->resize(n);
      if (!f.read((char *)v->data(), n * 4))
        throw runtime_error("PTB table");
    }
  }
  vector<string> split(const vector<string> &tokens) const {
    string line;
    for (auto &w : tokens) {
      if (!line.empty())
        line += ' ';
      line += w;
    }
    auto input = icu::UnicodeString::fromUTF8(line);
    vector<string> result;
    bool failedCurrency = false;
    auto step = [&](int s, int pos) {
      return trans.at(row.at(s) + cmap.at(input[pos]));
    };
    for (int i = 0; i < input.length();) {
      int state = 0, a = 0, j = i;
      for (int k = i; k < input.length(); k++) {
        state = step(state, k);
        if (state < 0)
          break;
        if (attr[state] & 1) {
          a = action[state];
          j = k + 1;
          if (attr[state] & 8)
            break;
        }
      }
      if (a == 23 || a == 28 || a == 29 || a == 30 || a == 31 || a == 34) {
        int f = a == 23   ? 1
                : a == 28 ? 3
                : a == 29 ? 9
                : a == 30 ? 11
                : a == 31 ? 7
                          : 5;
        int r = a == 30 ? 10 : f + 1;
        vector<bool> accepted(j - i + 1);
        for (int p = i; f >= 0 && p <= j; p++) {
          accepted[p - i] = attr[f] & 1;
          if (p != j)
            f = step(f, p);
        }
        while (j > i && r >= 0 && (!accepted[j - i] || !(attr[r] & 1)))
          r = step(r, --j);
      }
      if (a == 20 || a == 21 || a == 26 || a == 32)
        j--;
      if (a == 33)
        j -= 3;
      if (j <= i)
        throw runtime_error("PTB token");
      string w;
      input.tempSubStringBetween(i, j).toUTF8String(w);
      i = j;
      if (a == 31 || a == 34)
        i--;
      if (a == 1 || a == 8 || a == 9)
        continue;
      // The Java regexp replacement for these symbols raises an exception.
      // The iterator retries once after a valid token. A second failure or
      // an initial failure terminates tokenization of the current line.
      if (a == 13 && (w == "€" || w == "¤" || w == "₠" || w == "\xC2\x80")) {
        if (result.empty() || failedCurrency)
          break;
        failedCurrency = true;
        continue;
      }
      failedCurrency = false;
      auto sub = [&](const string &key, const string &val) {
        for (size_t p = w.find(key); p != string::npos;
             p = w.find(key, p + val.size()))
          w.replace(p, key.size(), val);
      };
      switch (a) {
      case 2:
      case 15:
        w = "-LRB-";
        break;
      case 5:
      case 16:
        w = "-RRB-";
        break;
      case 18:
        w = "-LCB-";
        break;
      case 19:
        w = "-RCB-";
        break;
      case 7:
        w = "--";
        break;
      case 11:
        if (w.size() == 3 || w.size() == 4)
          w = "--";
        break;
      case 10:
        w = "...";
        break;
      case 12:
        sub("¼", "1/4");
        sub("½", "1/2");
        sub("¾", "3/4");
        sub("⅓", "1/3");
        break;
      case 13:
        sub("¢", "cents");
        sub("£", "#");
        break;
      case 14:
      case 21:
      case 26:
      case 27: {
        bool left = a == 21 || a == 27;
        sub("&quot;", "\"");
        sub("&apos;", "'");
        sub("' ", left ? "` " : "' ");
        if (left)
          sub("'", "`");
        sub("\"", left ? "``" : "''");
        sub("›", "'");
        sub("»", "''");
        sub("«", "``");
        sub("‹", "`");
        sub("‘", "`");
        sub("’", "'");
        sub("“", "``");
        sub("”", "''");
        break;
      }
      case 3:
      case 22:
      case 24:
        sub("/", "\\/");
        sub(" ", " ");
        break;
      case 17:
        sub("*", "\\*");
        break;
      case 6:
      case 23:
        sub("­", "");
        if (auto it = spellings.find(w); it != spellings.end())
          w = it->second;
        else if (w.contains("haemo"))
          sub("haemo", "hemo");
        else if (w.contains("haemato"))
          sub("haemato", "hemato");
        else if (w.ends_with("aemia"))
          w.replace(w.size() - 5, 5, "emia");
        else if (w.contains("leukaem"))
          sub("leukaem", "leukem");
        else if (w.contains("Leukaem"))
          sub("Leukaem", "Leukem");
        else if (w.ends_with("programme") || w.ends_with("programmes"))
          w.erase(w.size() - (w.back() == 's' ? 3 : 2), 2);
        else if (w.ends_with("our") || w.ends_with("ours")) {
          auto pos = w.size() - (w.back() == 's' ? 4 : 3);
          if (pos >= 3 && !w.contains("glamour") && !w.contains("detour") &&
              !w.contains("devour") && all_of(w.begin(), w.end(), [](char c) {
                return c >= 'a' && c <= 'z';
              }))
            w.erase(pos + 1, 1);
        }
        break;
      case 25:
      case 32:
        sub("&amp;", "&");
        break;
      case 35:
        sub(" ", " ");
        sub("(", "-LRB-");
        sub(")", "-RRB-");
        break;
      }
      result.push_back(move(w));
    }
    return result;
  }
};
