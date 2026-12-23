#include "cuda.hpp"
#include <omp.h>
#include <lm/model.hh>
#include <python/score_sentence.hh>
#include "nilc/engine.hpp"
#include <bits/stdc++.h>
#include <json-c/json.h>
#include <unicode/locid.h>
#include <unicode/uchar.h>
#include <unicode/unistr.h>
#define PCRE2_CODE_UNIT_WIDTH 8
#include <pcre2.h>
namespace nilc {
using namespace std;
namespace {
#include "profile.hpp"
using J = json_object *;
J at(J o, const char *k) {
  auto v = json_object_object_get(o, k);
  if (!v)
    throw runtime_error(k);
  return v;
}
J item(J a, int i) { return json_object_array_get_idx(a, i); }
string str(J o) {
  if (!o)
    throw runtime_error("Invalid model");
  return json_object_get_string(o);
}
int num(J o) { return json_object_get_int(o); }
string lower(string_view s) {
  string r;
  icu::UnicodeString::fromUTF8(icu::StringPiece(s.data(), s.size()))
      .toLower(icu::Locale::getRoot())
      .toUTF8String(r);
  return r;
}
struct Regex {
  shared_ptr<pcre2_code> re;
  Regex(string p) {
    int err;
    size_t pos;
    re.reset(pcre2_compile((PCRE2_SPTR)p.data(), p.size(),
                           PCRE2_UTF | PCRE2_UCP, &err, &pos, nullptr),
             pcre2_code_free);
    if (!re)
      throw runtime_error(p);
    pcre2_jit_compile(re.get(), PCRE2_JIT_COMPLETE);
  }
  template <class F> void scan(const string &s, F f) const {
    unique_ptr<pcre2_match_data, decltype(&pcre2_match_data_free)> d(
        pcre2_match_data_create_from_pattern(re.get(), nullptr),
        pcre2_match_data_free);
    for (size_t i = 0; i < s.size();) {
      int n = pcre2_match(re.get(), (PCRE2_SPTR)s.data(), s.size(), i,
                          PCRE2_NO_UTF_CHECK, d.get(), nullptr);
      if (n == -1)
        return;
      if (n < 0)
        throw runtime_error("PCRE " + to_string(n));
      auto o = pcre2_get_ovector_pointer(d.get());
      f(o, n);
      i = o[1];
    }
  }
  string sub(const string &s, string_view replacement) const {
    string r;
    size_t last = 0;
    scan(s, [&](auto o, int n) {
      r.append(s, last, o[0] - last);
      last = o[1];
      for (size_t i = 0; i < replacement.size(); i++) {
        if (replacement[i] == '$') {
          int k = replacement[++i] - '0';
          if (k < n && o[k * 2] != string::npos)
            r.append(s, o[k * 2], o[k * 2 + 1] - o[k * 2]);
        } else
          r += replacement[i];
      }
    });
    r.append(s, last);
    return r;
  }
  vector<string> split(const string &s) const {
    vector<string> ret;
    scan(s, [&](auto o, int) { ret.push_back(s.substr(o[0], o[1] - o[0])); });
    return ret;
  }
};
struct Punkt {
  unordered_set<string> ab, start, coll;
  unordered_map<string, int> ortho;
  void load(J j) {
    auto fill = [](auto &a, J v) {
      for (size_t i = 0; i < json_object_array_length(v); i++)
        a.insert(str(item(v, i)));
    };
    fill(ab, at(j, "ab"));
    fill(start, at(j, "start"));
    fill(coll, at(j, "coll"));
    json_object_object_foreach(at(j, "ortho"), k, v) { ortho[k] = num(v); }
  }
  bool boundary(const vector<string> &w) const {
    static const Regex number(R"(^-?[.,]?\d[\d,.-]*\.?$)"),
        initial(R"(^[^\W\d]\.$)");
    auto type = [](const string &s) {
      return number.sub(lower(s), "##number##");
    };
    auto abbrev = [&](string s) {
      return ab.contains(s) || ab.contains(s.substr(s.rfind('-') + 1));
    };
    for (size_t i = 1; i < w.size(); i++) {
      auto &a = w[i - 1], &b = w[i];
      if (a == "!" || a == "?" || a == ".")
        return true;
      if (!a.ends_with('.'))
        continue;
      auto t = type(a), u = type(b);
      if (t.ends_with('.'))
        t.pop_back();
      if (u.size() > 1 && u.ends_with('.') &&
          u.find_first_not_of('.') != string::npos &&
          !abbrev(u.substr(0, u.size() - 1)))
        u.pop_back();
      if (coll.contains(t + " " + u))
        continue;
      bool ini = !initial.split(a).empty();
      if (ini && abbrev(t))
        continue;
      int c = ortho.contains(u) ? ortho.at(u) : 0;
      auto first = icu::UnicodeString::fromUTF8(b).char32At(0);
      bool upper = u_isUUppercase(first), yes = upper && (c & 112) && !(c & 4);
      bool no = (u_isULowercase(first) && ((c & 14) || !(c & 16))) ||
                (b.size() == 1 && string(";:,.!?").contains(b));
      if ((a.find_first_not_of('.') == string::npos || abbrev(t)) && !ini) {
        if (yes || (upper && start.contains(u)))
          return true;
        continue;
      }
      if ((ini || t == "##number##") &&
          (no || (ini && !yes && upper && !(c & 112))))
        continue;
      return true;
    }
    return false;
  }
};
using Features = array<double, 70>;
struct Network {
  vector<int> devices;
  static inline atomic<unsigned long long> nextId{1};
  unsigned long long revision = nextId++;
  unordered_map<string, int> words, suf[5];
  array<double, 35000> packed;
  vector<double> tables[7], hidden, offset, out, bias, trans;
  Features left, right;
  int rare;
  vector<string> tags;
  Features lookup(array<int, 7> keys) const {
    Features r;
    int pos = 0;
    for (int i = 0; i < 7; i++) {
      int width = i == 0 ? 50 : i == 1 ? 10 : 2;
      for (int j = 0; j < width; j++)
        r[pos++] = tables[i].at(keys[i] * width + j);
    }
    return r;
  }
  void load(J j, string path) {
    ifstream f(path, ios::binary);
    f.exceptions(ios::badbit | ios::failbit);
    auto read = [&](auto &v, int n) {
      v.resize(n);
      f.read((char *)v.data(), n * 8);
    };
    array<int, 7> l, r;
    for (int i = 0; i < 7; i++) {
      auto shape = item(at(j, "sizes"), i);
      read(tables[i], num(item(shape, 0)) * num(item(shape, 1)));
      l[i] = num(item(at(j, "left"), i));
      r[i] = num(item(at(j, "right"), i));
    }
    left = lookup(l);
    right = lookup(r);
    read(hidden, 35000);
    for (int k = 0; k < 350; k++)
      for (int j = 0; j < 100; j++)
        packed[k * 100 + j] = hidden[j * 350 + k];
    read(offset, 100);
    read(out, 2600);
    read(bias, 26);
    read(trans, 702);
    rare = num(at(j, "rare"));
    json_object_object_foreach(at(j, "words"), k, v) { words[k] = num(v); }
    for (int i = 0; i < 5; i++) {
      json_object_object_foreach(at(at(j, "suffix"), to_string(i + 1).c_str()),
                                 s, id) {
        suf[i][s] = num(id);
      }
    }
    for (int i = 0; i < 26; i++)
      tags.push_back(str(item(at(j, "tags"), i)));
  }
  Features convert(string token) const {
    auto w = lower(token);
    for (char &c : w)
      if (c >= '0' && c <= '9')
        c = '9';
    array<int, 7> keys{};
    keys[0] = words.contains(w) ? words.at(w) : rare;
    auto u = icu::UnicodeString::fromUTF8(token);
    bool letter = false, lo = false, up = false, tailLo = false, tailUp = false;
    for (int i = 0; i < u.length();) {
      auto c = u.char32At(i);
      letter |= u_isalpha(c);
      lo |= u_isULowercase(c);
      up |= u_isUUppercase(c);
      if (i) {
        tailLo |= u_isULowercase(c);
        tailUp |= u_isUUppercase(c);
      }
      i += U16_LENGTH(c);
    }
    keys[1] = !letter     ? 2
              : lo && !up ? 0
              : u.countChar32() == 1 ||
                      (u_isUUppercase(u.char32At(0)) && tailLo && !tailUp)
                  ? 1
                  : 3;
    for (int i = 0; i < 5 && i + 1 < u.countChar32(); i++) {
      string suffix;
      u.tempSubString(u.moveIndex32(u.length(), -i - 1)).toUTF8String(suffix);
      static const Regex digit(R"(\d)");
      suffix = lower(digit.sub(suffix, "9"));
      if (suf[i].contains(suffix))
        keys[2 + i] = suf[i].at(suffix);
    }
    return lookup(keys);
  }
  void features(vector<double> &x, const vector<string> &w) const {
    auto add = [&](const Features &f) {
      x.insert(x.end(), f.begin(), f.end());
    };
    add(left);
    add(left);
    for (auto &s : w)
      add(convert(s));
    add(right);
    add(right);
  }
  void dense_cpu(const double *x, double *result) const {
    alignas(64) double h[100]{};
    for (int k = 0; k < 350; k++) {
#pragma omp simd
      for (int j = 0; j < 100; j++)
        h[j] += packed[k * 100 + j] * x[k];
    }
    for (int j = 0; j < 100; j++)
      h[j] = clamp(h[j] + offset[j], -1., 1.);
    for (int j = 0; j < 26; j++)
      result[j] = inner_product(out.data() + 100 * j,
                                out.data() + 100 * j + 100, h, 0.) +
                  bias[j];
  }
  vector<int> decode(size_t n, const double *x, const double *scores) const {
    if (!n)
      return {};
    vector<array<int, 26>> back(n);
    array<double, 26> prev{}, cur{};
    for (size_t i = 0; i < n; i++) {
      alignas(64) double cpu[26];
      if (!scores)
        dense_cpu(x + i * 70, cpu);
      for (int j = 0; j < 26; j++) {
        double best = n == 1 ? 0. : trans[676 + j];
        if (i) {
          best = -INFINITY;
          for (int k = 0; k < 26; k++) {
            double score = prev[k] + trans[k * 26 + j];
            if (score > best) {
              best = score;
              back[i][j] = k;
            }
          }
        }
        cur[j] = best + (scores ? scores[i * 26 + j] : cpu[j]);
      }
      prev = cur;
    }
    vector<int> labels(n);
    labels.back() = max_element(prev.begin(), prev.end()) - prev.begin();
    for (size_t i = n - 1; i > 0; i--)
      labels[i - 1] = back[i][labels[i]];
    return labels;
  }
  // Each input has its own two left and right padding vectors. Discard
  // the inter-sentence windows and restart the Viterbi path at every offset.
  vector<vector<int>> predict(const vector<vector<string>> &group) const {
    Detail::Lap lap(detail);
    vector<double> x;
    size_t positions = 0;
    for (auto &words : group)
      positions += words.size() + 4;
    x.reserve(positions * 70);
    for (auto &words : group)
      features(x, words);
    lap.mark(Detail::Features);
    vector<double> scores;
    if (positions > 4 && (!devices.empty() || getenv("NILC_PACK_NLP"))) {
      scores.resize((positions - 4) * 26);
#ifdef NILC_CUDA
      if (!devices.empty())
        dense_cuda(devices[omp_get_thread_num() % devices.size()], revision,
                   packed.data(), offset.data(), out.data(), bias.data(),
                   x.data(), scores.data(), positions - 4);
      else
#endif
        for (size_t i = 0; i < positions - 4; i++)
          dense_cpu(x.data() + 70 * i, scores.data() + 26 * i);
    }
    lap.mark(Detail::Dense);
    vector<vector<int>> labels;
    size_t pos = 0;
    for (auto &words : group) {
      labels.push_back(
          decode(words.size(), x.data() + 70 * pos,
                 scores.empty() ? nullptr : scores.data() + 26 * pos));
      pos += words.size() + 4;
    }
    lap.mark(Detail::Decode);
    return labels;
  }
};
} // namespace
#include "stats.hpp"
#include "extra.hpp"
#include "dependency.hpp"
#include "lx.hpp"
struct Model {
  mutable array<atomic<double>, 6> seconds{};
  mutable atomic<size_t> hits = 0, skipped = 0, total = 0;
  bool measure = getenv("NILC_TIMING");
  ~Model() {
    if (measure) {
      cerr << "worker_seconds";
      int i = 0;
      for (auto key : {"text", "kenlm", "nlpnet", "lx", "malt", "metrics"})
        cerr << " " << key << "=" << seconds[i++].load();
      cerr << " hits=" << hits << " skipped=" << skipped << " trees=" << total
           << "\n";
    }
    if (skipped)
      cerr << "LX omitted " << skipped << " sentences above chart capacity\n";
  }
  void parse(const vector<string> &tokens, Syntax &syntax,
             Diagnostics &audit) const {
    if (tokens.empty())
      return;
    struct Cache {
      unsigned long long revision{};
      unordered_map<string, LX::Tree> data;
      size_t bytes = 0;
    };
    thread_local Cache cache;
    if (cache.revision != net.revision || cache.bytes > 8 * 1024 * 1024) {
      cache.data.clear();
      cache.bytes = 0;
      cache.revision = net.revision;
    }
    string key;
    for (auto &token : tokens) {
      key += token;
      key += ' ';
    }
    if (measure)
      total++;
    auto observe = [&](const LX::Tree &tree) {
      audit.lx_max_tokens = max(audit.lx_max_tokens, uint32_t(tree.tokens));
      audit.lx_trees += !tree.children.empty();
      audit.lx_omitted += tree.label == "LIMIT";
    };
    if (auto it = cache.data.find(key); it != cache.data.end()) {
      if (measure)
        hits++;
      observe(it->second);
      syntax.add(it->second);
      return;
    }
    auto tree = lx.parse(tokens);
    observe(tree);
    if (tree.children.empty()) {
      if (tree.label == "LIMIT")
        skipped++;
      return;
    }
    syntax.add(tree);
    if (tokens.size() <= 180 && !getenv("NILC_NO_CACHE")) {
      cache.bytes += key.size() + tokens.size() * 300 + 512;
      cache.data.emplace(move(key), move(tree));
    }
  }
  Profile profile;
  Malt malt;
  LX lx;
  unique_ptr<lm::base::Model> language;
  Lexicon lex;
  Network net;
  Punkt pt, en;
  vector<pair<string, string>> replaces;
  vector<pair<Regex, string>> rules;
  // Mirror the greedy capture and lazy closing match without regex
  // backtracking.
  static string strip(const string &s) {
    static const Regex special(R"((?s)\[...\]|\(\)|•|<)");
    string result;
    size_t prev = 0;
    special.scan(s, [&](auto o, int) {
      size_t i = o[0];
      if (i < prev)
        return;
      result.append(s, prev, i - prev);
      prev = o[1];
      if (s[i] != '<')
        return;
      size_t end = s.find('>', i + 1);
      if (end == string::npos) {
        result += '<';
        return;
      }
      prev = end + 1;
      size_t best = 0;
      for (size_t j = s.find("</", prev); j != string::npos;
           j = s.find("</", j + 2)) {
        for (size_t k = 0; i + 1 + k < j && j + 2 + k < s.size() &&
                           s[i + 1 + k] == s[j + 2 + k];
             k++) {
          if (s[i + 1 + k] == '>' && k + 1 > best) {
            best = k + 1;
            prev = j + 2 + best;
          }
        }
      }
    });
    return result.append(s, prev);
  }
  Regex trim{R"(^\s+|\s+$)"}, space{R"(\S+)"},
      realign{R"(^["')\]}]+?(?:\s+|(?=--)|$))"}, dash{R"(^[—–―-]+$)"};
  Regex end{""}, word{""};
  Model(string dir, vector<int> devices, Profile p) : profile(p) {
#ifndef NILC_CUDA
    if (!devices.empty())
      throw runtime_error("CUDA disabled at build time");
#endif
    net.devices = move(devices);
    unique_ptr<json_object, decltype(&json_object_put)> doc(
        json_object_from_file((dir + "/config.json").c_str()), json_object_put);
    auto j = doc.get();
    if (!j)
      throw runtime_error("Missing model config");
    lex.load(dir);
    if (profile == Profile::full) {
      malt.load(dir);
      lx.load(dir);
    }
    language.reset(lm::ngram::LoadVirtual((dir + "/lm.bin").c_str()));
    net.load(j, dir + "/weights");
    pt.load(at(j, "pt"));
    en.load(at(j, "en"));
    end = Regex(str(at(j, "end")));
    word = Regex(str(at(j, "word")));
    for (auto name : {"repls", "rules"}) {
      auto a = at(j, name);
      for (size_t i = 0; i < json_object_array_length(a); i++) {
        auto pair = item(a, i);
        auto p = str(item(pair, 0)), r = str(item(pair, 1));
        if (string(name) == "repls")
          replaces.emplace_back(p, r);
        else
          rules.emplace_back(Regex(p.empty() ? "(?!)" : p), r);
      }
    }
  }
  vector<string> sentences(const string &s, const Punkt &p) const {
    vector<string> result;
    size_t start = 0, prior = 0, at = 0, stop = 0, next = 0, after = 0;
    auto flush = [&] {
      if (!stop || stop <= start ||
          !p.boundary(word.split(s.substr(prior, after - prior))))
        return;
      auto tail = s.substr(next, min(s.size() - next, size_t(128)));
      realign.scan(tail, [&](auto o, int) {
        stop = next;
        next += o[1];
        stop += tail.substr(0, o[1]).find_last_not_of(" \n\t\r") + 1;
      });
      result.push_back(s.substr(start, stop - start));
      start = next;
    };
    end.scan(s, [&](auto o, int n) {
      auto pos = s.substr(at, o[0] - at).find_last_of(" \t\r\n\v\f");
      size_t base = (pos != string::npos && pos) ? at + pos + 1 : prior;
      if (at <= base)
        flush();
      prior = base;
      at = o[0];
      stop = o[1];
      after = o[3];
      next = n >= 3 ? o[4] : stop;
    });
    flush();
    if (start < s.size())
      result.push_back(s.substr(start));
    return result;
  }
  Result analyze(string raw, Diagnostics &audit) const {
    if (getenv("NILC_TRACE"))
      cerr << "DOC\n";
    double last = measure ? omp_get_wtime() : 0;
    auto mark = [&](int stage) {
      if (measure) {
        double now = omp_get_wtime();
        seconds[stage].fetch_add(now - last, memory_order_relaxed);
        last = now;
      }
    };
    Stats stats;
    Extra extra;
    Mean entropy;
    Mean dependencies;
    Syntax syntax;
    static const Regex quotes("``"), nums(R"(\d+([,.]\d*)?)"),
        parens(R"(\(.*?\))"), invalid(R"([^\x{0}-\x{FF}]|(?!(?:%))\p{P})"),
        spaces(R"([ \t]+)");
    if (raw.size() > INT_MAX)
      throw length_error("document too large");
    for (int32_t i = 0, n = raw.size(); i < n;) {
      UChar32 cp;
      U8_NEXT(raw.data(), i, n, cp);
      if (cp < 0)
        throw invalid_argument("UTF-8");
    }
    auto text = strip(raw);
    for (auto &[a, b] : replaces) {
      size_t i = 0;
      while ((i = text.find(a, i)) != string::npos) {
        text.replace(i, a.size(), b);
        i += b.size();
      }
    }
    double paragraphs = 0, ns = 0, n = 0, verbs = 0, nouns = 0, adj = 0,
           adv = 0, pro = 0, cw = 0, fw = 0;
    static const Regex newlines(R"(\n{2,})");
    text = newlines.sub(text, "\n");
    istringstream lines(text);
    string line;
    vector<vector<string>> group;
    vector<bool> closeParagraph;
    size_t positions = 0;
    bool batchNlp = !net.devices.empty() || getenv("NILC_PACK_NLP");
    auto flush = [&]() {
      if (group.empty())
        return;
      auto tagged = net.predict(group);
      mark(2);
      for (size_t idx = 0; idx < group.size(); idx++) {
        auto &tokens = group[idx];
        auto &labels = tagged[idx];
        if (profile == Profile::full) {
          parse(tokens, syntax, audit);
          mark(3);
          dependencies.add(malt.distance(tokens));
          mark(4);
        }
        extra.sentence(lex, tokens, labels, net.tags);
        if (getenv("NILC_TRACE")) {
          cerr << "S\n";
          for (size_t j = 0; j < tokens.size(); j++)
            cerr << tokens[j] << " "
                 << ((tokens[j] == "&" || !dash.split(tokens[j]).empty())
                         ? "PU"
                         : net.tags[labels[j]])
                 << "\n";
        }
        Detail::Lap lap(detail);
        for (size_t i = 0; i < labels.size(); i++) {
          auto &tag = net.tags[labels[i]];
          if (tag == "PU" || tokens[i] == "&" || !dash.split(tokens[i]).empty())
            continue;
          n++;
          bool v = tag == "V" || tag == "PCP" || tag == "VAUX",
               noun = tag == "N" || tag == "NPROP", a = tag == "ADJ",
               ad = tag == "ADV" || tag == "PREP+ADV" || tag == "PDEN",
               pron = tag.contains("PRO") && !noun;
          verbs += v;
          nouns += noun;
          adj += a;
          adv += ad;
          pro += pron;
          bool c = v || noun || a || ad;
          cw += c;
          bool f = pron || tag.starts_with("PREP") || tag == "ART" ||
                   tag == "NUM" || tag == "KS" || tag == "KC" || tag == "IN" ||
                   tag.starts_with("ADV-KS");
          fw += f;
          extra.add(lex, tokens[i], tag, noun, pron, c);
          stats.add(lex, lower(tokens[i]), tag, v, noun, a, ad, pron, c, f);
        }
        lap.mark(Detail::Words);
        stats.finish(tokens.size());
        extra.finish();
        if (closeParagraph[idx])
          extra.lsa.close();
        lap.mark(Detail::Finish);
        mark(5);
      }
      group.clear();
      closeParagraph.clear();
      positions = 0;
    };
    while (getline(lines, line)) {
      line = trim.sub(line, "");
      if (line.empty())
        continue;
      paragraphs++;
      auto parts = sentences(line, pt);
      for (auto &sent : parts) {
        ns++;
        mark(0);
        auto clean = trim.sub(
            spaces.sub(
                invalid.sub(
                    parens.sub(nums.sub(quotes.sub(sent, "\""), "<NUM>"), " "),
                    " "),
                " "),
            "");
        if (!clean.empty())
          entropy.add(-1. / icu::UnicodeString::fromUTF8(clean).countChar32() *
                      lm::base::ScoreSentence(language.get(), clean.c_str()));
        mark(1);
        vector<string> tokens;
        for (auto t : sentences(sent, en)) {
          int idx = 0;
          for (auto &[r, repl] : rules) {
            if (idx++ == 17)
              t = " " + t + " ";
            else
              t = r.sub(t, repl);
          }
          for (auto &token : space.split(t))
            tokens.push_back(move(token));
        }
        mark(0);
        positions += tokens.size() + 4;
        group.push_back(move(tokens));
        closeParagraph.push_back(&sent == &parts.back());
        if (!batchNlp || positions >= 2048)
          flush();
      }
      if (parts.empty()) {
        flush();
        extra.lsa.close();
      }
    }
    flush();
    auto div = [](double x, double y) { return y ? x / y : 0.; };
    Result m = {{"paragraphs", paragraphs},
                {"sentences", ns},
                {"words", n},
                {"words_per_sentence", div(n, ns)},
                {"sentences_per_paragraph", div(ns, paragraphs)},
                {"verbs", div(verbs, n)},
                {"adverbs", div(adv, n)},
                {"noun_ratio", div(nouns, n)},
                {"adjective_ratio", div(adj, n)},
                {"pronoun_ratio", div(pro, n)},
                {"content_words", div(cw, n)},
                {"function_words", div(fw, n)},
                {"content_density", div(cw, fw)},
                {"ratio_function_to_content_words", div(fw, cw)}};
    static const Regex sub(R"((?s)<subtitle>.*?</subtitle>)");
    m["subtitles"] = div(sub.split(raw).size(), ns);
    Detail::Lap lap(detail);
    stats.publish(m);
    lap.mark(Detail::StatsPublish);
    m["cross_entropy"] = entropy.value();
    if (profile == Profile::full) {
      m["dep_distance"] = dependencies.value();
      syntax.publish(m);
    }
    extra.publish(m, lex, stats, text);
    lap.mark(Detail::ExtraPublish);
    for (auto &[k, v] : m) {
      if ((k.ends_with("_std") && k.starts_with("lsa_")) ||
          k == "personal_pronouns" || k == "mean_noun_phrase" ||
          k == "std_noun_phrase" || k == "lsa_span_mean" ||
          k.contains("diversity") || k == "ttr" || k.ends_with("_min") ||
          k.ends_with("_max") || k.ends_with("_standard_deviation")) {
        v = nearbyint(v * 1e5) / 1e5;
        continue;
      }
      char buf[64];
      auto r = to_chars(buf, buf + 64, v, chars_format::fixed, 5);
      from_chars(buf, r.ptr, v);
    }
    lap.mark(Detail::Round);
    mark(5);
    detail.write(raw.size(),ns,extra.tokens);
    return m;
  }
};
Engine::Engine(string dir, vector<int> devices, Profile p)
    : model(make_shared<Model>(dir, move(devices), p)) {}
vector<Result> Engine::process_batch(const vector<string> &texts,
                                     vector<Diagnostics> *diagnostics) const {
  if (diagnostics)
    diagnostics->assign(texts.size(), {});
  vector<Result> ret(texts.size());
  vector<exception_ptr> err(texts.size());
  vector<size_t> order(texts.size());
  iota(order.begin(), order.end(), 0);
  if (!getenv("NILC_TRACE") && !getenv("NILC_LX") && !getenv("NILC_MALT"))
    stable_sort(order.begin(), order.end(), [&](size_t a, size_t b) {
      return texts[a].size() > texts[b].size();
    });
#pragma omp parallel for schedule(dynamic, 1)
  for (size_t j = 0; j < texts.size(); j++) {
    auto i = order[j];
    try {
      Diagnostics local;
      ret[i] =
          model->analyze(texts[i], diagnostics ? (*diagnostics)[i] : local);
    } catch (...) {
      err[i] = current_exception();
    }
  }
  for (auto &e : err)
    if (e)
      rethrow_exception(e);
  return ret;
}
} // namespace nilc
