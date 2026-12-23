#pragma once
#include <cstddef>
#include <memory>
namespace nilc {
struct PairTotals {
  double all, within, squared;
};
struct PairDevice {
  static constexpr int capacity = 16384;
  const size_t minimum;
  explicit PairDevice(size_t threshold) : minimum(threshold) {}
  virtual ~PairDevice() = default;
  virtual PairTotals run(const void *rows, const float *norms,
                         const size_t *first, int n) const = 0;
};
std::shared_ptr<PairDevice> make_pairs(int device, size_t threshold);
} // namespace nilc
