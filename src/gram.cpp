#include "gram.hpp"
#include <lm/model.hh>
#include <lm/blank.hh>
#include <util/tokenize_piece.hh>
#include <util/file.hh>
#include <limits>
#include <stdexcept>
namespace nilc::grams {
namespace {
using namespace std;
template <class V> Table<V> table(const char *&p, size_t length) {
  size_t count = length / sizeof(Cell<V>);
  if (count < 2 || count * sizeof(Cell<V>) != length)
    throw runtime_error("unexpected KenLM table dimensions");
  Table<V> result{p, count, UINT64_MAX / count};
  p += length;
  return result;
}
} // namespace
void GramModel::load(const std::string &file, const lm::base::Model &model) {
  using namespace lm::ngram;
  if (std::endian::native != std::endian::little || model.Order() != 3)
    throw std::invalid_argument("expected little endian 3-gram language model");
  Config config;
  config.load_method = util::LAZY;
  auto format = std::make_shared<BinaryFormat>(config);
  Parameters params;
  format->InitializeBinary(util::OpenReadOrThrow(file.c_str()), PROBING,
                           ProbingModel::kVersion, params);
  const auto &n = params.counts;
  if (n.size() != 3 || n[0] >= UINT32_MAX || params.fixed.model_type != PROBING)
    throw std::runtime_error("expected unquantized PROBING trigrams");
  config.probing_multiplier = params.fixed.probing_multiplier;
  auto bytes = ProbingModel::Size(n, config);
  auto *begin = static_cast<const char *>(format->LoadBinary(bytes));
  // ProbingVocabularyHeader v0 is two 32-bit fields, with 8-byte alignment.
  Id header[2];
  memcpy(header, begin, sizeof(header));
  auto &vocab = model.BaseVocabulary();
  if (header[0] != 0 || header[1] > n[0] + 1)
    throw std::runtime_error("unexpected vocabulary header");
  const char *p = begin + 8;
  using Vocab =
      util::ProbingHashTable<ProbingVocabularyEntry, util::IdentityHash>;
  using Middle =
      util::ProbingHashTable<BackoffValue::ProbingEntry, util::IdentityHash>;
  using Last =
      util::ProbingHashTable<lm::ngram::detail::ProbEntry, util::IdentityHash>;
  static_assert(sizeof(lm::ProbBackoff) == sizeof(Value));
  static_assert(sizeof(ProbingVocabularyEntry) == sizeof(Cell<Id>));
  static_assert(alignof(BackoffValue::ProbingEntry) <= 4);
  static_assert(offsetof(BackoffValue::ProbingEntry, value) == 8);
  static_assert(sizeof(BackoffValue::ProbingEntry) == sizeof(Cell<Value>));
  static_assert(sizeof(lm::ngram::detail::ProbEntry) == sizeof(Cell<float>));
  data.vocabulary = table<Id>(p, Vocab::Size(n[0], config.probing_multiplier));
  data.count = n[0] + 1;
  data.words = p;
  p += data.count * sizeof(Value);
  data.bigrams = table<Value>(p, Middle::Size(n[1], config.probing_multiplier));
  data.trigrams = table<float>(p, Last::Size(n[2], config.probing_multiplier));
  data.start = vocab.BeginSentence();
  data.end = vocab.EndSentence();
  start = lm::ngram::detail::HashForVocab("<s>", 3);
  end = lm::ngram::detail::HashForVocab("</s>", 4);
  if (p != begin + bytes || data.start >= data.count ||
      data.end >= data.count || data.lookup(start) != data.start ||
      data.lookup(end) != data.end)
    throw std::runtime_error("inconsistent KenLM layout");
  owner = std::move(format);
}
void GramModel::hash(const char *sentence, std::vector<Key> &keys) {
  for (util::TokenIter<util::BoolCharacter, true> it(sentence, util::kSpaces);
       it; ++it)
    keys.push_back(lm::ngram::detail::HashForVocab(*it));
}
float GramModel::score(const char *sentence, bool prefetch) const {
  float total = 0;
  auto state = data.initial();
  Id older = 0, prior = data.start;
  auto step = [&](Id w) {
    if (w >= data.count)
      throw std::runtime_error("invalid KenLM vocabulary ID");
    auto u = data.unigram(w);
    Value b;
    float t;
    auto k = join(w, prior);
    auto *big =
        state.length && dependent(u.probability) && data.bigrams.get(k, b)
            ? &b
            : nullptr;
    auto *tri = big && state.length == 2 && dependent(b.probability) &&
                        data.trigrams.get(join(k, older), t)
                    ? &t
                    : nullptr;
    total += state.advance(u, big, tri);
    older = prior;
    prior = w;
  };
  if (!prefetch) {
    for (util::TokenIter<util::BoolCharacter, true> it(sentence, util::kSpaces);
         it; ++it)
      step(data.lookup(lm::ngram::detail::HashForVocab(*it)));
    step(data.end);
    return total;
  }
  // Stage independent vocabulary and context probes before the ordered
  // float accumulation. Reuse buffers across successive phrases.
  thread_local std::vector<Key> hashes;
  thread_local std::vector<Id> ids;
  hashes.clear();
  for (util::TokenIter<util::BoolCharacter, true> it(sentence, util::kSpaces);
       it; ++it) {
    auto key = lm::ngram::detail::HashForVocab(*it);
    data.vocabulary.prefetch(key);
    hashes.push_back(key);
  }
  ids.clear();
  ids.reserve(hashes.size() + 2);
  ids.push_back(prior);
  for (auto k : hashes)
    ids.push_back(data.lookup(k));
  ids.push_back(data.end);
  for (size_t i = 1; i < ids.size(); i++) {
    if (ids[i] >= data.count)
      throw std::runtime_error("invalid KenLM vocabulary ID");
    __builtin_prefetch(data.words + ids[i] * sizeof(Value), 0, 1);
    auto key = join(ids[i], ids[i - 1]);
    data.bigrams.prefetch(key);
    if (i > 1)
      data.trigrams.prefetch(join(key, ids[i - 2]));
  }
  for (size_t i = 1; i < ids.size(); i++)
    step(ids[i]);
  return total;
}
} // namespace nilc::grams
