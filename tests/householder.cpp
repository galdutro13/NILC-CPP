#include "span_data.hpp"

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
