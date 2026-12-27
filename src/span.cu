#include "gpu_span.hpp"
#include "conditioning.hpp"
#include <cuda_runtime.h>
#include <algorithm>
#include <cmath>
#include <cstring>
#include <mutex>
#include <stdexcept>
#include <vector>

namespace nilc {
namespace {
constexpr int d = 300, lanes = 32, warps = 16, values = (d + lanes - 1) / lanes;
constexpr unsigned mask = 0xffffffff;

void check(cudaError_t status) {
  if (status != cudaSuccess)
    throw std::runtime_error(cudaGetErrorString(status));
}
struct Row {
  double x[d], den;
};
struct Step {
  double energy, tail, score;
  int rank, inserted, unsafe;
};
struct Slice {
  int offset, n;
};
struct Warp {
  int lane;
  __device__ double total(double x) const {
#pragma unroll
    for (int s = 16; s; s >>= 1)
      x += __shfl_xor_sync(mask, x, s);
    return x;
  }
  struct Column {
    double v[values];
  };
  __device__ Column load(const Row &in) const {
    Column x;
#pragma unroll
    for (int j = 0; j < values; ++j) {
      int k = j * lanes + lane;
      x.v[j] = k < d ? in.x[k] : 0.;
    }
    return x;
  }
  __device__ double at(const Column &x, int k) const {
    double c = 0.;
#pragma unroll
    for (int j = 0; j < values; ++j)
      if (j == k / lanes)
        c = x.v[j];
    return __shfl_sync(mask, c, k % lanes);
  }
  __device__ void reflect(Column &x, const Row &basis, double tau) const {
    auto h = load(basis);
    double p = 0;
#pragma unroll
    for (int j = 0; j < values; ++j)
      p = __fma_rn(x.v[j], h.v[j], p);
    p = total(p) * tau;
#pragma unroll
    for (int j = 0; j < values; ++j)
      x.v[j] = __fma_rn(-p, h.v[j], x.v[j]);
  }
  __device__ void squares(const Column &x, int split, double &energy,
                          double &tail) const {
    double a = 0, b = 0;
#pragma unroll
    for (int j = 0; j < values; j++) {
      double t = x.v[j] * x.v[j];
      if (j * lanes + lane < split)
        a += t;
      else
        b += t;
    }
    energy = total(a);
    tail = total(b);
  }
  __device__ void store(const Column &x, int rank, Row &target, double *tau,
                        double rem) const {
    double c = at(x, rank);
    if (!lane)
      *tau = 1. / (rem * (rem + fabs(c)));
#pragma unroll
    for (int j = 0; j < values; ++j) {
      int k = j * lanes + lane;
      if (k < d)
        target.x[k] = k < rank ? 0. : k == rank ? c + copysign(rem, c) : x.v[j];
    }
  }
};
__device__ bool uncertain(double r, double n) {
  return !(r > n * 5e-12 || r < n * 2e-13 || n == 0.);
}
// The rank at the target is k. After inserting the target, its residual
// is parallel to coordinate k. Thus any additional column f contributes
// exactly ||residual||^2 f[k]^2 / ||f[k:]||^2 in the transformed basis.
// Later reflections do not modify f[k] or the norm of that tail.
__device__ void supplement(Step &s, double norm, double norm0, double tail,
                           double fk, bool dynamic) {
  double rem = sqrt(tail);
  s.unsafe |= uncertain(rem, norm0);
  if (rem > 1e-12 * norm0) {
    if (dynamic && s.rank == d - 1)
      s.score = sqrt(s.energy + s.tail) / norm;
    else if (s.inserted)
      s.score = sqrt(s.energy + s.tail * (fk * fk / tail)) / norm;
  }
}

// A warp owns one column. Reflectors in earlier panels are independent
// for all these columns. Only the creation of new directions inside a
// panel needs a chronological pass and barriers.
__global__ void factor(Row *rows, Step *steps, const Slice *slices) {
  auto slice = slices[blockIdx.x];
  int n = slice.n;
  Row *m = rows + slice.offset;
  Step *out = steps + slice.offset;
  int w = threadIdx.x / lanes;
  Warp warp{int(threadIdx.x % lanes)};
  int first = n > d;
  Row *h = m + first;
  __shared__ double tau[d], y[d], suffix[d + 1];
  __shared__ int added[warps];
  int rank = 0;
  for (int base = first; base < n; base += warps) {
    auto count = min(warps, n - base);
    int col = base + w;
    bool used = col < n && m[col].den != 0;
    Warp::Column x{};
    if (used)
      x = warp.load(m[col]);
    if (used && rank < d) {
      for (int k = 0; k < rank; k++)
        warp.reflect(x, h[k], tau[k]);
    }
    __syncthreads();
    for (int t = 0; t < count; t++) {
      if (w == t) {
        Step s{};
        s.rank = rank;
        if (used) {
          warp.squares(x, rank, s.energy, s.tail);
          if (rank == d)
            s.score = sqrt(s.energy) / m[col].den;
          else {
            double rem = sqrt(s.tail), norm = m[col].den;
            s.score = sqrt(s.energy) / norm;
            s.unsafe = uncertain(rem, norm);
            if (rem > norm * 1e-12) {
              s.inserted = 1;
              warp.store(x, rank, h[rank], tau + rank, rem);
            }
          }
        }
        if (!warp.lane) {
          added[t] = s.inserted;
          out[col] = s;
        }
      }
      __syncthreads();
      if (added[t]) {
        if (w > t && used)
          warp.reflect(x, h[rank], tau[rank]);
        ++rank;
      }
    }
    __syncthreads();
  }
  if (!first)
    return;
  // Column zero participates for targets 1..300 inclusive. The evolving
  // history for i>300 is temporary and never inserted in h.
  if (!w) {
    auto f = warp.load(m[0]);
    for (int k = 0; k < rank; k++)
      warp.reflect(f, h[k], tau[k]);
#pragma unroll
    for (int j = 0; j < values; j++) {
      int k = j * lanes + warp.lane;
      if (k < d)
        y[k] = f.v[j];
    }
    __syncwarp();
    if (!warp.lane) {
      suffix[d] = 0;
      for (int k = d - 1; k >= 0; k--)
        suffix[k] = suffix[k + 1] + y[k] * y[k];
    }
  }
  __syncthreads();
  int i = threadIdx.x + 1;
  if (i <= d && m[i].den) {
    auto &s = out[i];
    supplement(s, m[i].den, sqrt(suffix[0]), suffix[s.rank], y[s.rank], false);
  }
  for (i = d + 1 + w; i < n; i += warps) {
    auto &s = out[i];
    if (!m[i].den || s.rank == d)
      continue;
    auto f = warp.load(m[n + i - d - 1]);
    for (int k = 0; k < s.rank + s.inserted; k++)
      warp.reflect(f, h[k], tau[k]);
    double a, b;
    warp.squares(f, s.rank, a, b);
    double c = warp.at(f, s.rank);
    if (!warp.lane) {
      supplement(s, m[i].den, sqrt(a + b), b, c, true);
      // After the supplement the original target energies are dead.
      s.energy = a + b;
      s.tail = b;
    }
  }
}
struct Buffer {
  int gpu;
  size_t capacity;
  Row *host = nullptr, *data = nullptr;
  Step *cpu = nullptr, *steps = nullptr;
  Slice *jobs = nullptr;
  cudaStream_t stream = nullptr;
  Buffer(int gpu, size_t n) : gpu(gpu), capacity(n) {}
  void init() {
    check(cudaStreamCreateWithFlags(&stream, cudaStreamNonBlocking));
    check(cudaMallocHost(&host, capacity * sizeof(Row)));
    check(cudaMallocHost(&cpu, capacity * sizeof(Step)));
    check(cudaMalloc(&data, capacity * sizeof(Row)));
    check(cudaMalloc(&steps, capacity * sizeof(Step)));
    check(cudaMalloc(&jobs, capacity * sizeof(Slice)));
  }
  ~Buffer() {
    cudaSetDevice(gpu);
    if (stream)
      cudaStreamSynchronize(stream);
    if (host)
      cudaFreeHost(host);
    if (cpu)
      cudaFreeHost(cpu);
    if (data)
      cudaFree(data);
    if (steps)
      cudaFree(steps);
    if (jobs)
      cudaFree(jobs);
    if (stream)
      cudaStreamDestroy(stream);
  }
};
struct Device : SpanDevice {
  int gpu;
  mutable std::mutex lock;
  mutable std::vector<std::unique_ptr<Buffer>> idle;
  explicit Device(int gpu) : gpu(gpu) {}
  void run(std::span<SpanJob> jobs) const override {
    if (jobs.empty())
      return;
    std::vector<Slice> slices;
    int size = 0;
    for (auto &j : jobs) {
      if (j.n < 2 || j.n > capacity || size > 65536 || !j.rows || !j.scores ||
          (j.n > 301 && !j.prefixes) || j.normOffset < d * sizeof(double) ||
          j.normOffset + sizeof(double) > j.stride)
        throw std::invalid_argument("invalid QR batch");
      slices.push_back({size, j.n});
      size += j.n + std::max(j.n - 301, 0);
    }
    check(cudaSetDevice(gpu));
    std::unique_ptr<Buffer> b;
    {
      std::lock_guard g(lock);
      for (auto it = idle.begin(); it != idle.end(); it++) {
        if ((*it)->capacity >= size_t(size)) {
          b = std::move(*it);
          idle.erase(it);
          break;
        }
      }
    }
    if (!b) {
      int limit = 1024;
      while (limit < size)
        limit *= 2;
      b = std::make_unique<Buffer>(gpu, limit);
      b->init();
    }
    for (int i = 0; i < int(jobs.size()); i++) {
      auto &j = jobs[i];
      Row *m = b->host + slices[i].offset;
      for (int k = 0; k < j.n; k++) {
        auto src = static_cast<const char *>(j.rows) + k * j.stride;
        std::memcpy(m[k].x, src, d * sizeof(double));
        std::memcpy(&m[k].den, src + j.normOffset, sizeof(double));
      }
      for (int k = 0; k < j.n - 301; k++) {
        std::memcpy(m[j.n + k].x,
                    static_cast<const char *>(j.prefixes) +
                        k * d * sizeof(double),
                    d * sizeof(double));
        m[j.n + k].den = 0.;
      }
    }
    check(cudaMemcpyAsync(b->jobs, slices.data(), slices.size() * sizeof(Slice),
                          cudaMemcpyHostToDevice, b->stream));
    check(cudaMemcpyAsync(b->data, b->host, size * sizeof(Row),
                          cudaMemcpyHostToDevice, b->stream));
    // Prefix slots, the separately held column zero and possible
    // structure padding share the slab copied back to the host.
    check(cudaMemsetAsync(b->steps, 0, size * sizeof(Step), b->stream));
    factor<<<jobs.size(), warps * lanes, 0, b->stream>>>(b->data, b->steps,
                                                         b->jobs);
    check(cudaGetLastError());
    check(cudaMemcpyAsync(b->cpu, b->steps, size * sizeof(Step),
                          cudaMemcpyDeviceToHost, b->stream));
    check(cudaStreamSynchronize(b->stream));
    for (int i = 0; i < int(jobs.size()); i++) {
      auto &j = jobs[i];
      Step *s = b->cpu + slices[i].offset;
      j.safe = true;
      double history2 = 0;
      const Row *input = b->host + slices[i].offset;
      for (int k = 1; k < j.n; k++) {
        if (j.n > d && k >= 2)
          history2 += input[k - 1].den * input[k - 1].den;
        if (k > d && input[k].den && s[k].rank < d &&
            check_prefix(k, s[k].tail, s[k].energy, history2))
          j.safe = false;
        j.scores[k - 1] = s[k].score;
        if (s[k].unsafe || !std::isfinite(s[k].score))
          j.safe = false;
      }
    }
    std::lock_guard g(lock);
    idle.push_back(std::move(b));
  }
};
} // namespace
std::shared_ptr<SpanDevice> make_span(int gpu) {
  return std::make_shared<Device>(gpu);
}
} // namespace nilc
