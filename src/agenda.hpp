// Reuse stable addresses for the interleaved hook and edge agenda. Hash
// collisions are resolved by full key comparison, never by fingerprints.
struct Registry {
  struct Slot {
    uint64_t key = 0;
    Item *item = nullptr;
  };
  vector<Slot> slots;
  deque<Item> arena;
  Registry() : slots(128) {}
  size_t size() const { return arena.size(); }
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
      vector<Slot> prev(2 * slots.size());
      prev.swap(slots);
      for (auto &x : prev)
        if (x.item)
          locate(x.key) = x;
    }
    auto &cell = locate(key);
    if (!cell.item)
      cell = {key, &arena.emplace_back()};
    return *cell.item;
  }
};
