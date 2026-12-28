#include "span_data.hpp"

int main(int argc, char **argv) {
  for (bool fullRank : {false, true}) {
    Series axes(304, 0);
    for (size_t i = 0; i < axes.v.size(); ++i) {
      auto &v = axes.v[i];
      v.x.fill(0);
      v.x[i >= 300 ? 0 : (fullRank ? i : min(i, size_t(1)))] = 1;
      v.measure();
      axes.raw[i] = v.x;
    }
    vector<double> scores(303);
    if (!axes.run(scores))
      return 4;
    for (size_t i = 1; i < axes.v.size(); ++i) {
      double expected = i >= (fullRank ? 300 : 2);
      if (abs(scores[i - 1] - expected) > 1e-12)
        return 5;
    }
  }
#ifdef __AVX512F__
  std::mt19937_64 gen(301);
  std::uniform_real_distribution<> uniform(-.01, .01);
  auto h = Householder::storage();
  Householder::Panel source;
  for (auto &row : source.x)
    for (auto &x : row)
      x = uniform(gen);
  for (int i = 0; i < 300; i++) {
    for (auto &x : h[i].vector)
      x = uniform(gen);
    h[i].tau = uniform(gen);
  }
  for (int count : {0, 1, 2, 3, 8, 23, 64, 120, 219, 297, 298, 299, 300}) {
    auto original = source;
    original.apply(h, count);
    for (int mode : {1, 2}) {
      auto optimized = source;
      optimized.transform(h, count, mode);
      if (memcmp(original.x, optimized.x, sizeof(source.x)))
        return 3;
    }
  }
#endif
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
