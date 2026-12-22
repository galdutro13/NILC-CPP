#pragma once
struct Malt {
  using Scores = array<double, 15>;
  unordered_map<string, Scores> features;
  vector<string> tags;
  vector<pair<string, string>> labels;
  unordered_map<string, unordered_map<string, int>> symbols;
  struct Row {
    int index;
    vector<double> weights;
  };
  unordered_map<int, Row> rows[23];
  void load(const string &dir) {
    ifstream pos(dir + "/univ.tsv"), sym(dir + "/malt.sym"),
        model(dir + "/malt.tsv");
    if (!pos || !sym || !model)
      throw runtime_error("Malt resources");
    string line, key;
    getline(pos, line);
    istringstream names(line);
    while (names >> key)
      tags.push_back(key);
    if (tags.size() != 15)
      throw runtime_error("OpenNLP outcomes");
    while (getline(pos, line)) {
      auto tab = line.find('\t');
      istringstream values(line.substr(tab + 1));
      auto &w = features[line.substr(0, tab)];
      int i;
      double v;
      while (values >> i >> v)
        w.at(i) = v;
    }
    unordered_map<int, string> actions;
    while (getline(sym, line)) {
      if (line.empty() || line[0] == '\t')
        continue;
      auto tab = line.find('\t');
      if (tab == string::npos) {
        key = line;
        continue;
      }
      int code = stoi(line.substr(0, tab));
      string name = line.substr(tab + 1);
      if (key == "T.TRANS+A.DEPREL")
        actions[code] = name;
      symbols[key][name] = code;
    }
    getline(model, line);
    istringstream ids(line);
    int i;
    while (ids >> i) {
      auto a = actions.at(i);
      labels.emplace_back(a.substr(0, 2), a.size() > 2 ? a.substr(3) : "");
    }
    while (getline(model, line)) {
      istringstream f(line);
      int slot, code, index;
      f >> slot >> code >> index;
      auto &row = rows[slot][code];
      row.index = index;
      double v;
      while (f >> v)
        row.weights.push_back(v);
    }
  }
  vector<string> tag(const vector<string> &words) const {
    struct Candidate {
      double score;
      int prev, last;
      int parent;
    };
    vector<vector<Candidate>> beam(1, vector<Candidate>{{0, -1, -1, -1}});
    int n = words.size();
    for (int i = 0; i < n; i++) {
      Scores base{};
      auto add = [&](Scores &scores, const string &k) {
        auto it = features.find(k);
        if (it != features.end())
          for (int j = 0; j < 15; j++)
            scores[j] += it->second[j];
      };
      auto &w = words[i];
      add(base, "default");
      add(base, "w=" + w);
      auto u = icu::UnicodeString::fromUTF8(w);
      for (bool pre : {false, true})
        for (int k = 1; k <= 4; k++) {
          string affix;
          int len = min(k, u.length());
          u.tempSubString(pre ? 0 : u.length() - len, len).toUTF8String(affix);
          add(base, (pre ? "pre=" : "suf=") + affix);
        }
      if (w.contains('-'))
        add(base, "h");
      if (ranges::any_of(w, [](char c) { return c >= 'A' && c <= 'Z'; }))
        add(base, "c");
      if (ranges::any_of(w, [](char c) { return c >= '0' && c <= '9'; }))
        add(base, "d");
      add(base, "p=" + (i ? words[i - 1] : "*SB*"));
      vector<Candidate> next;
      for (int parent = 0; parent < (int)beam.back().size(); parent++) {
        auto &c = beam.back()[parent];
        Scores s = base;
        if (i) {
          add(s, "t=" + tags[c.last]);
          add(s, "pp=" + (i > 1 ? words[i - 2] : "*SB*"));
        }
        if (i > 1)
          add(s, "t2=" + tags[c.prev] + "," + tags[c.last]);
        add(s, "n=" + (i + 1 < n ? words[i + 1] : "*SE*"));
        if (i + 1 < n)
          add(s, "nn=" + (i + 2 < n ? words[i + 2] : "*SE*"));
        double total = 0;
        for (auto &x : s) {
          x = exp(x);
          total += x;
        }
        for (int j = 0; j < 15; j++)
          next.push_back({c.score + log(s[j] / total), c.last, j, parent});
      }
      partial_sort(next.begin(), next.begin() + 3, next.end(),
                   [](auto &a, auto &b) { return a.score > b.score; });
      next.resize(3);
      beam.push_back(move(next));
    }
    vector<string> pos(n);
    for (int i = n, k = 0; i > 0; i--) {
      auto &c = beam[i][k];
      pos[i - 1] = tags[c.last];
      k = c.parent;
    }
    return pos;
  }
  double distance(const vector<string> &words) const {
    auto tags = tag(words);
    int n = words.size(), i = 1;
    vector<int> stack = {0}, head(n + 1, -1), left(n + 1), right(n + 1);
    const string nil = "#null#";
    vector<string> rel(n + 1, nil);
    auto pos = [&](int k) -> const string & {
      return k < 1 || k > n ? nil : tags[k - 1];
    };
    auto form = [&](int k) -> const string & {
      return k < 1 || k > n ? nil : words[k - 1];
    };
    while (i <= n) {
      int s = stack.back(), z = stack.size() > 1 ? stack[stack.size() - 2] : 0;
      vector<const Row *> active;
      auto use = [&](int k, const string &table, const string &key) {
        int code = 0;
        if (key != nil) {
          auto &vocab = symbols.at(table);
          auto it = vocab.find(key);
          if (it == vocab.end())
            return;
          code = it->second;
        }
        auto it = rows[k].find(code);
        if (it != rows[k].end())
          active.push_back(&it->second);
      };
      use(1, "FORM", form(i));
      use(2, "FORM", form(i + 1));
      use(3, "FORM", form(s));
      use(4, "FORM", form(head[s]));
      for (int k = 0; k < 4; k++)
        use(5 + k, "POSTAG", pos(i + k));
      use(9, "POSTAG", pos(s));
      use(10, "POSTAG", pos(z));
      use(11, "MERGE2_POSTAG_DEPREL", pos(i) + "~" + rel[left[i]]);
      use(12, "MERGE2_POSTAG_POSTAG", pos(s) + "~" + pos(i));
      use(13, "MERGE2_POSTAG_DEPREL", s ? pos(s) + "~" + rel[s] : nil);
      auto triple = [&](int k, int a, int b, int c) {
        use(k, "MERGE3_POSTAG_POSTAG_POSTAG",
            a > n ? nil : pos(a) + "~" + pos(b) + "~" + pos(c));
      };
      triple(14, i, i + 1, i + 2);
      triple(15, i + 1, i + 2, i + 3);
      triple(16, s, i, i + 1);
      use(17, "MERGE3_POSTAG_DEPREL_DEPREL",
          s || left[s] || right[s]
              ? pos(s) + "~" + rel[left[s]] + "~" + rel[right[s]]
              : nil);
      triple(18, z, s, i);
      use(19, "DEPREL", rel[s]);
      use(20, "DEPREL", rel[left[i]]);
      use(21, "DEPREL", rel[left[s]]);
      use(22, "DEPREL", rel[right[s]]);
      ranges::sort(active, {}, &Row::index);
      vector<double> scores(labels.size());
      for (auto row : active)
        for (size_t k = 0; k < row->weights.size(); k++)
          scores[k] += row->weights[k];
      double best = -INFINITY;
      size_t chosen = 0;
      for (size_t k = 0; k < scores.size(); k++) {
        auto &t = labels[k].first;
        if (t == "LA" && (!s || head[s] >= 0))
          continue;
        if (t == "RE" && (!s || head[s] < 0))
          continue;
        if (scores[k] > best) {
          best = scores[k];
          chosen = k;
        }
      }
      auto &[t, r] = labels[chosen];
      if (t == "LA") {
        head[s] = i;
        left[i] = s;
        rel[s] = r;
        stack.pop_back();
      } else if (t == "RE")
        stack.pop_back();
      else {
        if (t == "RA") {
          head[i] = s;
          right[s] = i;
          rel[i] = r;
        }
        stack.push_back(i++);
      }
    }
    double total = 0;
    for (int k = 1; k <= n; k++) {
      if (getenv("NILC_MALT"))
        cerr << words[k - 1] << " " << tags[k - 1] << " " << max(head[k], 0)
             << " " << (head[k] < 0 ? "ROOT" : rel[k]) << "\n";
      if (head[k] >= 0 && rel[k] != "ROOT" && rel[k] != "p" &&
          rel[k] != "root" && rel[k] != "punct" && rel[k] != "TOP")
        total += abs(k - head[k]);
    }
    return total;
  }
};
