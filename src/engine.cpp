#if defined(__AVX512F__)
#include <immintrin.h>
#endif
#ifdef NILC_CUDA
#include <future>
#endif
#include "byte_set.hpp"
#include "cuda.hpp"
#include "gpu_pairs.hpp"
#ifdef NILC_APPLE_MOMENTS
#include "moment_apple.hpp"
#endif
#include "gpu_pool.hpp"
#include "gpu_span.hpp"
#include "gram.hpp"
#include "gpu_gram.hpp"
#include "conditioning.hpp"
#include <omp.h>
#include <lm/model.hh>
#include <python/score_sentence.hh>
#include "nilc/engine.hpp"
#include "index.hpp"
#include "rounding.hpp"
#include "standard.hpp"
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
#include "latin.hpp"
string lower(string_view s) {
  string r(s);
  if (Latin::fold(r))
    return r;
  r.clear();
  icu::UnicodeString::fromUTF8(icu::StringPiece(s.data(), s.size()))
      .toLower(icu::Locale::getRoot())
      .toUTF8String(r);
  return r;
}
#include "regex.hpp"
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
#include "network.hpp"
#include "penn.hpp"
#include "normalizer.hpp"
#include "clean.hpp"
#include "markup.hpp"
} // namespace
#include "tag.hpp"
#include "stats.hpp"
#include "extra.hpp"
#include "query_errors.hpp"
namespace {
#include "prepared.hpp"
#include "embedding_batch.hpp"
} // namespace
#include "run_checks.hpp"
#include "span_queue.hpp"
#include "dependency.hpp"
#include "lx.hpp"
struct Model {
  mutable array<atomic<double>, 6> seconds{};
  mutable atomic<double> check_seconds{0};
  mutable atomic<size_t> hits = 0, skipped = 0, total = 0;
  bool referenceSpan;
  bool measure = getenv("NILC_TIMING");
  bool verifyText = getenv("NILC_VERIFY_TEXT");
  ~Model() {
    if (measure) {
      cerr << "worker_seconds";
      int i = 0;
      for (auto key : {"text", "kenlm", "nlpnet", "lx", "malt", "metrics"})
        cerr << " " << key << "=" << seconds[i++].load();
      cerr << " run_check_wall=" << check_seconds.load();
      cerr << " hits=" << hits << " skipped=" << skipped << " trees=" << total
           << "\n";
    }
    if (skipped)
      cerr << "LX omitted " << skipped << " sentences above chart capacity\n";
  }
  void parse(const vector<string> &input, Syntax &syntax,
             Diagnostics &audit) const {
    if (input.empty())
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
    auto join = [](const vector<string> &words) {
      string key;
      for (auto &word : words) {
        key += word;
        key += ' ';
      }
      return key;
    };
    auto key = join(input);
    auto split = PTB::split(key);
    const auto &tokens = split ? *split : input;
    if (split)
      key = join(tokens);
    if (measure)
      total++;
    // A cache hit must satisfy the same alignment and coverage checks.
    audit.lx_max_tokens = max(audit.lx_max_tokens, uint32_t(tokens.size()));
    auto accept = [&](const LX::Tree &tree) {
      if (tree.tokens != int(tokens.size()))
        throw LX::Incomplete{};
      syntax.add(tree);
      ++audit.lx_trees;
    };
    const bool useCache = tokens.size() <= 180 && !getenv("NILC_NO_CACHE");
    try {
      // A nonempty Penn sentence that loses every token has no LX tree.
      if (tokens.empty())
        throw LX::Incomplete{};
      if (useCache) {
        if (auto it = cache.data.find(key); it != cache.data.end()) {
          if (measure)
            hits++;
          accept(it->second);
          return;
        }
      }
      auto tree = lx.parse(tokens);
      if (tree.label == "LIMIT") {
        ++audit.lx_omitted;
        skipped++;
        return;
      }
      accept(tree);
      if (useCache) {
        cache.bytes += key.size() + tokens.size() * 300 + 512;
        cache.data.emplace(move(key), move(tree));
      }
    } catch (const LX::Incomplete &) {
      if (getenv("NILC_STRICT_LX"))
        throw runtime_error("Incomplete LX tree");
      ++audit.lx_incomplete;
    }
  }
  Profile profile;
  Malt malt;
  LX lx;
  unique_ptr<lm::base::Model> language;
  grams::GramModel trigrams;
  vector<shared_ptr<grams::GramDevice>> gramDevices;
  int gramMode = 0;
  bool verifyGram = getenv("NILC_VERIFY_GRAM");
  bool pool = false;
  vector<shared_ptr<PoolDevice>> poolDevices;
  size_t poolMinimum = 0;
  Lexicon lex;
  Network net;
  Prepared::Common common;
  vector<PartOfSpeech> classes;
  vector<shared_ptr<PairDevice>> pairDevices;
  vector<shared_ptr<SpanDevice>> spanDevices;
  Punkt pt;
  Normalizer normalizer;
  Penn penn;
  Regex trim{R"(^\s+|\s+$)"}, realign{R"(^["')\]}]+?(?:\s+|(?=--)|$))"},
      dash{R"(^[—–―-]+$)"};
  Regex end{""}, word{""};
  Model(string dir, vector<int> devices, Profile p, const string &index,
        SpanSolver solver, ExperimentalObliques experiment)
      : referenceSpan(solver == SpanSolver::reference ||
                      getenv("NILC_SOLVE_ALL")),
        profile(p) {
    // Core defaults apply to both the CLI and the library. Do not set
    // process-wide environment variables when constructing a model.
    const bool core = profile == Profile::core;
    auto enabled = [core](const char *name) {
      const char *value = getenv(name);
      return value ? string_view(value) != "0" : core;
    };
    pool = enabled("NILC_POOL");
#ifndef NILC_CUDA
    if (!devices.empty())
      throw runtime_error("CUDA disabled at build time");
#endif
#ifdef NILC_CUDA
    net.mixed = enabled("NILC_CUDA_FLOAT");
    if (auto *threshold = getenv("NILC_CUDA_QR");
        !referenceSpan && threshold && stoul(threshold))
      for (int id : devices)
        spanDevices.push_back(make_span(id));
    const auto *threshold = getenv("NILC_CUDA_PAIRS");
    size_t limit = threshold ? stoul(threshold) : core ? 64 : 0;
    if (limit > 0)
      for (int id : devices)
        pairDevices.push_back(make_pairs(id, max(size_t(2), limit)));
#endif
    unique_ptr<json_object, decltype(&json_object_put)> doc(
        json_object_from_file((dir + "/config.json").c_str()), json_object_put);
    auto j = doc.get();
    if (!j)
      throw runtime_error("Missing model config");
    lex.mesoclisis = experiment == ExperimentalObliques::mesoclisis ||
                     experiment == ExperimentalObliques::both;
    lex.infinitive = experiment == ExperimentalObliques::infinitive ||
                     experiment == ExperimentalObliques::both;
    lex.load(dir, index, core);
#ifdef NILC_CUDA
    if (auto *v = getenv("NILC_CUDA_POOL"); v && (poolMinimum = stoul(v))) {
      if (!lex.index.compact || devices.empty())
        throw invalid_argument(
            "CUDA pooling requires NILC_COMPACT_LSA=1 and CUDA devices");
      vector<future<shared_ptr<PoolDevice>>> uploads;
      for (int id : devices)
        uploads.push_back(async(launch::async, [this, id] {
          return upload_pool(id, lex.index.compact.get(),
                             lex.index.vectorCount);
        }));
      for (auto &f : uploads)
        poolDevices.push_back(f.get());
    }
#endif
    if (profile == Profile::full) {
      malt.load(dir);
      lx.load(dir);
    }
    if (core)
      gramMode = devices.empty() ? 2 : 3;
    if (auto *m = getenv("NILC_GRAM")) {
      gramMode = stoi(m);
      if (gramMode < 0 || gramMode > 3)
        throw invalid_argument("unknown trigram mode");
    }
    // Keep the Linux prefault behavior. On systems without MAP_POPULATE
    // let the reader fault in only the pages it uses. This also avoids
    // a redundant heap copy when the optimized scorer maps its own tables.
    lm::ngram::Config config;
    config.load_method = util::POPULATE_OR_LAZY;
    language.reset(lm::ngram::LoadVirtual((dir + "/lm.bin").c_str(), config));
    if (gramMode)
      trigrams.load(dir + "/lm.bin", *language);
    if (gramMode == 3) {
      if (devices.empty())
        throw invalid_argument("NILC_GRAM=3 requires a CUDA device");
#ifdef NILC_CUDA
      vector<future<shared_ptr<grams::GramDevice>>> uploads;
      for (int id : devices)
        uploads.push_back(async(launch::async, [this, id] {
          return grams::upload_grams(id, trigrams.data);
        }));
      for (auto &f : uploads)
        gramDevices.push_back(f.get());
#endif
    }
    if (!getenv("NILC_CPU_NLP") ||
        (pairDevices.empty() && spanDevices.empty() && gramDevices.empty() &&
         poolDevices.empty()))
      net.devices = move(devices);
    net.load(j, dir + "/weights");
    const auto *frequent = getenv("NILC_FREQUENT");
    common.build(net, lex, frequent ? stoul(frequent) : core ? 131072 : 0);
    for (const auto &t : net.tags)
      classes.emplace_back(t);
    pt.load(at(j, "pt"));
    end = Regex(str(at(j, "end")));
    word = Regex(str(at(j, "word")));
    for (auto name : {"repls", "rules"}) {
      auto a = at(j, name);
      for (size_t i = 0; i < json_object_array_length(a); i++) {
        auto pair = item(a, i);
        auto p = str(item(pair, 0)), r = str(item(pair, 1));
        if (string(name) == "repls")
          normalizer.rules.emplace_back(p, r);
        else
          penn.add(p, r);
      }
    }
    normalizer.build();
  }
  template <class F>
  void sentences(string_view s, string_view original, const Punkt &p,
                 F emit) const {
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
      emit(s.substr(start, stop - start));
      start = next;
    };
    end.scan(s, [&](auto o, int n) {
      // Unlike its regular expressions, Punkt explicitly uses Python's
      // six-character string.whitespace in _get_last_whitespace_index.
      auto pos = original.substr(at, o[0] - at).find_last_of(" \t\r\n\v\f");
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
      emit(s.substr(start));
  }
  // A batch owns the input views. Document storage stays at a fixed
  // address from normalization through KenLM and the last feature.
  struct Document {
    string_view raw;
    string text;
    bool hasNul = false;
    vector<string_view> original;
    vector<size_t> ends;
    Mean entropy;
  };
  void prepare(Document &doc, vector<vector<string>> &group) const {
    Detail::Lap phase(detail);
    auto &raw = doc.raw;
    if (raw.size() > INT_MAX)
      throw length_error("document too large");
    bool pythonSpaces = false;
    for (int32_t i = 0, n = raw.size(); i < n;) {
      UChar32 cp;
      U8_NEXT(raw.data(), i, n, cp);
      if (cp < 0)
        throw invalid_argument("UTF-8");
      if (cp < 32) {
        pythonSpaces |= cp >= 28;
        doc.hasNul |= cp == 0;
      }
    }
    auto &text = doc.text;
    text = normalizer.apply(Markup::strip(raw));
    static const Regex newlines(R"(\n{2,})");
    if (text.contains("\n\n"))
      text = newlines.sub(text, "\n");
    // Python treats the four ASCII information separators as whitespace
    // for strip(), regex boundaries and split(). Preserve the original
    // bytes in doc.text for KenLM. Each substitution preserves offsets.
    string scratch;
    string_view segmented = text;
    if (pythonSpaces) {
      scratch = text;
      for (char &c : scratch)
        if (c >= 28 && c <= 31)
          c = '\t';
      segmented = scratch;
    }
    phase.mark(Detail::Normalize);
    size_t pos = 0;
    while (pos < text.size()) {
      auto last = text.find('\n', pos);
      auto part = segmented.substr(pos, last - pos);
      pos = last == string::npos ? text.size() : last + 1;
      auto line = part;
      constexpr string_view spaces = " \t\r\v\f";
      while (!line.empty() && spaces.contains(line.front()))
        line.remove_prefix(1);
      while (!line.empty() && spaces.contains(line.back()))
        line.remove_suffix(1);
      if (!line.empty() && ((line.front() | line.back()) & 128)) {
        size_t left = 0, right = line.size();
        trim.scan(line, [&](auto o, int) {
          if (!o[0])
            left = o[1];
          else
            right = o[0];
        });
        line = line.substr(left, right - left);
      }
      if (verifyText && line != trim.sub(part, ""))
        throw logic_error("line trimming mismatch");
      if (line.empty())
        continue;
      auto original = [&](string_view part) {
        return string_view(text).substr(part.data() - segmented.data(), part.size());
      };
      sentences(line, original(line), pt, [&](string_view sent) {
        auto &tokens = group.emplace_back();
        // Punkt has already segmented the Portuguese sentence.
        phase.mark(Detail::Segment);
        penn.append(sent, tokens);
        phase.mark(Detail::Tokenize);
        doc.original.push_back(original(sent));
      });
      doc.ends.push_back(doc.original.size());
    }
    phase.mark(Detail::Segment);
  }
  void score(Document &doc) const {
    Detail::Lap lap(detail);
    for (auto &sent : doc.original) {
      auto clean = Clean::apply(sent);
      if (verifyText && clean != Clean::reference(sent))
        throw logic_error("KenLM input mismatch");
      lap.mark(Detail::Clean);
      if (clean.characters) {
        auto input = clean.text.c_str();
        auto original = [&]() {
          return lm::base::ScoreSentence(language.get(), input);
        };
        float prob =
            gramMode ? trigrams.score(input, gramMode == 2) : original();
        if (verifyGram && grams::bits(prob) != grams::bits(original()))
          throw logic_error("trigram verification");
        doc.entropy.add(-1. / clean.characters * prob);
      }
      lap.mark(Detail::Score);
    }
  }
  void scoreBatch(span<Document> docs) const {
    auto host = [&] {
      for (auto &doc : docs)
        score(doc);
    };
    if (gramDevices.empty())
      return host();
    Detail::Lap lap(detail);
    struct Row {
      Mean *mean;
      size_t characters;
      float reference;
    };
    thread_local vector<grams::Key> keys;
    thread_local vector<grams::Sentence> sentences;
    thread_local vector<Row> rows;
    thread_local vector<float> result;
    keys.clear();
    sentences.clear();
    rows.clear();
    for (auto &doc : docs) {
      for (auto &sent : doc.original) {
        auto clean = Clean::apply(sent);
        if (verifyText && clean != Clean::reference(sent))
          throw logic_error("KenLM input mismatch");
        if (!clean.characters)
          continue;
        auto input = clean.text.c_str();
        int begin = keys.size();
        keys.push_back(trigrams.start);
        grams::GramModel::hash(input, keys);
        keys.push_back(trigrams.end);
        // No row has been published yet. Oversize jobs can be safely
        // recalculated in full without dividing any sentence.
        if (keys.size() > grams::GramDevice::capacity)
          return host();
        rows.push_back({&doc.entropy, clean.characters,
                        verifyGram
                            ? lm::base::ScoreSentence(language.get(), input)
                            : 0.f});
        sentences.push_back({begin, int(keys.size()) - begin});
      }
    }
    lap.mark(Detail::Clean);
    if (rows.empty())
      return;
    auto &gpu = gramDevices[omp_get_thread_num() % gramDevices.size()];
    result.resize(rows.size());
    gpu->evaluate(keys.data(), keys.size(), sentences.data(), sentences.size(),
                  result.data());
    for (size_t i = 0; i < rows.size(); i++) {
      auto &r = rows[i];
      if (verifyGram && grams::bits(result[i]) != grams::bits(r.reference))
        throw logic_error("CUDA trigram verification");
      r.mean->add(-1. / r.characters * result[i]);
    }
    lap.mark(Detail::Score);
  }
  Result analyze(const Document &doc, span<const vector<string>> group,
                 span<const vector<int>> tagged, Diagnostics &audit,
                 SpanAnalysis *late, RunChecks &checks, size_t index,
                 const Prepared &prepared, size_t first,
                 const EmbeddingBatch &vectors) const {
    const auto &raw = doc.raw;
    const auto &text = doc.text;
    bool trace = getenv("NILC_TRACE");
    if (trace)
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
    stats.vocabulary.prepare(raw.size());
    Extra extra;
    QueryErrors errors;
    extra.lsa.deferred = late;
    extra.lsa.reference = referenceSpan;
    extra.lsa.prepare(group.size(), doc.ends);
    if (vectors.values)
      vectors.attach(extra.lsa, first, group.size());
    else if (pool && !prepared.offsets.empty()) {
      auto &lsa = extra.lsa;
      lsa.planned.plan(
          lex.index, group.size(),
          [&](size_t i) { return prepared.words(first + i); }, doc.ends,
          lsa.delayed, lsa.endings, lsa.differentLengths);
    }
    if (!pairDevices.empty())
      extra.lsa.pairDevice =
          pairDevices[omp_get_thread_num() % pairDevices.size()].get();
    auto &entropy = doc.entropy;
    Mean dependencies;
    Syntax syntax;
    double paragraphs = doc.ends.size(), ns = group.size();
    size_t paragraph = 0;
    auto close = [&](size_t pos) {
      while (paragraph < doc.ends.size() && doc.ends[paragraph] == pos) {
        extra.lsa.close();
        paragraph++;
      }
    };
    close(0);
    for (size_t idx = 0; idx < group.size(); idx++) {
      auto &tokens = group[idx];
      auto &labels = tagged[idx];
      if (profile == Profile::full) {
        parse(tokens, syntax, audit);
        mark(3);
        try {
          dependencies.add(malt.distance(tokens));
        } catch (const Malt::Incomplete &) {
          if (getenv("NILC_STRICT_LX"))
            throw runtime_error("Incomplete dependency analysis");
          ++audit.dep_incomplete;
        }
        mark(4);
      }
      extra.sentence(lex, tokens, labels, net.tags, classes,
                     prepared.words(first + idx));
      if (doc.hasNul)
        errors.sentence(idx, tokens, labels, classes, extra.w);
      if (trace) {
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
        const auto &tag = classes[labels[i]];
        if (tag.punctuation || extra.w[i].skip)
          continue;
        const auto &w = extra.w[i];
        auto key = w.key;
        auto id = stats.vocabulary.intern(key, w.form);
        const auto &row = lex.index.words[key];
        auto features = lex.tagged(key, row, labels[i], tag);
        extra.add(stats.vocabulary, id, row, w, tag, features);
        stats.add(lex, id, features, w, tag);
      }
      lap.mark(Detail::Words);
      stats.finish(lex.conjunctions);
      extra.finish();
      close(idx + 1);
      lap.mark(Detail::Finish);
      if (profile == Profile::full)
        mark(5);
    }
    auto div = [](double x, double y) { return y ? x / y : 0.; };
    auto size = [&](int i) { return double(stats.words[i].size()); };
    double n = size(7), verbs = size(0), nouns = size(1), adj = size(2),
           adv = size(3), pro = size(4), cw = size(5), fw = size(6);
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
    extra.lsa.originalLengths(lex, group);
    extra.publish(m, lex, stats, text);
    if (!late)
      checks.capture(index, extra.lsa);
    if (late)
      *late = move(static_cast<SpanAnalysis &>(extra.lsa));
    lap.mark(Detail::ExtraPublish);
    for (auto &[k, v] : m)
      if (!is_missing(v))
        v = publication::roundMetric(k, v);
    if (doc.hasNul)
      errors.publish(m, group.size());
    // Preserve the error payload across the decimal conversion above.
    if (audit.lx_omitted || audit.lx_incomplete)
      for (auto name : {"yngve", "frazier", "min_noun_phrase",
                        "max_noun_phrase", "mean_noun_phrase",
                        "std_noun_phrase"})
        m.at(name) = syntax_error;
    if (audit.dep_incomplete)
      m.at("dep_distance") = syntax_error;
    lap.mark(Detail::Round);
    mark(5);
    detail.write(raw.size(), ns, extra.tokens);
    return m;
  }
};
Engine::Engine(string dir, vector<int> devices, Profile p, string index,
               SpanSolver solver)
    : Engine(move(dir), move(devices), p, move(index), solver,
             ExperimentalObliques::off) {}
Engine::Engine(string dir, vector<int> devices, Profile p, string index,
               SpanSolver solver, ExperimentalObliques experiment)
    : model(make_shared<Model>(dir, move(devices), p, index, solver,
                               experiment)) {}
template <class Inputs, class F>
static void run(const Model &model, const Inputs &texts,
                vector<Diagnostics> *diagnostics, F write) {
  RunChecks checks(texts.size(), model.referenceSpan);
  auto emit = [&](size_t i, Result &&row) {
    if (auto &c = checks.rows[i])
      c->row = move(row);
    else
      write(i, move(row));
  };
  if (diagnostics)
    diagnostics->assign(texts.size(), {});
  unique_ptr<SpanQueue> projections;
  if (!model.spanDevices.empty())
    projections = make_unique<SpanQueue>(model.spanDevices, checks);
  vector<exception_ptr> err(texts.size());
  vector<size_t> order(texts.size());
  iota(order.begin(), order.end(), 0);
  if (!getenv("NILC_TRACE") && !getenv("NILC_LX") && !getenv("NILC_MALT"))
    stable_sort(order.begin(), order.end(), [&](size_t a, size_t b) {
      return texts[a].size() > texts[b].size();
    });
  // Combine complete documents into small jobs, still scheduling the
  // largest ones first. Sentence and paragraph offsets are local to the
  // document. CUDA batches may contain sentences from multiple documents.
  auto option = [](const char *key, size_t fallback, size_t high) {
    const char *env = getenv(key);
    return env ? min(size_t(stoul(env)), high) : fallback;
  };
  size_t bytes =
      option("NILC_GROUP_BYTES", model.net.devices.empty() ? 0 : 24576, 262144);
  size_t maxTokens = option("NILC_GROUP_TOKENS", 8192, DeviceNetwork::capacity);
  bool prepare = model.profile == Profile::core || !model.poolDevices.empty();
  size_t slots =
      bit_floor(option("NILC_TOKEN_SLOTS", prepare ? 16384 : 0, 131072));
  vector<size_t> jobs{0};
  size_t total = 0;
  for (size_t j = 0; j < order.size(); j++) {
    size_t length = texts[order[j]].size();
    if (j > jobs.back() &&
        (!bytes || total + length > bytes || j - jobs.back() >= 64)) {
      jobs.push_back(j);
      total = 0;
    }
    total += length;
  }
  if (!order.empty())
    jobs.push_back(order.size());
#pragma omp parallel for schedule(dynamic, 1)
  for (size_t j = 0; j < jobs.size() - 1; j++) {
    auto first = jobs[j];
    try {
      double last = model.measure ? omp_get_wtime() : 0.;
      auto mark = [&](int part) {
        if (model.measure) {
          double now = omp_get_wtime();
          model.seconds[part].fetch_add(now - last, memory_order_relaxed);
          last = now;
        }
      };
      vector<Model::Document> docs(jobs[j + 1] - first);
      vector<vector<string>> group;
      for (size_t k = 0; k < docs.size(); k++) {
        auto &doc = docs[k];
        doc.raw = texts[order[first + k]];
        model.prepare(doc, group);
      }
      mark(0);
      Prepared prepared;
      if (slots)
        prepared.fill(model.net, model.lex, group, slots, model.common);
      bool pending = true;
      auto score = [&] {
        if (!pending)
          return;
        mark(2);
        model.scoreBatch(docs);
        pending = false;
        mark(1);
      };
      vector<vector<int>> tagged;
      EmbeddingBatch vectors;
      auto predict = [&] {
        size_t begin = 0;
        while (begin < group.size()) {
          size_t end = begin, n = 0;
          do {
            n += group[end++].size() + 4;
          } while (end < group.size() &&
                   n + group[end].size() + 4 <= maxTokens);
          auto labels =
              model.net.predict(span(group).subspan(begin, end - begin), score,
                                prepared.features(begin, end));
          if (begin == 0)
            tagged = move(labels);
          else
            tagged.insert(tagged.end(), make_move_iterator(labels.begin()),
                          make_move_iterator(labels.end()));
          begin = end;
        }
        score();
      };
      if (!model.poolDevices.empty() && !prepared.offsets.empty()) {
        const auto &device =
            model.poolDevices[omp_get_thread_num() % model.poolDevices.size()];
        vectors.evaluate(*device, docs, prepared, model.lex.index,
                         model.poolMinimum, predict);
      } else
        predict();
      mark(2);
      size_t pos = 0;
      for (size_t k = 0; k < docs.size(); k++) {
        size_t i = order[first + k];
        Diagnostics local;
        auto &doc = docs[k];
        auto n = doc.original.size();
        auto analyze = [&](SpanAnalysis *late) {
          return model.analyze(doc, span(group).subspan(pos, n),
                               span(tagged).subspan(pos, n),
                               diagnostics ? (*diagnostics)[i] : local, late,
                               checks, i, prepared, pos, vectors);
        };
        if (projections && projections->want(n)) {
          SpanQueue::Pending p{i, {}, {}};
          p.values = analyze(&p.data);
          double start = model.measure ? omp_get_wtime() : 0;
          projections->add(move(p), model.lex, emit);
          if (model.measure)
            model.seconds[5].fetch_add(omp_get_wtime() - start,
                                       memory_order_relaxed);
        } else
          emit(i, analyze(nullptr));
        pos += n;
      }
    } catch (...) {
      err[order[first]] = current_exception();
    }
  }
  for (auto &e : err)
    if (e)
      rethrow_exception(e);
  if (projections)
    projections->flush(model.lex, emit);
  double start = model.measure ? omp_get_wtime() : 0;
  checks.finish(write);
  if (model.measure)
    model.check_seconds.fetch_add(omp_get_wtime() - start,
                                  memory_order_relaxed);
}
vector<Result> Engine::process_batch(const vector<string> &texts,
                                     vector<Diagnostics> *diagnostics) const {
  vector<Result> ret(texts.size());
  run(*model, texts, diagnostics,
      [&](size_t i, Result row) { ret[i] = move(row); });
  return ret;
}
DenseBatch Engine::process_dense(span<const string_view> texts,
                                 vector<Diagnostics> *diagnostics) const {
  DenseBatch ret;
  ret.rows = texts.size();
  once_flag first;
  run(*model, texts, diagnostics, [&](size_t i, const Result &row) {
    call_once(first, [&] {
      for (auto &[name, _] : row)
        ret.names.push_back(name);
      ret.values.resize(ret.rows * row.size());
    });
    if (row.size() != ret.names.size())
      throw logic_error("number of metrics changed");
    auto *values = ret.values.data() + i * row.size();
    size_t k = 0;
    for (auto &[name, x] : row) {
      if (name != ret.names[k])
        throw logic_error("metric name changed");
      values[k++] = x;
    }
  });
  return ret;
}
} // namespace nilc
