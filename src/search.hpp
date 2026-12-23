// Stanford's combined search orders both constituents and incomplete binary
// rules (hooks) by their PCFG and dependency estimates. Extracting the goal
// early and the work limit are observable in the resulting tree.
struct Item {
  int i, j, state, tag, sub = -1;
  double score = -INFINITY, bound = -INFINITY;
  Item *left = nullptr, *right = nullptr;
  int index = -1;
  bool registered = false;
  Item *first = nullptr, *last = nullptr, *next = nullptr;
};
#include "agenda.hpp"
struct PC {
  float in = -INFINITY, out = -INFINITY;
  short split = -1;
};
struct Span {
  array<PC, 224> data;
  vector<int> states;
};
Tree parse(vector<string> tokens) const {
#ifdef NILC_PARSER_TIMER
  ParserTimer timer;
#endif
  tokens = tokenizer.split(tokens);
  int m = tokens.size(), n = m + 1;
#ifdef NILC_PARSER_TIMER
  timer.positions = n;
#endif
  if (!m)
    return {};
  if (n > 700 && (n > 730 || !getenv("NILC_EXTENDED_LX"))) {
    if (getenv("NILC_STRICT_LX"))
      throw length_error("LX chart memory");
    return {"LIMIT", {}, 1, m};
  }
  tokens.push_back(".$.");
  vector<vector<const Terminal *>> ts(n);
  for (int i = 0; i < n; i++) {
    auto it = words.find(tokens[i]);
    int id = it == words.end() ? words.at("UNK") : it->second;
    if (terms[id].empty())
      id = words.at("UNK");
    if (terms[id].empty() || terms[id].size() > 32)
      throw runtime_error("LX tag count");
    for (auto &t : terms[id])
      ts[i].push_back(&t);
  }
  vector<Span> table(n * (n + 1) / 2);
  auto span = [&](int i, int j) -> Span & {
    return table[j * (j - 1) / 2 + i];
  };
  // For long sentences store both orientations of the chart. Scores for
  // all split points then occupy consecutive lanes for a SIMD maximum.
  const char *threshold = getenv("NILC_PACK_AT");
  const bool packed =
      n >= (threshold ? atoi(threshold) : 16) && !getenv("NILC_SCALAR_CKY");
  struct Range {
    int first = INT_MAX, last = -1;
    void add(int k) {
      first = min(first, k);
      last = max(last, k);
    }
  };
  // Store only the triangular half where start < end. lhs uses a
  // position relative to the row start and rhs an absolute split.
  auto lbase = [&](int i, int state) {
    return 224 * (i * (2 * n - i + 1) / 2) + state * (n - i);
  };
  auto rbase = [](int j, int state) {
    return 224 * (j * (j - 1) / 2) + state * j;
  };
  vector<float> lhs, rhs;
  vector<Range> lrange, rrange;
  vector<vector<int>> starts;
  if (packed) {
    int size = (n + 1) * 224;
    lhs.assign(224 * n * (n + 1) / 2, -INFINITY);
    rhs = lhs;
    lrange.resize(size);
    rrange.resize(size);
    starts.resize(n);
  }
#ifdef NILC_PARSER_TIMER
  timer.advance(1);
#endif
  for (int pass = 0; pass < 2; pass++) {
    for (int len = 1; len <= n; len++)
      for (int i = 0; i + len <= n; i++) {
        int j = i + len;
        if (j == n && i && len > 1)
          continue;
        auto &dst = span(i, j);
        auto offer = [&](int s, float value, int k) {
          auto &x = dst.data[s];
          if (value <= x.in)
            return false;
          if (!isfinite(x.in))
            dst.states.push_back(s);
          x.in = value;
          x.split = k;
          return true;
        };
        if (len == 1) {
          for (auto t : ts[i])
            offer(t->state, 2 * t->lex[i > 0], -1);
          if (pass && i < m) {
            for (auto [state, score] : recovery[ts[i].front()->word])
              offer(state, 2 * score, -1);
            for (int state : posStates)
              offer(state, -1000, -1);
          }
        }
        if (packed && len > 1 && j < n) {
          for (int left : starts[i]) {
            int a = 224 * i + left;
            auto l = lrange[a];
            for (auto r : binary[left]) {
              int b = 224 * j + r.right;
              auto range = rrange[b];
              int lo = max(l.first, range.first), hi = min(l.last, range.last);
              if (lo > hi)
                continue;
              auto x = lhs.data() + lbase(i, left);
              auto y = rhs.data() + rbase(j, r.right);
              float top = -INFINITY;
#pragma omp simd reduction(max : top)
              for (int k = lo; k <= hi; k++)
                top = max(top, (r.score + x[k - i - 1]) + y[k]);
              if (top > -1.e30f)
                offer(r.parent, top, 1);
            }
          }
        } else
          for (int k = j == n ? m : i + 1; k < j && k > i; k++) {
            auto &left = span(i, k);
            auto &right = span(k, j);
            for (auto s : left.states)
              for (auto r : binary[s]) {
                float b = right.data[r.right].in;
                if (isfinite(b))
                  offer(r.parent, r.score + left.data[s].in + b, k);
              }
          }
        bool change;
        do {
          change = false;
          for (size_t p = 0; p < dst.states.size(); p++) {
            int s = dst.states[p];
            for (auto r : unary[s])
              change |= offer(r.parent, dst.data[s].in + r.score, 0);
          }
        } while (change);
        if (packed && j < n) {
          for (int state : dst.states) {
            int a = i * 224 + state, b = j * 224 + state;
            if (lrange[a].last < 0 && !binary[state].empty())
              starts[i].push_back(state);
            lrange[a].add(j);
            rrange[b].add(i);
            lhs[lbase(i, state) + j - i - 1] = rhs[rbase(j, state) + i] =
                dst.data[state].in;
          }
        }
      }
    if (isfinite(span(0, n).data[0].in))
      break;
  }
  auto tree = [&](auto &&self, Tree &parent, int i, int j, int state,
                  const Item *edge) -> void {
    if (state == 2)
      return;
    auto &name = names[state];
    bool merge = name.starts_with('@');
    Tree node{name.substr(0, name.find('^')), {}};
    Tree &target = merge ? parent : node;
    if (edge) {
      auto go = [&](const Item *x) {
        if (x)
          self(self, target, x->i, x->j, x->state, x);
      };
      if (edge->right) {
        auto h = edge->right;
        if (j == n) {
          go(h->left);
          go(edge->left);
        } else {
          go(edge->left);
          go(h->left);
        }
      } else
        go(edge->left);
    } else {
      const auto &p = span(i, j).data[state];
      if (p.split != -1) {
        auto matches = [&](double value) {
          return isfinite(value) &&
                 abs(value - p.in) / (abs(value) + abs(p.in) + 1e-10) < 1e-5;
        };
        bool found = false;
        for (int k = i + 1; k < j && !found; k++)
          for (auto rule : parents[state]) {
            if (matches(rule.score + span(i, k).data[rule.parent].in +
                        span(k, j).data[rule.right].in)) {
              self(self, target, i, k, rule.parent, nullptr);
              self(self, target, k, j, rule.right, nullptr);
              found = true;
              break;
            }
          }
        if (!found)
          for (auto rule : singles[state]) {
            if (rule.parent != state &&
                matches(rule.score + span(i, j).data[rule.parent].in)) {
              self(self, target, i, j, rule.parent, nullptr);
              found = true;
              break;
            }
          }
        if (!found)
          throw runtime_error("PCFG backtrace");
      }
    }
    if (!merge && node.children.empty()) {
      if (tokens[i].empty())
        node.leaves = 0;
      // JFlex joins fractions with NBSP. NLTK re-splits the printed
      // terminal into multiple leaves under a single POS node.
      for (size_t k = 0; (k = tokens[i].find(" ", k)) != string::npos; k += 2)
        node.leaves++;
    }
    if (!merge)
      parent.children.push_back(move(node));
  };
  auto finish = [&](const Item *goal) {
#ifdef NILC_PARSER_TIMER
    timer.advance(5);
#endif
    Tree root;
    if (getenv("NILC_LX"))
      cerr << (goal ? goal->score : span(0, n).data[0].in) << " " << !goal
           << " ";
    if (!isfinite(span(0, n).data[0].in)) {
      root.label = "X";
      root.tokens = m;
      for (int k = 0; k < m; k++)
        root.children.push_back({"X", {}});
      return root;
    }
    tree(tree, root, 0, n, 0, goal);
    root.children.at(0).tokens = m;
    return move(root.children.at(0));
  };
  if (n > 190 || !isfinite(span(0, n).data[0].in))
    return finish(nullptr);
#ifdef NILC_PARSER_TIMER
  timer.advance(2);
#endif
  vector<bitset<224>> possible(n + 1);
  span(0, n).data[0].out = 0;
  for (int len = n; len; len--)
    for (int i = 0; i + len <= n; i++) {
      int j = i + len;
      auto &dst = span(i, j);
      if (dst.states.empty())
        continue;
      bool change;
      do {
        change = false;
        for (int s : dst.states)
          for (auto r : unary[s]) {
            auto &x = dst.data[s];
            float v = dst.data[r.parent].out + r.score;
            if (v > x.out) {
              x.out = v;
              change = true;
            }
          }
      } while (change);
      for (int s : dst.states)
        if (isfinite(dst.data[s].out))
          possible[j].set(s);
      if (packed && j < n) {
        for (int state : dst.states) {
          float out = dst.data[state].out;
          if (!isfinite(out))
            continue;
          for (auto r : parents[state]) {
            auto l = lrange[224 * i + r.parent], b = rrange[224 * j + r.right];
            int lo = max(l.first, b.first), hi = min(l.last, b.last);
            for (int k = lo; k <= hi; k++) {
              auto &x = span(i, k).data[r.parent];
              auto &y = span(k, j).data[r.right];
              if (!isfinite(x.in) || !isfinite(y.in))
                continue;
              x.out = max(x.out, r.score + y.in + out);
              y.out = max(y.out, r.score + x.in + out);
            }
          }
        }
      } else
        for (int k = j == n ? m : i + 1; k < j && k > i; k++) {
          auto &left = span(i, k);
          auto &right = span(k, j);
          for (int s : left.states)
            for (auto r : binary[s]) {
              float out = dst.data[r.parent].out;
              if (!isfinite(out))
                continue;
              auto &a = left.data[s];
              auto &b = right.data[r.right];
              if (!isfinite(b.in))
                continue;
              a.out = max(a.out, r.score + b.in + out);
              b.out = max(b.out, r.score + a.in + out);
            }
        }
    }
#ifdef NILC_PARSER_TIMER
  timer.advance(3);
#endif
  // All finite non-boundary dependencies in CINTIL are left-headed.
  // The left half-span therefore always begins at the head.
  struct Half {
    float in = -INFINITY, out = -INFINITY;
  };
  vector<vector<Half>> halves(n);
  vector<vector<float>> arcs(n * n);
  auto half = [&](int i, int tag, int j) -> Half & {
    return halves[i][tag * (n + 1) + j];
  };
  auto arc = [&](int i, int t, int k, int u) -> float & {
    return arcs[i * n + k][t * ts[k].size() + u];
  };
  auto stop = [&](int k, int u, int j) {
    return float(ts[k][u]->stop[1][bin(j - k - 1)]);
  };
  for (int i = 0; i < n; i++) {
    halves[i].resize(ts[i].size() * (n + 1));
    for (int t = 0; t < (int)ts[i].size(); t++)
      half(i, t, i + 1).in = 0;
    for (int k = i == m ? 0 : i + 1; k < (i == m ? 1 : m); k++) {
      arcs[i * n + k].resize(ts[i].size() * ts[k].size());
      for (int t = 0; t < (int)ts[i].size(); t++)
        for (int u = 0; u < (int)ts[k].size(); u++)
          arc(i, t, k, u) =
              dep(*ts[i][t], *ts[k][u], i != m, i == m ? 0 : k - i - 1);
    }
  }
  for (int i = m - 1; i >= 0; i--)
    for (int j = i + 2; j <= m; j++)
      for (int k = i + 1; k < j; k++)
        for (int t = 0; t < (int)ts[i].size(); t++)
          for (int u = 0; u < (int)ts[k].size(); u++) {
            auto &x = half(i, t, j);
            x.in = max(x.in, half(i, t, k).in + half(k, u, j).in +
                                 arc(i, t, k, u) + stop(k, u, j));
          }
  float best = -INFINITY;
  for (int t = 0; t < (int)ts[0].size(); t++) {
    auto &x = half(0, t, m);
    x.out = arc(m, 0, 0, t) + stop(0, t, m);
    best = max(best, x.out + x.in);
    half(0, t, 0).out = x.out + x.in;
  }
  if (!isfinite(best))
    return finish(nullptr);
  for (int i = 0; i < m; i++)
    for (int j = m; j > i + 1; j--)
      for (int k = i + 1; k < j; k++)
        for (int t = 0; t < (int)ts[i].size(); t++)
          for (int u = 0; u < (int)ts[k].size(); u++) {
            float v = half(i, t, j).out + arc(i, t, k, u) + stop(k, u, j);
            auto &a = half(i, t, k);
            auto &b = half(k, u, j);
            a.out = max(a.out, v + b.in);
            b.out = max(b.out, v + a.in);
            half(k, u, k).out = max(half(k, u, k).out, v + a.in + b.in);
          }
#ifdef NILC_PARSER_TIMER
  timer.advance(4);
#endif
  // ArrayHeap only moves strictly better scores. Updating in place and
  // choosing the left child on ties both affect equally scored parses.
  struct Agenda {
    vector<Item *> entries;
    static double score(Item *x) { return x->score + x->bound; }
    void place(int i, Item *x) {
      entries[i] = x;
      x->index = i;
    }
    void push(Item *x) {
      int i = x->index;
      if (i < 0) {
        i = entries.size();
        entries.push_back(x);
      }
      while (i > 0) {
        int parent = (i - 1) / 2;
        if (score(entries[parent]) >= score(x))
          break;
        place(i, entries[parent]);
        i = parent;
      }
      place(i, x);
    }
    Item *pop() {
      Item *best = entries.front();
      best->index = -1;
      Item *last = entries.back();
      entries.pop_back();
      int n = entries.size(), i = 0;
      if (n) {
        while (i * 2 + 1 < n) {
          int k = i * 2 + 1;
          if (k + 1 < n && score(entries[k + 1]) > score(entries[k]))
            ++k;
          if (score(last) >= score(entries[k]))
            break;
          place(i, entries[k]);
          i = k;
        }
        place(i, last);
      }
      return best;
    }
  } queue;
  Registry items(n);
  auto code = [](int i, int j, int s, int t, int sub = -1) {
    return ((((uint64_t(i) * 191 + j) * 224 + s) * 32 + t) * 225 + sub + 1);
  };
  auto offer = [&](int i, int j, int s, int t, int sub, double v, double bound,
                   Item *left, Item *right) {
    auto oldSize = items.size();
    auto &x =
        items.entry(code(i, j, s, t, sub) * 191 + (sub >= 0 ? left->i : 0));
    bool created = oldSize != items.size();
    if (!created && !(v > x.score + 1e-10 * (abs(v) + abs(x.score))))
      return;
    if (created)
      x = Item{i, j, s, t, sub, v, bound, left, right};
    else {
      x.score = v;
      x.left = left;
      x.right = right;
    }

    if (isfinite(v + bound))
      queue.push(&x);
  };
  auto outside = [&](int i, int j, int state, int t) -> double {
    if (j == n)
      return i == m ? double(span(i, j).data[state].out) + best : 0.;
    return double(span(i, j).data[state].out) +
           (half(i, t, i).out + half(i, t, j).out);
  };
  for (int i = 0; i < n; i++)
    for (int t = 0; t < (int)ts[i].size(); t++) {
      int s = ts[i][t]->state;
      offer(i, i + 1, s, t, -1, span(i, i + 1).data[s].in,
            outside(i, i + 1, s, t), nullptr, nullptr);
    }
  vector<array<vector<Item *>, 224>> begins(n + 1), ends(n + 1);
  auto project = [&](Item *a, Item *b, int parent, float weight) {
    int h = a->i, k = b->i, j = b->j, u = a->tag, t = b->tag;
    // Java marks a dependency half-span possible only when both its
    // inside and outside scores are finite. Even blocked hooks count
    // toward the agenda limit once inserted.
    if (!possible[j][parent] || !isfinite(half(h, u, j).out) ||
        !isfinite(half(h, u, j).in))
      return;
    double bound = outside(h, j, parent, u) + span(h, k).data[a->state].in +
                   half(h, u, k).in;
    offer(h, j, parent, u, a->state,
          b->score + weight + arc(h, u, k, t) + stop(k, t, j), bound, b,
          nullptr);
  };
  auto combine = [&](Item *a, Item *h) {
    offer(h->i, h->j, h->state, h->tag, -1, a->score + h->score,
          outside(h->i, h->j, h->state, h->tag), a, h);
  };
  while (!queue.entries.empty()) {
    auto x = queue.pop();
    int i = x->i, j = x->j, s = x->state, t = x->tag;
    if (x->sub < 0 && s == 0 && i == 0 && j == n)
      return finish(x);
    if (items.size() >= 200000)
      break;
    if (x->sub >= 0) {
      auto index =
          j == n ? code(m, n, x->sub, 0) : code(i, x->left->i, x->sub, t);
      auto head = items.get(index * 191);
      if (head) {
        if (!x->registered) {
          if (head->last)
            head->last->next = x;
          else
            head->first = x;
          head->last = x;
        }
        x->registered = true;
        combine(head, x);
      }

      continue;
    }
    for (auto hook = x->first; hook; hook = hook->next)
      combine(x, hook);
    if (j < n && !x->registered) {
      for (auto rule : binary[s])
        for (auto b : begins[j][rule.right])
          project(x, b, rule.parent, rule.score);
      ends[j][s].push_back(x);
      x->registered = true;
    }
    for (auto r : unary[s])
      if (r.parent != s)
        offer(i, j, r.parent, t, -1, x->score + r.score,
              outside(i, j, r.parent, t), x, nullptr);
    if (j == n || names[s].starts_with('@'))
      continue;
    if (i == 0 && j == m)
      for (auto r : binary[s])
        if (r.right == 2 && r.parent == 0)
          offer(0, n, 0, 0, 2,
                x->score + r.score + arc(m, 0, 0, t) + stop(0, t, m), 0, x,
                nullptr);
    for (auto r : byRight[s])
      for (auto a : ends[i][r.right])
        project(a, x, r.parent, r.score);
    auto &group = begins[i][s];
    if (find(group.begin(), group.end(), x) == group.end())
      group.push_back(x);
  }
  return finish(nullptr);
}
