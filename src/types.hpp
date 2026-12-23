#pragma once
// Word and stem occurrences share a dense namespace within a document.
// Resolve the rare out-of-vocabulary collisions by comparing whole strings.
struct Vocabulary {
  using Id = uint32_t;
  struct Slot {
    Id global = 0, local = 0;
  };
  struct Occurrences {
    uint32_t sentence = 0, previous = 0, cumulative = 0, current = 0;
  };
  struct Type {
    Occurrences overlap[3];
    uint32_t count = 0;
  };
  vector<Type> types;
  vector<Slot> slots;
  unordered_map<string, Id> unknown;
  size_t filled = 0, distinct = 0, singles = 0;
  void prepare(size_t bytes) {
    size_t approx = clamp(bytes / 16, size_t(8), size_t(4096));
    types.reserve(approx);
    slots.resize(bit_ceil(2 * approx));
  }
  Slot &slot(Id id) {
    auto k = uint64_t(id * 11400714819323198485ull) >>
             (64 - countr_zero(slots.size()));
    while (slots[k].global && slots[k].global != id)
      k = (k + 1) & (slots.size() - 1);
    return slots[k];
  }
  Id create() {
    auto id = types.size();
    if (id >= UINT32_MAX)
      throw length_error("vocabulary too large");
    types.emplace_back();
    return id;
  }
  Id known(Id id) {
    if (2 * filled >= slots.size()) {
      auto old = move(slots);
      slots.assign(max(size_t(16), 2 * old.size()), {});
      for (auto &p : old)
        if (p.global)
          slot(p.global) = p;
    }
    auto &s = slot(id);
    if (!s.global) {
      s.global = id;
      s.local = create();
      filled++;
    }
    return s.local;
  }
  Id intern(Id global, const string &w) {
    if (global)
      return known(global);
    auto [it, inserted] = unknown.try_emplace(w, 0);
    if (inserted)
      it->second = create();
    return it->second;
  }
  void observe(Id local) {
    auto &n = types[local].count;
    distinct += n == 0;
    singles += n == 0;
    singles -= n == 1;
    n++;
  }
};
struct Overlap {
  double adj = 0, total = 0;
  // For each occurrence count its partners from the previous sentence
  // and from all earlier sentences. The counters advance lazily even
  // across a sequence of sentences in which the type did not occur.
  void add(Vocabulary::Occurrences &t, uint32_t sentence) {
    if (sentence != t.sentence) {
      t.previous = t.sentence + 1 == sentence ? t.current : 0;
      t.cumulative += t.current;
      t.current = 0;
      t.sentence = sentence;
    }
    adj += t.previous;
    total += t.cumulative;
    t.current++;
  }
};
inline double mattr(const vector<uint32_t> &words, size_t vocabulary) {
  if (words.empty())
    return 0;
  size_t w = min(words.size(), size_t(100));
  vector<unsigned char> count(vocabulary);
  vector<double> ratios;
  ratios.reserve(words.size() - w + 1);
  size_t distinct = 0;
  for (size_t i = 0; i < words.size(); i++) {
    if (i >= w)
      distinct -= !--count[words[i - w]];
    distinct += !count[words[i]]++;
    if (i + 1 >= w)
      ratios.push_back(double(distinct) / w);
  }
  return avg(ratios);
}
