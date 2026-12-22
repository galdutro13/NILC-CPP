// References from the queue and the grammar must stay valid during growth.
// Each worker reuses its own slabs across sentences. Tables grow in powers
// of two, but short sentences never need to touch a previous large table.
struct Registry {
  struct Slot {
    uint64_t key = 0;
    Item *item = nullptr;
  };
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
  span<Slot> slots = pool.reset(level);
  size_t size() const { return used; }
  Slot &locate(uint64_t key) {
    auto x = key;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ULL;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebULL;
    auto index = (x ^ (x >> 31)) & (slots.size() - 1);
    while (slots[index].item && slots[index].key != key)
      index = (index + 1) & (slots.size() - 1);
    return slots[index];
  }
  Item &entry(uint64_t key) {
    if (size() * 3 >= slots.size() * 2) {
      auto prev = slots;
      slots = pool.reset(++level);
      for (auto &x : prev)
        if (x.item)
          locate(x.key) = x;
    }
    auto &cell = locate(key);
    if (!cell.item) {
      if (used / block == pool.chunks.size())
        pool.chunks.emplace_back(make_unique<Item[]>(block));
      cell = {key, &pool.chunks[used / block][used % block]};
      used++;
    }
    return *cell.item;
  }
};
