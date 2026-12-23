#include <algorithm>
#include <vector>
#include <random>
#include <chrono>
#include <iostream>
#include <cmath>
#include <cstdlib>
#include <dlfcn.h>

using I = const int *;
using D = const double *;
using C = const char *;
extern "C" void dgemv_(C, I, I, D, D, I, D, I, D, double *, I, size_t);

int main() {
  auto ref = reinterpret_cast<decltype(&dgemv_)>(dlsym(RTLD_NEXT, "dgemv_"));
  if (!ref || ref == &dgemv_)
    return 2;
  int mode =
      std::getenv("NILC_BLAS") ? std::atoi(std::getenv("NILC_BLAS")) : -1;
  std::mt19937_64 rng(512);
  int inc = 1;
  double alpha = -.625, beta = .75;
  for (auto [m, n] : std::vector<std::pair<int, int>>{{8, 8},
                                                      {23, 31},
                                                      {49, 31},
                                                      {150, 16},
                                                      {300, 32},
                                                      {300, 97},
                                                      {256, 192},
                                                      {300, 300},
                                                      {1057, 300},
                                                      {300, 1639}}) {
    int lda = (m <= 300) ? 300 : m + 2;
    std::vector<double> a(lda * n), x(m), y(n), z(n);
    for (auto &u : a)
      u = std::uniform_real_distribution<>(-1., 1.)(rng);
    for (auto &u : x)
      u = std::uniform_real_distribution<>(-1., 1.)(rng);
    auto call = [&](auto fn, auto &out) {
      fn("T", &m, &n, &alpha, a.data(), &lda, x.data(), &inc, &beta, out.data(),
         &inc, 1);
    };
    for (int i = 0; i < 7; i++) {
      call(ref, z);
      call(dgemv_, y);
    }
    if (z != y)
      return 3;
    int runs = std::max(5, 3000000 / (m * n));
    std::vector<double> us;
    for (int r = 0; r < 9; r++) {
      auto start = std::chrono::steady_clock::now();
      for (int i = 0; i < runs; i++)
        call(dgemv_, y);
      auto stop = std::chrono::steady_clock::now();
      us.push_back(
          std::chrono::duration<double, std::micro>(stop - start).count() /
          runs);
    }
    std::sort(us.begin(), us.end());
    std::cout << mode << ',' << m << ',' << n << ',' << lda << ',' << us[4]
              << '\n';
  }
}
