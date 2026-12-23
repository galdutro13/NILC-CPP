#pragma once
#include "gram_tables.hpp"
#include <memory>

namespace nilc::grams {
// Both boundary tokens are included, even when the original C string is
// empty. Positions are relative to this batch, never to an adjacent text.
struct Sentence {
  int begin, length;
};
struct GramDevice {
  static constexpr int capacity = 32768;
  virtual ~GramDevice() = default;
  virtual void evaluate(const Key *keys, int words, const Sentence *segments,
                        int count, float *results) const = 0;
};
std::shared_ptr<GramDevice> upload_grams(int device, const Tables &tables);
} // namespace nilc::grams
