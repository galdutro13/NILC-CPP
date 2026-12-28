// Compile this probe separately with the unmodified engines on the two
// sides of issue 13. Use only private pipes: the optional sample has tokens.
#include "engine.cpp"
#include <iostream>

namespace nilc {
struct PrefixProbe {
  const Model &model;
  size_t maxPattern = 0;
  size_t target = 0;

  explicit PrefixProbe(const Model &m) : model(m) {
    size_t paths = 0, rules = 0;
    for (auto &[_, patterns] : m.lex.patterns)
      for (auto &[id, pat] : patterns) {
        if (pat.size() <= 1 || pat.front().tags.empty())
          continue;
        if (m.lex.names.at(id) != "logic_operators")
          throw runtime_error("unexpected target");
        target = id;
        maxPattern = max(maxPattern, pat.size());
        paths += pat.size() - 1;
        ++rules;
        for (auto &term : pat)
          if (term.tags != vector<string>{"KS"})
            throw runtime_error("unexpected tag constraint");
      }
    if (rules != 11 || paths != 16 || maxPattern != 4)
      throw runtime_error("unexpected inventory");
  }

  struct Result {
    size_t sentences{}, tokens{}, candidates{}, prefixes{};
    size_t tagged{}, events{}, numerator{};
    vector<string> samples;
  };

  Result run(string_view raw, const vector<uint64_t> &sample) const {
    Model::Document doc;
    doc.raw = raw;
    vector<vector<string>> group;
    model.prepare(doc, group);
    Result r;
    r.sentences = group.size();
    for (auto &sent : group) {
      size_t n = sent.size();
      r.tokens += n;
      // A proper prefix must end at the very last token of this sentence.
      // Keep all possible starts, including ties between distinct patterns.
      vector<size_t> starts;
      for (size_t i = n > maxPattern - 1 ? n - maxPattern + 1 : 0; i < n; ++i) {
        auto found = model.lex.patterns.find(lower(sent[i]));
        if (found == model.lex.patterns.end())
          continue;
        for (auto &[id, pat] : found->second) {
          if (pat.front().tags.empty() || pat.size() <= n - i)
            continue;
          size_t j = i;
          while (j < n && lower(sent[j]) == pat[j - i].word)
            ++j;
          if (j == n)
            starts.push_back(i);
        }
      }
      if (starts.empty())
        continue;
      r.prefixes += starts.size();
      auto labels = model.net.predict(span(&sent, 1), [] {}).at(0);
      if (n != labels.size())
        throw runtime_error("tag count");
      size_t hits = 0;
      for (auto i : starts) {
        bool ok = true;
        for (size_t k = i; k < n; ++k)
          ok &= model.net.tags.at(labels[k]) == "KS";
        hits += ok;
      }
      r.tagged += hits > 0;
      r.events += hits;

      // Invoke the actual counter, keeping the complete sentence and POS.
      Extra x;
      array<size_t, 1> end{1};
      x.lsa.prepare(1, end);
      x.sentence(model.lex, sent, labels, model.net.tags, model.classes, {});
      auto value = x.counts.at(target);
      r.numerator += size_t(value);
      if (hits || ranges::binary_search(sample, r.candidates)) {
        unique_ptr<json_object, decltype(&json_object_put)> row(
            json_object_new_array(), json_object_put);
        auto add = [&](auto v) { json_object_array_add(row.get(), v); };
        for (auto v : {r.candidates, starts.size(), hits, size_t(value)})
          add(json_object_new_int64(v));
        for (auto &word : sent)
          add(json_object_new_string_len(word.data(), int(word.size())));
        r.samples.emplace_back(
            json_object_to_json_string_ext(row.get(), JSON_C_TO_STRING_PLAIN));
      }
      ++r.candidates;
    }
    return r;
  }
};
} // namespace nilc

int main(int argc, char **argv) {
  using namespace std;
  using namespace nilc;
  if (argc != 2)
    return 1;
  ios::sync_with_stdio(false);
  cin.tie(nullptr);
  Model m(argv[1], {}, Profile::core, {}, SpanSolver::adaptive);
  PrefixProbe probe(m);
  uint64_t n;
  while (cin.read(reinterpret_cast<char *>(&n), 8)) {
    if (!n || n > 16384)
      return 2;
    vector<string> raw(n);
    vector<vector<uint64_t>> indices(n);
    for (size_t i = 0; i < n; ++i) {
      uint64_t size, count;
      if (!cin.read(reinterpret_cast<char *>(&size), 8) || size > 50000000 ||
          !cin.read(reinterpret_cast<char *>(&count), 8) || count > 16384)
        return 3;
      raw[i].resize(size);
      indices[i].resize(count);
      if ((count &&
           !cin.read(reinterpret_cast<char *>(indices[i].data()), 8 * count)) ||
          !cin.read(raw[i].data(), size))
        return 4;
    }
    vector<PrefixProbe::Result> rows(n);
#pragma omp parallel for schedule(dynamic, 1)
    for (size_t i = 0; i < n; ++i)
      rows[i] = probe.run(raw[i], indices[i]);
    for (const auto &v : rows) {
      cout << v.sentences << " " << v.tokens << " " << v.candidates << " "
           << v.prefixes << " " << v.tagged << " " << v.events << " "
           << v.numerator << " " << v.samples.size() << "\n";
      for (auto &line : v.samples)
        cout << line << "\n";
    }
    cout.flush();
  }
  return cin.eof() && cin.gcount() == 0 ? 0 : 5;
}
