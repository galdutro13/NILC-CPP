// References from the queue and the grammar must stay valid during growth.
// Each worker reuses its own slabs across sentences. Tables grow in powers
// of two, but short sentences never need to touch a previous large table.
struct Registry {
  // 44 key bits (191 positions, 224 states, 32 tags, 225 sub-states,
  // one split), 20 bits for a one-based slot in the arena.
  static constexpr uint64_t mask = (1ULL << 20) - 1;
  static_assert(191ULL * 191 * 224 * 32 * 225 * 191 < (1ULL << 44));
  using Slot = uint64_t;
  static constexpr size_t block = 2048;
  struct Storage {
    vector<unique_ptr<Item[]>> chunks;
    vector<vector<Slot>> tables;
    vector<Slot> &reset(size_t level) {
      if (tables.size() <= level)
        tables.resize(level + 1);
      tables[level].assign(size_t(128) << level, {});
      return tables[level];
    }
  };
  static Storage &local() {
    thread_local Storage storage;
    return storage;
  }
  Storage &pool = local();
  size_t used = 0, level = 0;
  span<Slot> slots;
  explicit Registry(int n)
      : level(n < 10   ? 0
              : n < 24 ? 3
              : n < 35 ? 6
                       : 10),
        slots(pool.reset(level)) {}
  Item &at(size_t index) { return pool.chunks[index / block][index % block]; }
  size_t size() const { return used; }
  Slot &locate(uint64_t key) {
    auto x = key;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    auto index = (x ^ (x >> 31)) & (slots.size() - 1);
    while (slots[index] && (slots[index] >> 20) != key)
      index = (index + 1) & (slots.size() - 1);
    return slots[index];
  }
  Item *get(uint64_t key) {
    uint64_t index = locate(key) & mask;
    return index ? &at(index - 1) : nullptr;
  }
  Item &entry(uint64_t key) {
    if (size() * 3 >= slots.size() * 2) {
      auto prev = slots;
      slots = pool.reset(++level);
      for (auto &x : prev)
        if (x)
          locate(x >> 20) = x;
    }
    auto &cell = locate(key);
    if (!cell) {
      if (used / block == pool.chunks.size())
        pool.chunks.emplace_back(make_unique<Item[]>(block));
      if (used >= mask)
        throw length_error("LX agenda capacity");
      cell = (key << 20) | ++used;
    }
    return at((cell & mask) - 1);
  }
};
