#include <random>
#include "standard.hpp"
using namespace std;
#include "aggregate.hpp"
#include "types.hpp"
#include "tag.hpp"

int main() {
  if (PartOfSpeech("V").ambiguity != 0 || PartOfSpeech("N").ambiguity != 1 ||
      PartOfSpeech("NPROP").ambiguity != 1 ||
      PartOfSpeech("ADJ").ambiguity != 2 ||
      PartOfSpeech("ADV").ambiguity != 3 ||
      PartOfSpeech("PREP+ADV").ambiguity != 3)
    return 5;
  for (const auto *label : {"VAUX", "PCP", "PDEN", "PU"})
    if (PartOfSpeech(label).ambiguity < 4)
      return 6;
  if (!PartOfSpeech("V").verbal || !PartOfSpeech("PCP").verbal ||
      PartOfSpeech("VAUX").verbal)
    return 7;
  mt19937 gen(20261223);
  for (unsigned doc = 0; doc < 500; ++doc) {
    Vocabulary v;
    if (doc % 2)
      v.prepare(gen() % 9000);
    Overlap o;
    vector<uint32_t> ids;
    vector<int> text;
    unordered_map<int, unsigned> previous, all;
    double adj = 0, overall = 0;
    for (unsigned s = 1; s <= doc % 38; ++s) {
      // Includes empty sentences, large growth, unknown tokens and
      // repeated strings even at the 100-token sliding window boundary.
      unsigned len = doc == 499 ? 5000 : gen() % 70;
      unordered_map<int, unsigned> current;
      for (unsigned i = 0; i < len; ++i) {
        int key = gen() % (doc == 499 ? 8000 : doc % 220 + 1);
        auto local =
            v.intern(key % 3 == 1 ? 0 : (key + 1) * 123u, to_string(key));
        if (key % 3 != 1 && local != v.known((key + 1) * 123u))
          return 1;
        v.observe(local);
        v.known(10000000 + key); // stem-only records must not change TTR
        o.add(v.types[local].overlap[0], s);
        ids.push_back(local);
        text.push_back(key);
        ++current[key];
      }
      for (auto [key, count] : current) {
        adj += previous[key] * count;
        overall += all[key] * count;
        all[key] += count;
      }
      previous.swap(current);
      if (adj != o.adj || overall != o.total)
        return 2;
    }
    if (all.size() != v.distinct || size_t(ranges::count_if(all, [](auto kv) {
                                      return kv.second == 1;
                                    })) != v.singles)
      return 3;
    size_t win = min(size_t(100), text.size());
    vector<double> expected;
    for (size_t j = win; win && j <= text.size(); ++j) {
      set<int> distinct(text.begin() + j - win, text.begin() + j);
      expected.push_back(double(distinct.size()) / win);
    }
    if (mattr(ids, v.types.size()) != avg(expected))
      return 4;
  }
}
