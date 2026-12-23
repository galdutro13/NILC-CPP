#pragma once
#include <cstddef>
namespace nilc {
void dense_cuda(int device, unsigned long long revision, const double *weights,
                const double *offset, const double *output, const double *bias,
                const double *input, double *result, std::size_t count);
}

#include <cstdint>
#include <memory>
#include <functional>
namespace nilc {
// All table references are absolute row numbers. The negative combined
// row selects the general seven-table lookup.
struct DeviceKey {
  int table[7], combined;
};
struct Segment {
  int begin, length;
  double margin;
};
struct DeviceNetwork {
  static constexpr int capacity = 16384;
  virtual ~DeviceNetwork() = default;
  // One byte per token, high bit set for decisions requiring CPU replay.
  virtual void evaluate(const DeviceKey *keys, const Segment *segments,
                        int sentences, uint8_t *labels, int words,
                        const std::function<void()> &overlap) const = 0;
};
struct DeviceWeights {
  const void *projected, *joined;
  size_t rows;
  bool mixed;
  const double *offset, *out, *bias, *transition, *initial;
};
std::shared_ptr<DeviceNetwork> upload_network(int id,
                                              const DeviceWeights &weights);
} // namespace nilc
