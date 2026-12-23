#pragma once
#if defined(__AVX512F__)
#include <immintrin.h>
namespace nilc {
// Transpose a tile of independent dot products. Element i of a row
// belongs to output column i. Add the rows strictly in original order.
inline __m512d ordered_tile(__m512d p, const double *a, int lda,
                            const double *x) {
  __m512d v = _mm512_loadu_pd(x);
  __m512d cols[8], pairs[8], halves[8], rows[8];
#pragma GCC unroll 8
  for (int j = 0; j < 8; j++)
    cols[j] = _mm512_mul_pd(v, _mm512_loadu_pd(a + j * lda));
#pragma GCC unroll 4
  for (int j = 0; j < 8; j += 2) {
    pairs[j] = _mm512_maskz_unpacklo_pd(0xff, cols[j], cols[j + 1]);
    pairs[j + 1] = _mm512_maskz_unpackhi_pd(0xff, cols[j], cols[j + 1]);
  }
#pragma GCC unroll 2
  for (int j = 0; j < 8; j += 4) {
#pragma GCC unroll 2
    for (int r = 0; r < 2; r++) {
      halves[j + r] = _mm512_maskz_shuffle_f64x2(0xff, pairs[j + r],
                                                 pairs[j + r + 2], 0x88);
      halves[j + r + 2] = _mm512_maskz_shuffle_f64x2(0xff, pairs[j + r],
                                                     pairs[j + r + 2], 0xdd);
    }
  }
#pragma GCC unroll 4
  for (int r = 0; r < 4; r++) {
    rows[r] = _mm512_maskz_shuffle_f64x2(0xff, halves[r], halves[r + 4], 0x88);
    rows[r + 4] =
        _mm512_maskz_shuffle_f64x2(0xff, halves[r], halves[r + 4], 0xdd);
  }
#pragma GCC unroll 8
  for (int r = 0; r < 8; r++)
    p = _mm512_add_pd(p, rows[r]);
  return p;
}
template <int groups>
inline void ordered_columns(int m, const double *a, int lda, double alpha,
                            const double *x, double *y) {
  __m512d p[groups]{};
  int i = 0;
  for (; i + 8 <= m; i += 8) {
#pragma GCC unroll 4
    for (int j = 0; j < groups; j++)
      p[j] = ordered_tile(p[j], a + i + 8 * j * lda, lda, x + i);
  }
#pragma GCC unroll 4
  for (int j = 0; j < groups; j++) {
    alignas(64) double tmp[8];
    _mm512_store_pd(tmp, p[j]);
    for (int r = i; r < m; r++) {
#pragma GCC unroll 8
      for (int k = 0; k < 8; k++)
        tmp[k] += x[r] * a[r + (j * 8 + k) * lda];
    }
    auto out = y + 8 * j;
    auto v = _mm512_mul_pd(_mm512_set1_pd(alpha), _mm512_load_pd(tmp));
    _mm512_storeu_pd(out, _mm512_add_pd(_mm512_loadu_pd(out), v));
  }
}
} // namespace nilc
#endif
