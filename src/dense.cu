#include "cuda.hpp"
#include <cuda_runtime.h>
#include <stdexcept>
#include <memory>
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
  unsigned long long revision = 0;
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
void dense_cuda(int device, unsigned long long revision, const double *weights,
                const double *offset, const double *output, const double *bias,
                const double *input, double *result, size_t count) {
  thread_local std::unique_ptr<Workspace> local;
  if (!local || local->gpu != device) {
    local.reset();
    auto next = std::make_unique<Workspace>();
    next->init(device);
    local = std::move(next);
  }
  auto &w = *local;
  check(cudaSetDevice(device));
  if (revision != w.revision) {
    auto send = [&](int pos, const double *src, size_t n) {
      check(cudaMemcpyAsync(w.model + pos, src, n * sizeof(double),
                            cudaMemcpyHostToDevice, w.stream));
    };
    send(0, weights, 35000);
    send(35000, offset, 100);
    send(35100, output, 2600);
    send(37700, bias, 26);
    check(cudaStreamSynchronize(w.stream));
    w.revision = revision;
  }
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
}
} // namespace nilc
