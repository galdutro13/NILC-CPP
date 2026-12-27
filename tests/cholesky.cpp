#include "span_data.hpp"
#include "cholesky.hpp"
int main(int argc, char **argv) {
#ifndef __AVX512F__
  return 77;
#else
  bool timing = argc > 1 && string_view(argv[1]) == "--time";
  if (timing)
    std::cout << "mode,n,accepted,error,normal,spd,ratio\n";
  double guard = 0;
  for (int mode = 0; mode <= 5; mode++)
    for (int n : {2, 7, 8, 9, 23, 24, 48, 65, 96, 128, 193, 256, 299, 300}) {
      Series data(n, mode);
      vector<double> actual(n - 1);
      auto expected = data.original();
      auto ok = Cholesky{}.run(data.v, actual);
      double d = 0;
      if (ok)
        for (int j = 0; j < n - 1; j++)
          d = max(d, abs(expected[j] - actual[j]));
      if ((ok && d > 1e-9) || (mode == 0 && n < 256 && !ok) ||
          (mode == 4 && ok))
        return 2;
      if (!timing)
        continue;
      auto time = [&](bool use) {
        vector<double> ts;
        for (int rep = 0; rep < 17; rep++) {
          auto t = chrono::steady_clock::now();
          guard += use ? Cholesky{}.run(data.v, actual) : data.run(actual);
          ts.push_back(
              chrono::duration<double, micro>(chrono::steady_clock::now() - t)
                  .count());
          guard += actual[rep % (n - 1)];
        }
        sort(ts.begin(), ts.end());
        return ts[ts.size() / 2];
      };
      auto a = time(false), b = time(true);
      cout << mode << "," << n << "," << ok << "," << d << "," << a << "," << b
           << "," << a / b << '\n';
    }
  return !isfinite(guard);
#endif
}
