#include <random>
#include "standard.hpp"
using namespace std;
using Vec = array<double, 300>;
#include "embedding.hpp"
#include "projection.hpp"
#include "basis.hpp"

int main() {
  mt19937 random(27375);
  for (unsigned mode = 0; mode < 7; mode++) {
    SingleSolver s;
    s.verify = true;
    Basis b;
    vector<Embedding> cols;
    for (int i = 0; i < 47; i++) {
      Embedding v;
      v.single = true;
      for (auto &x : v.x)
        x = float(normal_distribution<double>()(random));
      if (i) {
        if (mode == 1 || (mode == 2 && i % 3 == 1) ||
            (mode == 3 && random() % 2))
          v = cols[random() % i];
        if (mode == 4)
          for (int k = 0; k < 300; k++)
            v.x[k] = float(cols.front().x[k] + 1e-7 * v.x[k]);
        if (mode == 5 && i % 5 == 1)
          v.x = {};
      }
      if (mode == 6) {
        v.x = {};
        v.x[random() % 13] = 1;
      }
      v.measure();
      b.project(v.x, true, v.single);
      double score = s.score(cols, v, b.q);
      if (!isfinite(score))
        return 1;
      cols.push_back(v);
    }
  }
}
