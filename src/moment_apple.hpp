#pragma once
#include <cstddef>

namespace nilc {
// A is k by m, B is k by n. Dimensions and pitches are bounded by 320.
// Writes A' B, or only its lower triangle for A == B.
// Returns false for the portable kernel on unsupported systems.
bool momentProduct(std::size_t k, std::size_t m, std::size_t n, const double *a,
                   std::size_t lda, const double *b, std::size_t ldb,
                   double *out);
} // namespace nilc
