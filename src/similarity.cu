#include "gpu_pairs.hpp"
#include <cuda_runtime.h>
#include <algorithm>
#include <atomic>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <mutex>
#include <vector>
#include <stdexcept>

namespace nilc {
namespace {
void check(cudaError_t e) {
  if (e != cudaSuccess)
    throw std::runtime_error(cudaGetErrorString(e));
}
constexpr int side = 16, dim = 300, threads = side * side;
__device__ PairTotals warpSum(PairTotals t) {
#pragma unroll
  for (int d = 16; d > 0; d >>= 1) {
    t.all += __shfl_down_sync(0xffffffff, t.all, d);
    t.within += __shfl_down_sync(0xffffffff, t.within, d);
    t.squared += __shfl_down_sync(0xffffffff, t.squared, d);
  }
  return t;
}
__device__ void reduce(PairTotals x, PairTotals *out) {
  __shared__ PairTotals parts[threads / 32];
  int j = threadIdx.x;
  x = warpSum(x);
  if (j % 32 == 0)
    parts[j / 32] = x;
  __syncthreads();
  if (j < 32) {
    auto z = warpSum(j < threads / 32 ? parts[j] : PairTotals{});
    if (!j)
      *out = z;
  }
}
// One 16x16 tile from the strict lower triangle. Each thread retains
// the 300 float32 additions of the scalar dot product in their original
// order. Odd row pitch avoids shared-memory bank aliasing.
__global__ void tiles(const float *__restrict__ matrix,
                      const float *__restrict__ norms,
                      const size_t *__restrict__ first, int n,
                      PairTotals *__restrict__ output) {
  int col = blockIdx.x, row = blockIdx.y;
  if (col > row)
    return;
  __shared__ float a[side][dim + 1], b[side][dim + 1];
  int t = threadIdx.x;
  for (int k = t; k < side * dim; k += threads) {
    int r = k / dim, j = k % dim;
    if (row * side + r < n)
      a[r][j] = matrix[row * side * dim + k];
    if (col * side + r < n)
      b[r][j] = matrix[col * side * dim + k];
  }
  __syncthreads();
  int i = row * side + t / side, j = col * side + t % side;
  PairTotals value{};
  if (i < n && j < i) {
    float dot = 0;
#pragma unroll 8
    for (int k = 0; k < dim; k++)
      dot = __fadd_rn(dot, __fmul_rn(a[t / side][k], b[t % side][k]));
    value.all = __fdiv_rn(dot, __fmul_rn(norms[i], norms[j]));
    if (j >= first[i]) {
      value.within = value.all;
      value.squared = value.all * value.all;
    }
  }
  reduce(value, output + row * (row + 1) / 2 + col);
}
__global__ void fold(const PairTotals *in, int count, PairTotals *out) {
  int j = blockIdx.x * threads + threadIdx.x;
  PairTotals value{};
  for (int i = j; i < count; i += gridDim.x * threads) {
    value.all += in[i].all;
    value.within += in[i].within;
    value.squared += in[i].squared;
  }
  reduce(value, out + blockIdx.x);
}
struct Buffer {
  int id, capacity;
  cudaStream_t stream = nullptr;
  uint8_t *host = nullptr, *data = nullptr;
  PairTotals *partial = nullptr, *result = nullptr;
  explicit Buffer(int dev, int n) : id(dev), capacity(n) {}
  static size_t bytes(int rows) {
    return size_t(rows) * ((dim + 1) * sizeof(float) + sizeof(size_t));
  }
  void init() {
    int blocks = (capacity + side - 1) / side;
    check(cudaStreamCreateWithFlags(&stream, cudaStreamNonBlocking));
    check(cudaMallocHost(&host, bytes(capacity)));
    check(cudaMalloc(&data, bytes(capacity)));
    check(cudaMalloc(&partial, blocks * (blocks + 1) / 2 * sizeof(PairTotals)));
    check(cudaMalloc(&result, 256 * sizeof(PairTotals)));
  }
  ~Buffer() {
    cudaSetDevice(id);
    if (stream)
      cudaStreamSynchronize(stream);
    if (data)
      cudaFree(data);
    if (host)
      cudaFreeHost(host);
    if (partial)
      cudaFree(partial);
    if (result)
      cudaFree(result);
    if (stream)
      cudaStreamDestroy(stream);
  }
};
struct CudaPairs final : PairDevice {
  int id;
  mutable std::mutex lock;
  mutable std::vector<std::unique_ptr<Buffer>> idle;
  mutable std::atomic<unsigned long long> calls{0}, pairs{0}, sent{0};
  bool report = std::getenv("NILC_CUDA_STATS");
  CudaPairs(int dev, size_t threshold) : PairDevice(threshold), id(dev) {}
  PairTotals run(const void *rows, const float *norms, const size_t *first,
                 int n) const override {
    if (n < 2 || n > capacity)
      throw std::invalid_argument("invalid similarity batch");
    check(cudaSetDevice(id));
    std::unique_ptr<Buffer> buffer;
    {
      std::lock_guard<std::mutex> guard(lock);
      for (auto it = idle.begin(); it != idle.end(); ++it) {
        if ((*it)->capacity >= n) {
          buffer = std::move(*it);
          idle.erase(it);
          break;
        }
      }
    }
    if (!buffer) {
      int limit = 1024;
      while (limit < n)
        limit *= 2;
      buffer = std::make_unique<Buffer>(id, limit);
      buffer->init();
    }
    auto &w = *buffer;
    size_t boundary = n * dim * sizeof(float);
    size_t norm = boundary + n * sizeof(size_t);
    std::memcpy(w.host, rows, boundary);
    std::memcpy(w.host + boundary, first, n * sizeof(size_t));
    std::memcpy(w.host + norm, norms, n * sizeof(float));
    int blocks = (n + side - 1) / side;
    int count = blocks * (blocks + 1) / 2;
    int finalBlocks = std::min(256, (count + threads - 1) / threads);
    check(cudaMemcpyAsync(w.data, w.host, Buffer::bytes(n),
                          cudaMemcpyHostToDevice, w.stream));
    tiles<<<dim3(blocks, blocks), threads, 0, w.stream>>>(
        reinterpret_cast<float *>(w.data),
        reinterpret_cast<float *>(w.data + norm),
        reinterpret_cast<size_t *>(w.data + boundary), n, w.partial);
    check(cudaGetLastError());
    fold<<<finalBlocks, threads, 0, w.stream>>>(w.partial, count, w.result);
    check(cudaGetLastError());
    check(cudaMemcpyAsync(w.host, w.result, finalBlocks * sizeof(PairTotals),
                          cudaMemcpyDeviceToHost, w.stream));
    check(cudaStreamSynchronize(w.stream));
    long double all = 0, within = 0, squared = 0;
    for (int i = 0; i < finalBlocks; i++) {
      auto &p = reinterpret_cast<PairTotals *>(w.host)[i];
      all += p.all;
      within += p.within;
      squared += p.squared;
    }
    if (report) {
      calls++;
      pairs += size_t(n) * (n - 1) / 2;
      sent += n;
    }
    {
      std::lock_guard<std::mutex> guard(lock);
      idle.push_back(std::move(buffer));
    }
    return {double(all), double(within), double(squared)};
  }
  ~CudaPairs() {
    if (report)
      std::fprintf(stderr, "pairs gpu=%d calls=%llu vectors=%llu pairs=%llu\n",
                   id, calls.load(), sent.load(), pairs.load());
  }
};
} // namespace
std::shared_ptr<PairDevice> make_pairs(int id, size_t n) {
  return std::make_shared<CudaPairs>(id, n);
}
} // namespace nilc
