#pragma once
#include <cstddef>
#include <limits>
namespace nilc {
// NumPy discards singular values below eps * max(m,n) * sigma_max.
// For a temporary first column at n>300, compare its QR residual with
// the same scale using the Frobenius norm as an upper estimate. The QR
// residual is not a singular value; this is a screening rule and never
// determines a rank or an exception by itself. Ignore numerical noise
// after orthogonalizing an already represented vector twice.
inline bool check_prefix(std::size_t n, double tail2, double column2,
                         double history2) {
  double cutoff = n * std::numeric_limits<double>::epsilon();
  return tail2 > 1.e-26 * column2 &&
         tail2 <= cutoff * cutoff * (history2 + column2);
}
} // namespace nilc
