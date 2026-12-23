#include "span_data.hpp"
#include "gpu_span.hpp"
struct Example {
  Series data;
  vector<double> control, scores;
  vector<Vec> prefix;
  bool cpuSafe;
  Example(int n, int mode) : data(n, mode), control(n - 1), scores(n - 1) {
    Pool p;
    for (int i = 0; i < n - 301; i++) {
      p.add(data.index, data.words[i]);
      prefix.push_back(p.get().x);
    }
    cpuSafe = data.run(control);
  }
  nilc::SpanJob job() {
    return {data.v.data(), sizeof(Embedding),  offsetof(Embedding, norm),
            prefix.data(), int(data.v.size()), scores.data()};
  }
};
int main(int argc, char **argv) {
  if (argc < 2)
    throw invalid_argument("supply a device index");
  bool perf = argc > 2 && string_view(argv[2]) == "--time";
  auto device = nilc::make_span(stoi(argv[1]));
  double worst = 0;
  size_t checks = 0;
  using Clock = chrono::steady_clock;
  for (int mode = 0; mode < 7; mode++) {
    vector<unique_ptr<Example>> batch;
    vector<nilc::SpanJob> jobs;
    for (int n : {2, 15, 16, 17, 32, 64, 97, 128, 199, 299, 300, 301, 302, 317,
                  384, 530, 1024, 1325}) {
      if ((mode == 4 && n > 300) || (mode == 6 && n <= 301))
        continue;
      auto &e = batch.emplace_back(make_unique<Example>(n, mode));
      jobs.push_back(e->job());
    }
    device->run(jobs);
    for (int i = 0; i < int(jobs.size()); i++) {
      auto &e = *batch[i];
      auto &j = jobs[i];
      auto ref = e.data.original();
      auto eq = [](double a, double b) {
        return nearbyint(a * 1e5) == nearbyint(b * 1e5);
      };
      if ((mode == 0 && !j.safe) || (mode == 4 && j.safe && j.n > 2) ||
          (j.safe && (!eq(avg(ref), avg(e.scores)) ||
                      !eq(deviation(ref), deviation(e.scores))))) {
        cerr << "QR mismatch at " << mode << " " << j.n << " " << j.safe << " "
             << avg(e.scores) << " " << avg(ref) << "\n";
        return 1;
      }
      if (j.safe) {
        for (int k = 0; k < j.n - 1; k++) {
          if (!isfinite(e.scores[k]))
            return 2;
          worst = max(worst, abs(e.scores[k] - ref[k]));
        }
        checks++;
      }
    }
  }
  cerr << "accepted=" << checks << " max individual difference=" << worst
       << "\n";
  if (!perf)
    return 0;
  cout << "mode,sentences,batch,cpu_us_each,cuda_us_each,ratio\n";
  double guard = 0;
  for (int mode = 0; mode < 3; mode++)
    for (int n : {32, 64, 96, 128, 192, 256, 300, 301, 384, 512, 1024}) {
      Example e(n, mode);
      vector<nilc::SpanJob> jobs;
      for (int count : {1, 8, 32, 64}) {
        if (count * (n + max(0, n - 301)) > 65000)
          continue;
        jobs.assign(count, e.job());
        device->run(jobs);
        auto clock = [&](bool gpu) {
          vector<double> times;
          int reps = n > 300 ? 5 : 11;
          for (int r = 0; r < reps; r++) {
            const auto start = Clock::now();
            if (gpu)
              device->run(jobs);
            else
              e.data.run(e.scores);
            times.push_back(
                chrono::duration<double, micro>(Clock::now() - start).count() /
                (gpu ? count : 1));
            guard += e.scores[r % (n - 1)];
          }
          ranges::sort(times);
          return times[times.size() / 2];
        };
        auto cpu = clock(false), gpu = clock(true);
        cout << mode << "," << n << "," << count << "," << cpu << "," << gpu
             << "," << cpu / gpu << "\n"
             << flush;
      }
    }
  return !isfinite(guard);
}
