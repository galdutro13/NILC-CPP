// Netlib BLAS fast paths for the tall, column-major panels of DGELSD.
// Every output retains the reference order of multiplications and additions.
// Vectorize across independent outputs only, with FP contraction disabled.
// Build this small library only for the CLI, never for other applications.
#include <algorithm>
#include <array>
#include <cstdlib>
#include <cstdio>
#include <dlfcn.h>
#include <cstddef>

namespace {
using I = const int *;
using D = const double *;
using C = const char *;
template <class F> F reference(const char *name) {
  void *p = dlsym(RTLD_NEXT, name);
  if (!p) {
    std::fprintf(stderr, "Missing underlying BLAS routine %s\n", name);
    std::abort();
  }
  return reinterpret_cast<F>(p);
}
int modes() {
  static int value = [] {
    const char *p = std::getenv("NILC_BLAS");
    return p ? std::atoi(p) : 7;
  }();
  return value;
}

void scale(int m, double beta, double *y) {
  if (beta == 0)
    std::fill_n(y, m, 0.);
  else if (beta != 1)
    for (int i = 0; i < m; i++)
      y[i] *= beta;
}
void mv(int m, int n, D a, int lda, double alpha, D x, int inc,
        double *__restrict y) {
  // Amortize rereading y. Even a strided x needs just one read per column.
  constexpr int width = 8;
  int j = 0;
  for (; j + width <= n; j += width) {
    double p[width];
    for (int k = 0; k < width; k++)
      p[k] = alpha * x[(j + k) * inc];
    auto col = a + j * lda;
#pragma omp simd
    for (int i = 0; i < m; i++) {
      double s = y[i];
#pragma GCC unroll 8
      for (int k = 0; k < width; k++)
        s += p[k] * col[i + k * lda];
      y[i] = s;
    }
  }
  for (; j < n; j++) {
    auto p = alpha * x[j * inc];
#pragma omp simd
    for (int i = 0; i < m; i++)
      y[i] += p * a[i + j * lda];
  }
}
void mtv(int m, int n, D a, int lda, double alpha, D x, double *__restrict y) {
  // Transposed GEMV is a dot product for every column. Reassociating
  // these sums changes singular values near the cutoff. Interleave eight.
  int j = 0;
  for (; j + 8 <= n; j += 8) {
    double p[8]{};
    auto start = a + j * lda;
    for (int i = 0; i < m; i++) {
#pragma GCC unroll 8
      for (int k = 0; k < 8; k++)
        p[k] += x[i] * start[i + k * lda];
    }
    for (int k = 0; k < 8; k++)
      y[j + k] += alpha * p[k];
  }
  for (; j < n; j++) {
    double p = 0;
    for (int i = 0; i < m; i++)
      p += a[i + j * lda] * x[i];
    y[j] += alpha * p;
  }
}

template <bool transB>
void mm(int m, int n, int k, D a, int lda, double alpha, D b, int ldb,
        double beta, double *__restrict c, int ldc) {
  constexpr int rows = 16, cols = 6;
  alignas(64) double tmp[64][cols];
  int j = 0;
  auto rhs = [&](int p, int q) {
    return alpha * (transB ? b[q + p * ldb] : b[p + q * ldb]);
  };
  for (; j + cols <= n; j += cols) {
    for (int p = 0; p < k; p++)
      for (int q = 0; q < cols; q++)
        tmp[p][q] = rhs(p, j + q);
    int i = 0;
    for (; i + rows <= m; i += rows) {
      alignas(64) double tile[cols][rows]{};
      if (beta != 0)
        for (int q = 0; q < cols; q++)
          for (int r = 0; r < rows; r++)
            tile[q][r] = beta * c[i + r + (j + q) * ldc];
      for (int p = 0; p < k; p++) {
        auto lhs = a + i + p * lda;
#pragma GCC unroll 6
        for (int q = 0; q < cols; q++) {
#pragma omp simd
          for (int r = 0; r < rows; r++)
            tile[q][r] += tmp[p][q] * lhs[r];
        }
      }
      for (int q = 0; q < cols; q++)
        for (int r = 0; r < rows; r++)
          c[i + r + (j + q) * ldc] = tile[q][r];
    }
    for (int q = 0; q < cols; q++) {
      auto y = c + (j + q) * ldc;
      scale(m - i, beta, y + i);
      for (int p = 0; p < k; p++) {
#pragma omp simd
        for (int r = i; r < m; r++)
          y[r] += tmp[p][q] * a[r + p * lda];
      }
    }
  }
  for (; j < n; j++) {
    auto y = c + j * ldc;
    scale(m, beta, y);
    mv(m, k, a, lda, alpha, transB ? b + j : b + j * ldb, transB ? ldb : 1, y);
  }
}
} // namespace
extern "C" void dgemv_(C t, I m, I n, D alpha, D a, I lda, D x, I sx, D beta,
                       double *y, I sy, size_t len) {
  const int op = *t & ~32;
  if (*m >= 1 && *n >= 1 && *m <= 32768 && *n <= 32768 && *lda >= *m &&
      *lda <= 32768 && *sy == 1 && *alpha != 0) {
    if (op == 'N' && *sx > 0 && *sx <= 32768 && (modes() & 1)) {
      scale(*m, *beta, y);
      mv(*m, *n, a, *lda, *alpha, x, *sx, y);
      return;
    }
    if ((op == 'T' || op == 'C') && *sx == 1 && (modes() & 2)) {
      scale(*n, *beta, y);
      mtv(*m, *n, a, *lda, *alpha, x, y);
      return;
    }
  }
  static auto orig = reference<decltype(&dgemv_)>("dgemv_");
  orig(t, m, n, alpha, a, lda, x, sx, beta, y, sy, len);
}
extern "C" void dgemm_(C t, C u, I m, I n, I k, D alpha, D a, I lda, D b, I ldb,
                       D beta, double *c, I ldc, size_t len1, size_t len2) {
  int op = *u & ~32;
  if ((*t & ~32) == 'N' && (op == 'N' || op == 'T' || op == 'C') && *m >= 16 &&
      *n >= 6 && *k > 0 && *k <= 64 && *m <= 32768 && *n <= 32768 &&
      *lda >= *m && *lda <= 32768 && *ldb >= (op == 'N' ? *k : *n) &&
      *ldb <= 32768 && *ldc >= *m && *ldc <= 32768 && *alpha != 0 &&
      (modes() & 4)) {
    if (op == 'N')
      mm<false>(*m, *n, *k, a, *lda, *alpha, b, *ldb, *beta, c, *ldc);
    else
      mm<true>(*m, *n, *k, a, *lda, *alpha, b, *ldb, *beta, c, *ldc);
    return;
  }
  static auto orig = reference<decltype(&dgemm_)>("dgemm_");
  orig(t, u, m, n, k, alpha, a, lda, b, ldb, beta, c, ldc, len1, len2);
}
