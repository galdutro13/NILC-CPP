// Isolate the new Accelerate CBLAS symbols from the Netlib LP64 solver.
// The projection code must continue to use the pinned Netlib routines.
#include "moment_apple.hpp"
#include <Availability.h>
#if __MAC_OS_X_VERSION_MAX_ALLOWED >= 150000
#define ACCELERATE_NEW_LAPACK
#include <Accelerate/Accelerate.h>
#endif

namespace nilc {
bool momentProduct(std::size_t k, std::size_t m, std::size_t n, const double *a,
                   std::size_t lda, const double *b, std::size_t ldb,
                   double *out) {
#if __MAC_OS_X_VERSION_MAX_ALLOWED >= 150000
  if (__builtin_available(macOS 15.0, *)) {
    // OpenMP already owns the document workers. This setting is local
    // to the calling thread, including when the engine is used as a library.
    auto saved = BLASGetThreading();
    if (BLASSetThreading(BLAS_THREADING_SINGLE_THREADED))
      return false;
    if (a == b)
      cblas_dsyrk(CblasRowMajor, CblasLower, CblasTrans, int(m), int(k), 1., a,
                  int(lda), 0., out, int(n));
    else
      cblas_dgemm(CblasRowMajor, CblasTrans, CblasNoTrans, int(m), int(n),
                  int(k), 1., a, int(lda), b, int(ldb), 0., out, int(n));
    BLASSetThreading(saved);
    return true;
  }
#endif
  return false;
}
} // namespace nilc
