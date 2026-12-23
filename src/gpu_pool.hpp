#pragma once
#include <functional>
#include <cstddef>
#include <cstdint>
#include <memory>

namespace nilc {
// One row per sentence and per preceding history. Paragraphs of more
// than one sentence receive an extra row at the appropriate boundary.
struct PoolStep {
  enum : int { Single = 1, History = 2, Paragraph = 4, Different = 8 };
  int end, paragraph, flags;
};
struct PoolGroup {
  int first, last;
};
struct PoolRow {
  double x[300];
};
struct PoolDevice {
  static constexpr int sentences = 2048, capacity = 32768;
  virtual ~PoolDevice() = default;
  virtual std::shared_ptr<const PoolRow>
  evaluate(const std::uint32_t *ids, int words, const PoolGroup *docs,
           int count, const PoolStep *steps, int n, int rows,
           const std::function<void()> &overlap) const = 0;
};
std::shared_ptr<PoolDevice> upload_pool(int device, const void *source,
                                        size_t vectors);
} // namespace nilc
