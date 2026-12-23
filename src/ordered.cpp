// Netlib BLAS fast paths for the tall, column-major panels of DGELSD.
// Every output retains the reference order of multiplications and additions.
// Vectorize across independent outputs only, with FP contraction disabled.
// Build this small library only for the CLI, never for other applications.
#include "transpose.hpp"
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
    return p ? std::atoi(p) : 127;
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
#ifdef __AVX512F__
  if (m >= 8 && (modes() & 64)) {
    if (modes() & 128)
      for (; j + 16 <= n; j += 16)
        nilc::ordered_columns<2>(m, a + j * lda, lda, alpha, x, y + j);
    for (; j + 8 <= n; j += 8)
      nilc::ordered_columns<1>(m, a + j * lda, lda, alpha, x, y + j);
  }
#endif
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

// For A^T B, Netlib scales the finished dot products. Pack small blocks
// of A^T, then visit k in order for several columns of B at a time.
void cross(int m, int n, int k, D a, int lda, double alpha, D b, int ldb,
           double beta, double *__restrict c, int ldc) {
  constexpr int rows = 8, cols = 6;
  alignas(64) double panel[320][rows];
  int i = 0;
  for (; i + rows <= m; i += rows) {
    for (int r = 0; r < rows; r++)
      for (int p = 0; p < k; p++)
        panel[p][r] = a[p + (i + r) * lda];
    int j = 0;
    for (; j + cols <= n; j += cols) {
      alignas(64) double tile[cols][rows]{};
      for (int p = 0; p < k; p++) {
#pragma GCC unroll 6
        for (int q = 0; q < cols; q++) {
#pragma omp simd
          for (int r = 0; r < rows; r++)
            tile[q][r] += b[p + (j + q) * ldb] * panel[p][r];
        }
      }
      for (int q = 0; q < cols; q++) {
        auto y = c + i + (j + q) * ldc;
        for (int r = 0; r < rows; r++)
          y[r] =
              beta == 0 ? alpha * tile[q][r] : alpha * tile[q][r] + beta * y[r];
      }
    }
    for (; j < n; j++) {
      auto y = c + i + j * ldc;
      scale(rows, beta, y);
      mtv(k, rows, a + i * lda, lda, alpha, b + j * ldb, y);
    }
  }
  for (int j = 0; j < n; j++) {
    auto y = c + i + j * ldc;
    scale(m - i, beta, y);
    mtv(k, m - i, a + i * lda, lda, alpha, b + j * ldb, y);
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
  if (*m >= 1 && *m <= 320 && *n >= 1 && *n <= 320 && *lda >= *m &&
      *lda <= 32768 && *sx >= 1 && *sx <= 32768 && *sy >= 1 && *sy <= 32768 &&
      *alpha != 0 && (op == 'N' || op == 'T' || op == 'C') && (modes() & 8)) {
    alignas(64) double xx[320], yy[320];
    int nx = op == 'N' ? *n : *m, ny = op == 'N' ? *m : *n;
    for (int i = 0; i < nx; i++)
      xx[i] = x[i * *sx];
    if (*beta != 0)
      for (int i = 0; i < ny; i++)
        yy[i] = y[i * *sy];
    scale(ny, *beta, yy);
    if (op == 'N')
      mv(*m, *n, a, *lda, *alpha, xx, 1, yy);
    else
      mtv(*m, *n, a, *lda, *alpha, xx, yy);
    for (int i = 0; i < ny; i++)
      y[i * *sy] = yy[i];
    return;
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
  if (((*t & ~32) == 'T' || (*t & ~32) == 'C') && op == 'N' && *m >= 8 &&
      *m <= 32768 && *n >= 6 && *n <= 32768 && *k > 0 && *k <= 320 &&
      *lda >= *k && *lda <= 32768 && *ldb >= *k && *ldb <= 32768 &&
      *ldc >= *m && *ldc <= 32768 && *alpha != 0 && (modes() & 16)) {
    cross(*m, *n, *k, a, *lda, *alpha, b, *ldb, *beta, c, *ldc);
    return;
  }
  static auto orig = reference<decltype(&dgemm_)>("dgemm_");
  orig(t, u, m, n, k, alpha, a, lda, b, ldb, beta, c, ldc, len1, len2);
}

extern "C" void dger_(I m, I n, D alpha, D x, I sx, D y, I sy, double *a,
                      I lda) {
  if (*m > 0 && *m <= 32768 && *n > 0 && *n <= 32768 && *lda >= *m &&
      *lda <= 32768 && *sx == 1 && *sy >= 1 && *sy <= 32768 && *alpha != 0 &&
      (modes() & 32)) {
    for (int j = 0; j < *n; j++) {
      if (y[j * *sy] == 0)
        continue;
      auto p = *alpha * y[j * *sy];
      auto col = a + j * *lda;
#pragma omp simd
      for (int i = 0; i < *m; i++)
        col[i] += x[i] * p;
    }
    return;
  }
  static auto orig = reference<decltype(&dger_)>("dger_");
  orig(m, n, alpha, x, sx, y, sy, a, lda);
}
