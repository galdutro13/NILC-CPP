#pragma once
#include <algorithm>
#include <chrono>
#include <vector>

// Exercise the same timed loop on CPU-only hosts. Decomposing the result
// checks its arity at compile time, including in optimized builds.
template <class Run>
double medianPairMicros(int repetitions, double &checksum, Run run) {
  using Clock = std::chrono::steady_clock;
  std::vector<double> times;
  times.reserve(repetitions);
  for (int r = 0; r < repetitions; ++r) {
    auto start = Clock::now();
    auto [all, squared] = run();
    checksum += all + squared;
    times.push_back(
        std::chrono::duration<double, std::micro>(Clock::now() - start)
            .count());
  }
  std::sort(times.begin(), times.end());
  return times[repetitions / 2];
}
