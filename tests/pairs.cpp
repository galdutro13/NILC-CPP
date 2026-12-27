#include <random>
#include "standard.hpp"
using namespace std;
using Vec = array<double, 300>;
#include "aggregate.hpp"
#include "embedding.hpp"
#include "gpu_pairs.hpp"
#include "pairs.hpp"

string printed(double value) {
  char buffer[64];
  auto end = to_chars(buffer, buffer + 64, value, chars_format::fixed, 5);
  return string(buffer, end.ptr);
}
int main() {
  mt19937_64 rng(1245);
  uniform_real_distribution<double> noise(-.001, .001);
  for (int mode = 0; mode < 5; mode++)
    for (int n : {0,  1,  2,  13, 14, 15, 16,  17,  18,  20,
                  31, 32, 33, 63, 64, 65, 299, 300, 301, 509}) {
      vector<Embedding> rows(n);
      for (int i = 0; i < n; i++) {
        auto &v = rows[i];
        if (mode == 4 && i % 2 == 0)
          continue;
        v.single = mode == 0 || (mode >= 2 && rng() % 2);
        for (auto &x : v.x)
          x = v.single ? double(float(noise(rng))) : noise(rng);
        if (mode == 3 && i >= 3)
          v = rows[i % 3];
        v.measure();
      }
      Within w;
      vector<double> within;
      for (int i = 0; i < n;) {
        w.close(i);
        int stop = min(n, i + 1 + int(rng() % 70));
        for (int j = i; j < stop; j++)
          for (int k = i; k < j; k++)
            within.push_back(cosine(rows[k], rows[j]));
        w.close(stop);
        i = stop;
      }
      auto expected = referenceMean(rows), actual = meanCosine(rows, &w);
      auto sigma = deviation(within);
      if (sigma != w.stream(rows) ||
          nearbyint(sigma * 1e5) != nearbyint(w.result(rows) * 1e5))
        return 3;
      if (printed(expected) != printed(actual) ||
          abs(expected - actual) > 1e-12)
        return 1;
    }
  // A single nonzero pair among 300. Tune it to straddle a decimal tie.
  vector<Embedding> rows(25);
  for (double d : {-1e-15, 0., 1e-15}) {
    double z = 300 * .000005 + d;
    rows[0].x[0] = 1;
    rows[0].measure();
    rows[1].x[0] = z;
    rows[1].x[1] = sqrt(1 - z * z);
    rows[1].measure();
    if (meanCosine(rows) != referenceMean(rows))
      return 2;
  }
}
