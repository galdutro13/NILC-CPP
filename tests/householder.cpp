#include <bits/stdc++.h>
#include "index.hpp"
using namespace std;
namespace lexical = nilc::lexical;
using Vec = lexical::Vector;
#include "aggregate.hpp"
#include "pool.hpp"
#include "basis.hpp"
#include "householder.hpp"

struct Series {
  vector<Vec> raw;
  lexical::Index index;
  vector<uint32_t> words;
  vector<size_t> ends;
  vector<Embedding> v;
  Series(size_t n, int mode) : raw(n) {
    mt19937 gen(1430);
    normal_distribution<float> normal;
    index.vectors = raw;
    for (size_t i = 0; i < n; i++) {
      auto &x = raw[i];
      for (auto &d : x)
        d = normal(gen);
      if (mode == 1 && i && i % 3)
        x = raw[gen() % i];
      if (mode == 2 && i > 3) {
        if (i % 5 == 0)
          x = {};
        else if (i % 13 == 0)
          x.fill(.001);
        else if (i % 3 == 0)
          x = raw[i / 3];
      }
      if (mode == 3 && i > 1 && i % 5 == 0)
        for (int j = 0; j < 300; j++)
          x[j] = raw[i - 1][j] + raw[i - 2][j];
      if (mode == 4 && i == 1)
        for (int j = 0; j < 300; j++)
          x[j] = raw[0][j] + 2e-12 * x[j];
      if (mode == 5 && i > 0 && i % 4 == 0)
        x.fill(.001);
      // Rank 299, repeated singles and a varying prefix which completes
      // the basis. A full basis always returns exactly 1.
      if (mode == 6 && i >= 300)
        x = raw[1];
      words.push_back(i);
      ends.push_back(i + 1);
      Embedding p;
      p.x = x;
      p.single = i % 3 == 1;
      p.measure();
      v.push_back(p);
    }
  }
  // Independent two-pass modified Gram-Schmidt reference. In particular,
  // at i == 300 discard the first vector and insert *no* prefix.
  vector<double> original() {
    Basis b;
    vector<double> s;
    Pool prefix;
    for (size_t i = 0; i < v.size(); i++) {
      if (i == 300) {
        b.q.clear();
        for (size_t j = 1; j < 300; j++)
          b.project(v[j].x, true);
      }
      size_t rank = b.q.size();
      if (i > 300 && rank < 300) {
        prefix.add(index, words[i - 301]);
        b.project(prefix.get().x, true);
      }
      bool temporary = b.q.size() > rank;
      auto value = b.project(v[i].x, !temporary, v[i].single);
      if (temporary) {
        b.q.resize(rank);
        b.project(v[i].x, true);
      }
      if (i)
        s.push_back(value);
    }
    return s;
  }
  bool run(vector<double> &s) {
    return Householder{}.run(v, index, words, ends, s);
  }
};
int main(int argc, char **argv) {
  bool timing = argc > 1 && string_view(argv[1]) == "--time";
  if (timing)
    cout << "mode,sentences,accepted,max_error,median_us\n";
  double guard = 0;
  for (int mode : {0, 1, 2, 3, 4, 5, 6})
    for (int n : {2, 23, 24, 32, 48, 64, 96, 128, 192, 256, 299, 300, 301, 302,
                  384, 512, 1024}) {
      if (timing && (mode >= 3))
        continue;
      if (!timing && (n == 512 || n == 1024))
        continue;
      if (mode == 6 && n < 302)
        continue;
      if (mode == 4 && n > 300)
        continue;
      Series data(n, mode);
      auto ref = data.original();
      vector<double> s(n - 1);
      bool safe = data.run(s);
      double d = 0;
      for (int i = 0; i < n - 1; i++) {
        if (!isfinite(s[i]))
          return 2;
        d = max(d, abs(s[i] - ref[i]));
      }
      auto eq = [](double a, double b) {
        return nearbyint(a * 1e5) == nearbyint(b * 1e5);
      };
      if ((safe && mode == 6 && d > 1e-9) ||
          (safe &&
           (!eq(avg(ref), avg(s)) || !eq(deviation(ref), deviation(s)))) ||
          (!safe && mode == 0) || (safe && mode == 4 && n > 2)) {
        cerr << "mode=" << mode << " n=" << n << " safe=" << safe << " d=" << d
             << " mean=" << avg(ref) << "/" << avg(s) << "\n";
        return 1;
      }
      if (timing) {
        vector<double> times;
        for (int r = 0; r < (n <= 128 ? 51 : 15); r++) {
          using Clock = chrono::steady_clock;
          auto t = Clock::now();
          bool ok = data.run(s);
          times.push_back(
              chrono::duration<double, micro>(Clock::now() - t).count());
          guard += s[r % (n - 1)] + ok;
        }
        ranges::sort(times);
        cout << mode << ',' << n << ',' << safe << ',' << d << ','
             << times[times.size() / 2] << '\n';
      }
    }
  return !isfinite(guard);
}
