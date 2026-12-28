#pragma once
#include "ptb.hpp"
#include "model_fields.hpp"
struct LX {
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
    int leaves = 1, tokens = 0, position = -1;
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
  struct Incomplete {};
  void load(const string &dir) {
    ifstream in(dir + "/lx.model");
    string line;
    ModelFields f{{}, "lx.model"};
    f.require(bool(getline(in, line)));
    f.data = line;
    st = f.number<double>();
    sw = f.number<double>();
    stopSmooth = f.number<double>();
    mix = f.number<double>();
    f.end();
    f.require(st > 0 && sw > 0 && stopSmooth > 0 && mix >= 0 && mix <= 1);
    // Pinned LX export. Word and state IDs are consecutive, in index order.
    constexpr int vocab = 10821, tags = 21;
    int states = 0, nwords = 0, nb = 0, nu = 0, nf = 0, nt = 0;
    words.reserve(vocab);
    counts.reserve(80556);
    auto state = [&] { return f.index(size(names)); };
    auto score = [&] {
      auto v = f.number<float>();
      f.require(v <= 0);
      return v;
    };
    while (getline(in, line)) {
      f.require(!in.eof() && line.size() >= 3 && line[1] == ' ');
      f.data = string_view(line).substr(2);
      switch (line[0]) {
      case 'S': {
        int a = state();
        f.require(a == states++ && f.more());
        names[a] = f.data;
        continue;
      }
      case 'W': {
        int a = f.index(vocab);
        f.require(a == nwords++ && f.more() &&
                  words.emplace(string(f.data), a).second);
        continue;
      }
      case 'F': {
        int a = f.index(vocab), b = state();
        recovery[a].emplace_back(b, score());
        ++nf;
        break;
      }
      case 'B': {
        int a = state(), b = state(), c = state();
        float p = score();
        binary[b].push_back({a, c, p});
        byRight[c].push_back({a, b, p});
        parents[a].push_back({b, c, p});
        ++nb;
        break;
      }
      case 'U': {
        int a = state(), b = state();
        float p = score();
        unary[b].push_back({a, 0, p});
        singles[a].push_back({b, 0, p});
        ++nu;
        break;
      }
      case 'C': {
        int a = f.number(), b = f.number(), c = f.number(), d = f.number();
        int e = f.index(2), g = f.number();
        double val = f.number<double>();
        f.require(a >= -1 && a < vocab && c >= -1 && c < vocab && b >= -1 &&
                  b < tags && d >= -1 && d < tags && g >= -1 && g <= 1 &&
                  (e || g < 0 || b == 2) && val > 0 &&
                  counts.emplace(key(a, b, c, d, e, g), val).second);
        break;
      }
      case 'T': {
        int a = f.index(vocab);
        auto &t = terms[a].emplace_back();
        t.word = a;
        t.state = state();
        t.tag = f.index(tags);
        posStates.insert(t.state);
        // Zero probability in a log table is a legitimate -Infinity.
        for (auto &x : t.lex) {
          x = f.number<float>(true);
          f.require(x <= 0);
        }
        f.require(isfinite(t.lex[0]) || isfinite(t.lex[1]));
        for (auto &stops : t.stop)
          for (auto &x : stops) {
            x = f.number<double>(true);
            f.require(x <= 0);
          }
        f.require(terms[a].size() <= 32);
        ++nt;
        break;
      }
      default:
        f.fail();
      }
      f.end();
    }
    f.require(in.eof() && !in.bad() && states == ssize(names) &&
              nwords == vocab && names[0] == "ROOT" && words.contains("UNK") &&
              !terms[words.at("UNK")].empty() && words.contains(".$.") &&
              nb == 902 && nu == 122 && nf == 150975 && nt == 11182 &&
              counts.size() == 80556);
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
    if (root.label != "ROOT" || root.children.empty())
      throw LX::Incomplete{};
    vector<double> values, sizes;
    double y = 0;
    auto walk = [&](auto &&self, const LX::Tree &x, int depth, double cost,
                    bool inside) -> int {
      if (getenv("NILC_LX"))
        cerr << "(" << x.label;
      if (x.children.empty()) {
        if (root.tokens &&
            (x.leaves != 1 || x.position != static_cast<int>(values.size())))
          throw LX::Incomplete{};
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
      if (noun && !inside)
        sizes.push_back(count);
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
    if (values.empty() || (root.tokens && int(values.size()) != root.tokens))
      throw LX::Incomplete{};
    np.insert(np.end(), sizes.begin(), sizes.end());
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
