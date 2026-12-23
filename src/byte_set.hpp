#pragma once
#include <array>
#include <bit>
#include <string_view>
#include <cstdint>
#if defined(__AVX512VBMI__) && defined(__AVX512BW__)
#include <immintrin.h>
#endif
namespace nilc {
// Low six bits select a table byte, high two select a bit. The same
// classification table drives the scalar and vector paths.
struct ByteSet {
  alignas(64) std::array<unsigned char, 64> table{};
  constexpr void add(unsigned char c) { table[c & 63] |= 1u << (c >> 6); }
  constexpr bool contains(unsigned char c) const {
    return table[c & 63] & (1u << (c >> 6));
  }
#if defined(__AVX512VBMI__) && defined(__AVX512BW__)
  std::uint64_t mask(__m512i data) const {
    auto bits = _mm512_permutexvar_epi8(data, _mm512_load_si512(table.data()));
    auto high =
        _mm512_and_si512(_mm512_srli_epi16(data, 6), _mm512_set1_epi8(3));
    auto keys = _mm512_shuffle_epi8(_mm512_set1_epi32(0x08040201), high);
    return _mm512_test_epi8_mask(bits, keys);
  }
#endif
  template <class F> bool visit(std::string_view s, F emit) const {
    size_t i = 0;
#if defined(__AVX512VBMI__) && defined(__AVX512BW__)
    for (; i + 64 <= s.size(); i += 64) {
      auto m = mask(_mm512_loadu_si512(s.data() + i));
      while (m) {
        if (!emit(i + std::countr_zero(m)))
          return false;
        m &= m - 1;
      }
    }
#endif
    for (; i < s.size(); ++i)
      if (contains(s[i]) && !emit(i))
        return false;
    return true;
  }
  template <class F> void each(std::string_view s, F emit) const {
    visit(s, [&](size_t i) {
      emit(i);
      return true;
    });
  }
};
} // namespace nilc
