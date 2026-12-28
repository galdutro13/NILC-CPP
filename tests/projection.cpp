#include <random>
#include "standard.hpp"
using namespace std;
using Vec = array<double, 300>;
#include "embedding.hpp"
#include "projection.hpp"
#include "basis.hpp"

int main() {
  for (bool single : {true, false})
    for (int power : {-10, 0, 10})
      for (double height : {0., 1., 2.}) {
        double scale = ldexp(1., power);
        vector<Embedding> a(2);
        a[0].x[0] = a[0].x[1] = a[1].x[0] = scale;
        a[1].x[1] = scale * (1. + ldexp(1., -23));
        Embedding target;
        target.x[0] = scale;
        target.x[1] = -scale;
        target.x[2] = height * scale;
        for (auto p : {&a[0], &a[1], &target}) {
          p->single = single;
          p->measure();
        }
        double expected = sqrt(2. / (2. + height * height));
        LeastSquares direct;
        auto score = direct.project(a, target);
        if (direct.rank != 2 || abs(score - expected) > 1e-8)
          return 2;
      }
  mt19937 random(27375);
  for (unsigned mode = 0; mode < 7; mode++) {
    LeastSquares direct;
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
      double score = b.project(v.x, true);
      double original = i ? direct.project(cols, v) : 0.;
      if (!isfinite(score) || !isfinite(original) || abs(score) > 1 + 1e-12 ||
          nearbyint(original * 1e5) != nearbyint(score * 1e5)) {
        cerr << "mode=" << mode << " i=" << i << " SVD=" << setprecision(17)
             << original << " basis=" << score << "\n";
        return 1;
      }
      cols.push_back(v);
    }
  }
}
