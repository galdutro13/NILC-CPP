#include "cuda.hpp"
#include <cuda_runtime.h>
#include <stdexcept>
#include <memory>
#include <mutex>
#include <vector>
#include <algorithm>
#include <cstring>
namespace nilc {
namespace {
void check(cudaError_t e) {
  if (e != cudaSuccess)
    throw std::runtime_error(cudaGetErrorString(e));
}
// One block per five-token window. The first layer is feature-major to
// coalesce loads. Preserve CPU reduction order and use no fused operations.
__global__ void dense(const double *__restrict__ model,
                      const double *__restrict__ in, double *result) {
  __shared__ double h[100];
  int j = threadIdx.x;
  int i = blockIdx.x;
  if (j < 100) {
    double value = 0.;
    for (int k = 0; k < 350; k++)
      value += model[k * 100 + j] * in[i * 70 + k];
    h[j] = fmin(1., fmax(-1., value + model[35000 + j]));
  }
  __syncthreads();
  if (j < 26) {
    double value = 0.;
    for (int k = 0; k < 100; k++)
      value += model[35100 + j * 100 + k] * h[k];
    result[i * 26 + j] = value + model[37700 + j];
  }
}
struct Workspace {
  int gpu = -1;
  cudaStream_t stream = nullptr;
  double *model = nullptr, *in = nullptr, *out = nullptr, *pin = nullptr;
  static constexpr size_t block = 4096;
  void init(int id) {
    gpu = id;
    check(cudaSetDevice(id));
    check(cudaStreamCreateWithFlags(&stream, cudaStreamNonBlocking));
    check(cudaMalloc(&model, 37726 * sizeof(double)));
    check(cudaMalloc(&in, (block + 4) * 70 * sizeof(double)));
    check(cudaMalloc(&out, block * 26 * sizeof(double)));
    check(cudaMallocHost(&pin, (block + 4) * 96 * sizeof(double)));
  }
  ~Workspace() {
    if (gpu < 0)
      return;
    cudaSetDevice(gpu);
    if (stream)
      cudaStreamSynchronize(stream);
    if (model)
      cudaFree(model);
    if (in)
      cudaFree(in);
    if (out)
      cudaFree(out);
    if (pin)
      cudaFreeHost(pin);
    if (stream)
      cudaStreamDestroy(stream);
  }
};
} // namespace
// libgomp can retain its workers past destruction of the model. Keep
// legacy dense buffers on the model as in the projected CUDA path.
struct DensePool {
  int device;
  std::mutex lock;
  std::vector<std::unique_ptr<Workspace>> idle;
  explicit DensePool(int id) : device(id) {}
};
std::shared_ptr<DensePool> make_dense_pool(int device) {
  return std::make_shared<DensePool>(device);
}
void dense_cuda(DensePool &pool, const double *weights, const double *offset,
                const double *output, const double *bias, const double *input,
                double *result, size_t count) {
  check(cudaSetDevice(pool.device));
  std::unique_ptr<Workspace> local;
  {
    std::lock_guard guard(pool.lock);
    if (!pool.idle.empty()) {
      local = std::move(pool.idle.back());
      pool.idle.pop_back();
    }
  }
  if (!local) {
    local = std::make_unique<Workspace>();
    local->init(pool.device);
    auto &w = *local;
    auto send = [&](int pos, const double *src, size_t n) {
      check(cudaMemcpyAsync(w.model + pos, src, n * sizeof(double),
                            cudaMemcpyHostToDevice, w.stream));
    };
    send(0, weights, 35000);
    send(35000, offset, 100);
    send(35100, output, 2600);
    send(37700, bias, 26);
    check(cudaStreamSynchronize(w.stream));
  }
  auto &w = *local;
  for (size_t i = 0; i < count; i += w.block) {
    size_t n = std::min(count - i, w.block);
    size_t bytes = (n + 4) * 70 * sizeof(double);
    auto host = w.pin + (w.block + 4) * 70;
    std::memcpy(w.pin, input + i * 70, bytes);
    check(
        cudaMemcpyAsync(w.in, w.pin, bytes, cudaMemcpyHostToDevice, w.stream));
    dense<<<n, 128, 0, w.stream>>>(w.model, w.in, w.out);
    check(cudaGetLastError());
    check(cudaMemcpyAsync(host, w.out, n * 26 * sizeof(double),
                          cudaMemcpyDeviceToHost, w.stream));
    check(cudaStreamSynchronize(w.stream));
    std::memcpy(result + i * 26, host, n * 26 * sizeof(double));
  }
  std::lock_guard guard(pool.lock);
  pool.idle.push_back(std::move(local));
}
} // namespace nilc
