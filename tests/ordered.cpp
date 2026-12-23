#include <algorithm>
#include <cstring>
#include <dlfcn.h>
#include <iostream>
#include <random>
#include <vector>
using namespace std;

using I = const int *;
using D = const double *;
using C = const char *;
extern "C" void dger_(I, I, D, D, I, D, I, double *, I);
extern "C" void dgemv_(C, I, I, D, D, I, D, I, D, double *, I, size_t);
extern "C" void dgemm_(C, C, I, I, I, D, D, I, D, I, D, double *, I, size_t,
                       size_t);

int main() {
  auto mv = reinterpret_cast<decltype(&dgemv_)>(dlsym(RTLD_NEXT, "dgemv_"));
  auto mm = reinterpret_cast<decltype(&dgemm_)>(dlsym(RTLD_NEXT, "dgemm_"));
  auto ger = reinterpret_cast<decltype(&dger_)>(dlsym(RTLD_NEXT, "dger_"));
  if (!ger || ger == &dger_ || !mv || !mm || mv == &dgemv_ || mm == &dgemm_)
    return 2;
  mt19937_64 rng(261223);
  auto data = [&](size_t length) {
    vector<double> a(length);
    for (double &x : a)
      if (rng() % 10)
        x = ldexp(uniform_real_distribution<>(-1, 1)(rng),
                  int(rng() % 51) - 25);
    return a;
  };
  const double scaling[] = {0., 1., -1., -.375, .001};
  for (int t = 0; t < 360; t++) {
    int m = 1 + rng() % 300, n = 1 + rng() % 300, k = 1 + rng() % 68;
    int lda = m + rng() % 6,
        sx = t % 7   ? 1
             : t % 2 ? 3
                     : -2,
        sy = t % 9 ? 1 : 2;
    double alpha = scaling[(t % 6 == 0) ? 0 : 1 + rng() % 4],
           beta = scaling[rng() % 5];
    for (char op : {'N', 'T', 'c'}) {
      auto a = data(lda * n), x = data(abs(sx) * (op == 'N' ? n : m));
      auto y = data(sy * (op == 'N' ? m : n) + 11), y0 = y;
      mv(&op, &m, &n, &alpha, a.data(), &lda, x.data(), &sx, &beta, y0.data(),
         &sy, 1);
      dgemv_(&op, &m, &n, &alpha, a.data(), &lda, x.data(), &sx, &beta,
             y.data(), &sy, 1);
      if (memcmp(y.data(), y0.data(), sizeof(double) * y.size())) {
        cerr << "dgemv mismatch " << op << " " << m << " " << n << " " << alpha
             << " " << beta << "\n";
        return 1;
      }
    }
    {
      auto a = data(lda * n + 11), a0 = a, x = data(m * abs(sx)),
           y = data(n * sy);
      ger(&m, &n, &alpha, x.data(), &sx, y.data(), &sy, a0.data(), &lda);
      dger_(&m, &n, &alpha, x.data(), &sx, y.data(), &sy, a.data(), &lda);
      if (memcmp(a.data(), a0.data(), sizeof(double) * a.size())) {
        cerr << "dger mismatch " << m << " " << n << " " << alpha << "\n";
        return 1;
      }
    }
    char op = t % 4 ? 'N' : 'T', op2 = "Ntc"[rng() % 3];
    if (op == 'T') {
      op2 = 'N';
      k = 1 + rng() % 328;
    }
    lda = (op == 'N' ? m : k) + rng() % 6;
    int ldb = (op2 == 'N' ? k : n) + rng() % 6, ldc = m + rng() % 5;
    auto a = data(lda * (op == 'N' ? k : m)),
         b = data(ldb * (op2 == 'N' ? n : k)), c = data(ldc * n + 11), c0 = c;
    mm(&op, &op2, &m, &n, &k, &alpha, a.data(), &lda, b.data(), &ldb, &beta,
       c0.data(), &ldc, 1, 1);
    dgemm_(&op, &op2, &m, &n, &k, &alpha, a.data(), &lda, b.data(), &ldb, &beta,
           c.data(), &ldc, 1, 1);
    if (memcmp(c.data(), c0.data(), sizeof(double) * c.size())) {
      cerr << "dgemm mismatch " << op << " " << op2 << " " << m << " " << n
           << " " << k << " " << alpha << " " << beta << "\n";
      return 1;
    }
  }
}
