#pragma once
#include <array>
#include <cstdint>
#include <filesystem>
#include <memory>
#include <span>
#include <stdexcept>
#include <string>
#include <string_view>
#include <functional>
namespace nilc::lexical {
using Id = std::uint32_t;
using Scores = std::array<double, 4>;
using Vector = std::array<double, 300>;
using SmallVector = std::array<float, 300>;
struct Word {
  double bra = 0;
  Id offset = 0, length = 0, embedding = UINT32_MAX, stem = 0;
  // V, N, A, ADV, N+Pr. The fifth ID occupies the former padding word.
  Id lemmas[5]{};
  Id head = 0, frequency = 0, psy = 0;
  std::uint8_t tep[4]{};
  std::int16_t hypernyms = -1;
  std::int8_t gender = -1;
  bool simple = false;
  Id lemma(int category) const {
    return category >= 0 && category < 5 && lemmas[category] ? lemmas[category]
                                                             : stem;
  }
};
static_assert(sizeof(Word) == 64);
struct Slot {
  Id checksum = 0, id = 0;
};
struct Frequency {
  double value = 0;
  Id tag = 0, next = 0;
};
struct Data;
struct Region;
struct Index {
  std::span<const Word> words;
  std::span<const Slot> slots;
  std::span<const Frequency> frequencies;
  std::span<const Scores> scores;
  std::string_view strings;
  std::span<const Vector> vectors;
  std::shared_ptr<SmallVector[]> compact;
  std::size_t vectorCount = 0;
  std::shared_ptr<const Data> owned;
  std::shared_ptr<const Region> indexFile, vectorFile;
  void load(const std::string &dir, const std::string &index,
            bool preferCompact);
  std::string_view spelling(Id id) const {
    auto &w = words[id];
    return strings.substr(w.offset, w.length);
  }
  Id find(std::string_view key) const {
    auto h = std::hash<std::string_view>{}(key);
    for (size_t i = h;; i++) {
      auto slot = slots[i & (slots.size() - 1)];
      if (!slot.id)
        return 0;
      if (slot.checksum == (h >> 32) && spelling(slot.id) == key)
        return slot.id;
    }
  }
  const Word &operator[](std::string_view key) const {
    return words[find(key)];
  }
  double brwac(const Word &word, int tag) const {
    for (auto id = word.head; id; id = frequencies[id].next)
      if (frequencies[id].tag == Id(tag))
        return frequencies[id].value;
    return 0;
  }
};
} // namespace nilc::lexical
