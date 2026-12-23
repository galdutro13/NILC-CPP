#pragma once
#include "ptb.hpp"
struct LX {
  PTB tokenizer;
  struct Terminal {
    int word, state, tag;
    float lex[2];
    double stop[2][5];
  };
  struct Rule {
    int parent, right;
    float score;
  };
  struct Tree {
    string label;
    vector<Tree> children;
    int leaves = 1, tokens = 0;
  };
  vector<Terminal> terms[11000];
  vector<pair<int, float>> recovery[11000];
  unordered_map<string, int> words;
  string names[224];
  vector<Rule> binary[224], unary[224], byRight[224], parents[224],
      singles[224];
  set<int> posStates;
  unordered_map<uint64_t, double> counts;
  double st, sw, stopSmooth, mix;
  static uint64_t key(int h, int ht, int w, int t, int dir, int bin) {
    return (
        ((((uint64_t(h + 2) * 32 + (ht + 2)) * 16384 + w + 2) * 32 + t + 2) *
             2 +
         dir) *
            4 +
        bin + 1);
  }
  void load(string dir) {
    tokenizer.load(dir);
    ifstream in(dir + "/lx.model");
    if (!(in >> st >> sw >> stopSmooth >> mix))
      throw runtime_error("lx.model");
    string line;
    getline(in, line);
    while (getline(in, line)) {
      istringstream f(line);
      char typ;
      int a, b, c, d, e, g;
      float score;
      double val;
      string s;
      if (!(f >> typ >> a))
        throw runtime_error("LX record");
      auto state = [](int id) {
        if (id < 0 || id >= 224)
          throw runtime_error("LX state");
      };
      if (typ == 'S' || typ == 'B' || typ == 'U')
        state(a);
      if ((typ == 'W' || typ == 'F' || typ == 'T') && (a < 0 || a >= 11000))
        throw runtime_error("LX word");
      f.exceptions(ios::failbit | ios::badbit);
      if (typ == 'S') {
        getline(f, s);
        names[a] = s.substr(1);
        continue;
      }
      if (typ == 'W') {
        getline(f, s);
        words[s.substr(1)] = a;
        continue;
      }
      if (typ == 'F') {
        f >> b >> score;
        state(b);
        recovery[a].emplace_back(b, score);
        continue;
      }
      if (typ == 'B') {
        f >> b >> c >> score;
        state(b);
        state(c);
        binary[b].push_back({a, c, score});
        byRight[c].push_back({a, b, score});
        parents[a].push_back({b, c, score});
        continue;
      }
      if (typ == 'U') {
        f >> b >> score;
        state(b);
        unary[b].push_back({a, 0, score});
        singles[a].push_back({b, 0, score});
        continue;
      }
      if (typ == 'C') {
        f >> b >> c >> d >> e >> g >> val;
        if (!e && g >= 0 && b != 2)
          throw runtime_error("unsupported dependency orientation");
        counts[key(a, b, c, d, e, g)] = val;
        continue;
      }
      if (typ == 'T') {
        auto &t = terms[a].emplace_back();
        t.word = a;
        f >> t.state >> t.tag;
        state(t.state);
        posStates.insert(t.state);
        for (auto &x : t.lex) {
          f >> s;
          x = stof(s);
        }
        for (auto &stops : t.stop)
          for (auto &x : stops) {
            f >> s;
            x = stod(s);
          }
      }
    }
  }
  static int bin(int d) { return d < 2 ? d : d <= 5 ? 2 : d <= 10 ? 3 : 4; }
  double dep(const Terminal &h, const Terminal &a, bool right, int dist) const {
    auto count = [&](int i, int j, int k, int l, int d, int b) {
      auto it = counts.find(key(i, j, k, l, d, b));
      return it == counts.end() ? 0. : it->second;
    };
    auto prob = [&](int w, double smooth) {
      auto value = [&](int x, int y, int t) {
        return count(x, h.tag, y, t, right, dist != 0);
      };
      double n = value(-1, -1, -1);
      double p = n ? value(-1, w, a.tag) / n : 0.;
      return (value(h.word, w, a.tag) + smooth * p) /
             (value(h.word, -1, -1) + smooth);
    };
    double n = count(-1, -1, a.word, a.tag, 0, -1);
    double word = n ? n / count(-1, -1, -1, a.tag, 0, -1) : 1;
    double p = (mix * prob(a.word, sw) + (1 - mix) * word * prob(-1, st)) *
               (1 - exp(h.stop[right][bin(dist)]));
    return p < 1e-40 ? -INFINITY : float(log(p));
  }
#include "search.hpp"
};
struct Syntax {
  vector<double> np, perSent;
  Mean yngve, frazier;
  void add(const LX::Tree &root) {
    vector<double> values, sizes;
    double y = 0;
    auto walk = [&](auto &&self, const LX::Tree &x, int depth, double cost,
                    bool inside) -> int {
      if (getenv("NILC_LX"))
        cerr << "(" << x.label;
      if (x.children.empty()) {
        for (int k = 0; k < x.leaves; k++) {
          y += depth + k;
          values.push_back(cost);
        }
        if (getenv("NILC_LX"))
          cerr << ")";
        return x.leaves && x.label != "PNT";
      }
      int count = 0;
      bool noun = x.label == "NP";
      for (int k = 0; k < (int)x.children.size(); k++) {
        count += self(
            self, x.children[k], depth + x.children.size() - 1 - k,
            k || x.label == "ROOT" ? 0 : cost + (x.label == "S" ? 1.5 : 1.),
            inside || noun);
      }
      // NLTK counts non-punctuation subtrees of height two. A lone
      // soft hyphen becomes an empty node of height one when reread.
      // If all children are empty, their parent now has height two.
      if (count == 0 && x.label != "PNT" &&
          all_of(x.children.begin(), x.children.end(),
                 [](const LX::Tree &child) {
                   return child.children.empty() && !child.leaves;
                 }))
        count = 1;
      if (noun && !inside) {
        np.push_back(count);
        sizes.push_back(count);
      }
      if (getenv("NILC_LX"))
        cerr << ")";
      return count;
    };
    walk(walk, root, 0, 0, false);
    if (getenv("NILC_LX"))
      cerr << "\n";
    double peak = 0;
    for (size_t i = 0; i < values.size(); i++)
      peak = max(peak, values[i] + (i ? values[i - 1] : 0) +
                           (i > 1 ? values[i - 2] : 0));
    if (values.empty())
      throw runtime_error("LX tree has no leaves");
    frazier.add(peak);
    yngve.add(y / values.size());
    perSent.push_back(avg(sizes));
  }
  void publish(Result &m) {
    m["yngve"] = yngve.value();
    m["frazier"] = frazier.value();
    m["mean_noun_phrase"] = perSent.empty() ? NAN : avg(perSent);
    m["min_noun_phrase"] = np.empty() ? 0 : *min_element(np.begin(), np.end());
    m["max_noun_phrase"] = np.empty() ? 0 : *max_element(np.begin(), np.end());
    m["std_noun_phrase"] = deviation(np);
  }
};
