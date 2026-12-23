#pragma once
#include <cstddef>
#include <memory>
#include <span>

namespace nilc {
// rows points to n embeddings with x[300] at offset zero and a double
// denominator at normOffset. Prefixes contain max(0,n-301) dense vectors.
struct SpanJob {
  const void *rows;
  size_t stride, normOffset;
  const void *prefixes;
  int n;
  double *scores;
  bool safe = false;
};
struct SpanDevice {
  static constexpr int capacity = 1325;
  virtual ~SpanDevice() = default;
  virtual void run(std::span<SpanJob>) const = 0;
};
std::shared_ptr<SpanDevice> make_span(int gpu);
} // namespace nilc
