// LD_PRELOAD diagnostic for the fallback BLAS operations, only for single
// worker microbenchmarks. Output is operation counts and matrix dimensions.
#include <chrono>
#include <cstdio>
#include <cstddef>
#include <dlfcn.h>
#include <cstdlib>
#include <map>
#include <string>
#include <tuple>

using I = const int *;
using D = const double *;
using C = const char *;
using Clock = std::chrono::steady_clock;
namespace {
struct Total {
  long calls = 0, elements = 0, ns = 0;
};
struct Results {
  std::map<std::tuple<std::string, int, int, int>, Total> counts;
  ~Results() {
    for (auto &[key, data] : counts) {
      auto &[name, m, n, k] = key;
      std::fprintf(stderr, "blas %s %d %d %d %ld %ld %ld\n", name.c_str(), m, n,
                   k, data.calls, data.elements, data.ns);
    }
  }
};
Results totals;
template <class F> F next(C name) {
  auto p = dlsym(RTLD_NEXT, name);
  if (!p)
    std::abort();
  return reinterpret_cast<F>(p);
}
struct Call {
  Total &result;
  Clock::time_point before;
  static int category(int n) {
    if (n <= 4)
      return n;
    if (n <= 16)
      return 16;
    if (n <= 32)
      return 32;
    if (n <= 64)
      return 64;
    if (n <= 128)
      return 128;
    if (n <= 256)
      return 256;
    if (n <= 300)
      return 300;
    return 301;
  }
  Call(std::string name, int m, int n, int k = 1)
      : result(totals.counts[{name, category(m), category(n), category(k)}]) {
    result.calls++;
    result.elements += long(m) * n * k;
    before = Clock::now();
  }
  ~Call() {
    result.ns += std::chrono::duration_cast<std::chrono::nanoseconds>(
                     Clock::now() - before)
                     .count();
  }
};
} // namespace
extern "C" void dgemv_(C t, I m, I n, D alpha, D a, I lda, D x, I sx, D beta,
                       double *y, I sy, size_t len) {
  static auto orig = next<decltype(&dgemv_)>("dgemv_");
  Call watch(std::string("mv") + *t + (*sx == 1 ? '1' : 'x') +
                 (*sy == 1 ? '1' : 'y'),
             *m, *n);
  orig(t, m, n, alpha, a, lda, x, sx, beta, y, sy, len);
}
extern "C" void dgemm_(C t, C u, I m, I n, I k, D alpha, D a, I lda, D b, I ldb,
                       D beta, double *c, I ldc, size_t l1, size_t l2) {
  static auto orig = next<decltype(&dgemm_)>("dgemm_");
  Call watch(std::string("mm") + *t + *u, *m, *n, *k);
  orig(t, u, m, n, k, alpha, a, lda, b, ldb, beta, c, ldc, l1, l2);
}
extern "C" void dger_(I m, I n, D alpha, D x, I sx, D y, I sy, double *a,
                      I lda) {
  static auto orig = next<decltype(&dger_)>("dger_");
  Call watch(std::string("ger") + (*sx == 1 ? '1' : 'x') +
                 (*sy == 1 ? '1' : 'y'),
             *m, *n);
  orig(m, n, alpha, x, sx, y, sy, a, lda);
}
