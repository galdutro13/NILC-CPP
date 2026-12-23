#pragma once
#include <cstdint>
#include <cstddef>
#include <bit>
#include <cstring>

// Adapter to the unquantized PROBING binary of KenLM 0.3.0 only.
// Preserve KenLM's vocabulary keys, probe order, extension bits, and
// float32 backoff order. No vocabulary or n-gram pruning.
#ifdef __CUDACC__
#define NILC_GRAM __host__ __device__
#else
#define NILC_GRAM
#endif
namespace nilc::grams {
using Id = std::uint32_t;
using Key = std::uint64_t;
struct Value {
  float probability, backoff;
};
template <class V> struct Cell {
  Id low, high;
  V value;
  NILC_GRAM Key key() const { return low | Key(high) << 32; }
};
static_assert(sizeof(Cell<Id>) == 12 && sizeof(Cell<Value>) == 16 &&
              sizeof(Cell<float>) == 12);
template <class V> struct Table {
  const char *base = nullptr;
  Key count = 0, reciprocal = 0;
  NILC_GRAM Key bucket(Key k) const {
#ifdef __CUDA_ARCH__
    Key q = __umul64hi(k, reciprocal);
#else
    Key q = (__uint128_t(k) * reciprocal) >> 64;
#endif
    Key r = k - q * count;
    return r >= count ? r - count : r;
  }
  NILC_GRAM bool get(Key k, V &value) const {
    auto i = bucket(k);
    for (Key probes = 0; probes < count; probes++) {
      Cell<V> item;
      memcpy(&item, base + sizeof(item) * i, sizeof(item));
      auto id = item.key();
      if (id == k) {
        value = item.value;
        return true;
      }
      if (!id)
        return false;
      if (++i == count)
        i = 0;
    }
    return false;
  }
  void prefetch(Key k) const {
    __builtin_prefetch(base + bucket(k) * sizeof(Cell<V>), 0, 1);
  }
  std::size_t bytes() const { return count * sizeof(Cell<V>); }
};

NILC_GRAM inline Key join(Key current, Id previous) {
  // CombineWordHash, KenLM lm/search_hashed.hh
  return current * 8978948897894561157ULL ^
         (Key(1u + previous) * 17894857484156487943ULL);
}
NILC_GRAM inline Id bits(float x) {
#ifdef __CUDA_ARCH__
  return __float_as_uint(x);
#else
  return std::bit_cast<Id>(x);
#endif
}
NILC_GRAM inline float probability(float x) {
#ifdef __CUDA_ARCH__
  return __uint_as_float(__float_as_uint(x) | 0x80000000u);
#else
  return std::bit_cast<float>(bits(x) | 0x80000000u);
#endif
}
NILC_GRAM inline bool extension(float backoff) {
  return bits(backoff) != 0x80000000u;
}
NILC_GRAM inline bool dependent(float prob) { return (bits(prob) >> 31) == 0; }

// The state is reset at every original sentence. The previous word
// backoff is applied before the preceding bigram backoff on a miss.
struct State {
  float first, second;
  int length;
  NILC_GRAM float advance(Value u, const Value *b, const float *t) {
    int next = extension(u.backoff);
    float p = probability(u.probability);
    float pair = 0;
    int matched = 1;
    if (length && dependent(u.probability) && b) {
      pair = b->backoff;
      if (extension(pair))
        next = 2;
      p = probability(b->probability);
      matched = 2;
      if (length == 2 && dependent(b->probability) && t) {
        p = *t;
        matched = 3;
      }
    }
    if (length && matched == 1)
      p += first;
    if (length == 2 && matched <= 2)
      p += second;
    length = next;
    first = u.backoff;
    second = pair;
    return p;
  }
};
struct Tables {
  Table<Id> vocabulary;
  Table<Value> bigrams;
  Table<float> trigrams;
  const char *words = nullptr;
  Id count = 0, start = 0, end = 0;
  NILC_GRAM Value unigram(Id w) const {
    Value u;
    memcpy(&u, words + sizeof(Value) * w, sizeof(Value));
    return u;
  }
  NILC_GRAM Id lookup(Key k) const {
    Id index = 0;
    vocabulary.get(k, index);
    return index;
  }
  NILC_GRAM State initial() const { return {unigram(start).backoff, 0, 1}; }
};
} // namespace nilc::grams
#undef NILC_GRAM
