#pragma once
// A worker prepares a complete NLP batch before its first accelerator
// submission. Lexical and neural services consume the same raw keys.
// Pointers remain valid until the last sentence of this job is reduced.
struct Prepared {
  struct Entry {
    string raw;
    Token token;
    Keys keys;
    uint64_t job = 0;
  };
  // The pinned frequency dictionary occupies the beginning of the
  // lexical index in descending frequency. Populate one immutable set
  // from it before workers start. No corpus text is used for training.
  struct Common {
    struct Slot {
      uint32_t check = 0, index = 0;
    };
    vector<Slot> table;
    vector<Entry> entries;
    void build(const Network &net, const Lexicon &lex, size_t limit) {
      limit = min({size_t(262144), limit, lex.index.words.size() - 1});
      if (!limit)
        return;
      entries.resize(limit * 2);
      table.resize(bit_ceil(4 * limit));
      vector<exception_ptr> errors(limit);
#pragma omp parallel for schedule(static)
      for (size_t i = 0; i < limit; i++) {
        try {
          string raw(lex.index.spelling(1 + i));
          if (raw.empty() || raw.size() > 96)
            continue;
          for (int title = 0; title < 2; title++) {
            if (title) {
              if (raw.front() < 'a' || raw.front() > 'z')
                continue;
              raw.front() -= 32;
            }
            auto &e = entries[2 * i + title];
            e.raw = raw;
            e.token = lex.describe(raw);
            e.keys = net.encode(raw);
            net.fold.resolve(e.keys);
          }
        } catch (...) {
          errors[i] = current_exception();
        }
      }
      for (auto &e : errors)
        if (e)
          rethrow_exception(e);
      for (size_t j = 0; j < entries.size(); j++) {
        auto &w = entries[j].raw;
        if (w.empty())
          continue;
        auto h = hash<string>{}(w);
        for (size_t i = h;; i++) {
          auto &s = table[i & (table.size() - 1)];
          if (!s.index) {
            s = {uint32_t(h >> 32), uint32_t(j + 1)};
            break;
          }
          if (s.check == (h >> 32) && entries[s.index - 1].raw == w)
            break;
        }
      }
    }
    const Entry *lookup(size_t h, const string &s) const {
      if (table.empty())
        return nullptr;
      for (size_t i = h;; i++) {
        auto &slot = table[i & (table.size() - 1)];
        if (!slot.index)
          return nullptr;
        if (slot.check == (h >> 32) && entries[slot.index - 1].raw == s)
          return &entries[slot.index - 1];
      }
    }
  };
  struct Cache {
    vector<Entry> slots;
    uint64_t network = 0, lexicon = 0, job = 0;
    void start(uint64_t net, uint64_t lex, size_t n) {
      if (network != net || lexicon != lex || slots.size() != n ||
          job == UINT64_MAX) {
        slots.clear();
        slots.resize(n);
        job = 0;
        network = net;
        lexicon = lex;
      }
      ++job;
    }
  };
  vector<Keys> keys;
  vector<const Token *> tokens;
  vector<size_t> offsets;
  optional<deque<Token>> overflow;
  void fill(const Network &net, const Lexicon &lex,
            span<const vector<string>> group, size_t slots,
            const Common &common) {
    thread_local Cache cache;
    cache.start(net.revision, lex.revision, slots);
    size_t count = 0, hit = 0, shared = 0;
    offsets.reserve(group.size() + 1);
    for (auto &sentence : group) {
      offsets.push_back(count);
      count += sentence.size();
    }
    offsets.push_back(count);
    keys.reserve(count);
    tokens.reserve(count);
    auto encode = [&](const string &s) {
      auto k = net.encode(s);
      if (s.size() <= 96)
        net.fold.resolve(k);
      return k;
    };
    for (auto &sentence : group)
      for (auto &s : sentence) {
        auto hashcode = hash<string>{}(s);
        if (auto *item = common.lookup(hashcode, s)) {
          if ((lex.verify && lex.describe(s) != item->token) ||
              (net.verify && net.encode(s) != item->keys))
            throw logic_error("shared model key mismatch");
          keys.push_back(item->keys);
          tokens.push_back(&item->token);
          ++hit;
          ++shared;
          continue;
        }
        auto &e = cache.slots[hashcode & (slots - 1)];
        if (e.job && e.raw == s) {
          ++hit;
          if ((lex.verify && lex.describe(s) != e.token) ||
              (net.verify && net.encode(s) != e.keys))
            throw logic_error("shared token cache mismatch");
        } else if (e.job != cache.job && s.size() <= 96) {
          // Compute before publication so a failed lookup cannot leave
          // a valid key with an old payload.
          auto k = encode(s);
          auto t = lex.describe(s);
          e.raw = s;
          e.keys = k;
          e.token = move(t);
        } else {
          // Do not replace an entry with a live pointer. This fallback
          // also keeps unbounded strings out of the persistent cache.
          if (!overflow)
            overflow.emplace();
          tokens.push_back(&overflow->emplace_back(lex.describe(s)));
          keys.push_back(encode(s));
          continue;
        }
        e.job = cache.job;
        tokens.push_back(&e.token);
        keys.push_back(e.keys);
      }
    if (getenv("NILC_TOKEN_STATS"))
      osyncstream(cerr) << "prepared " << tokens.size() << " " << hit << " "
                        << (overflow ? overflow->size() : 0) << " " << shared
                        << "\n";
  }
  span<const Keys> features(size_t lo, size_t hi) const {
    if (keys.empty())
      return {};
    return span(keys).subspan(offsets[lo], offsets[hi] - offsets[lo]);
  }
  span<const Token *const> words(size_t sentence) const {
    if (tokens.empty())
      return {};
    return span(tokens).subspan(offsets[sentence],
                                offsets[sentence + 1] - offsets[sentence]);
  }
};
