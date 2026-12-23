#include "cuda.hpp"
#include <cuda_runtime.h>
#include <algorithm>
#include <type_traits>
#include <atomic>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#include <numeric>
#include <mutex>
#include <vector>
#include <stdexcept>

namespace nilc {
namespace {
void checked(cudaError_t status) {
  if (status != cudaSuccess)
    throw std::runtime_error(cudaGetErrorString(status));
}
struct alignas(64) Column {
  double h[100];
};
struct Model {
  float weights[100][32];
  double offset[100], output[100][32], bias[26], transition[26][32],
      initial[26];
};

// One block per actual token. Projected embedding columns for the five
// positions are shared by every batch and stream assigned to this card.
template <bool Mixed>
__global__ void
emissions(const Column *__restrict__ projected,
          const Column *__restrict__ joined, const Model *__restrict__ model,
          const DeviceKey *__restrict__ keys, const int *__restrict__ windows,
          double *__restrict__ logits) {
  using Value = std::conditional_t<Mixed, float, double>;
  __shared__ Value h[100], partial[4][32];
  int word = blockIdx.x;
  int j = threadIdx.x;
  if (j < 100) {
    double x = 0;
    int start = windows[word];
#pragma unroll 1
    for (int i = 0; i < 5; ++i) {
      const auto &key = keys[start + i];
      if (key.combined >= 0)
        x += joined[5 * key.combined + i].h[j] +
             projected[5 * key.table[1] + i].h[j];
      else {
#pragma unroll
        for (int t = 0; t < 7; t++)
          x += projected[5 * key.table[t] + i].h[j];
      }
    }
    h[j] = fmin(1., fmax(-1., x + model->offset[j]));
  }
  __syncthreads();
  int warp = j / 32, lane = j % 32;
  Value sum = 0;
#pragma unroll
  for (int k = 0; k < 25; k++)
    if constexpr (Mixed)
      sum =
          __fmaf_rn(h[25 * warp + k], model->weights[25 * warp + k][lane], sum);
    else
      sum += h[25 * warp + k] * model->output[25 * warp + k][lane];
  partial[warp][lane] = sum;
  __syncthreads();
  if (j < 26)
    logits[word * 32 + j] =
        ((partial[0][j] + partial[1][j]) + (partial[2][j] + partial[3][j])) +
        model->bias[j];
}

// One warp per sentence. Each lane updates a destination tag. The first
// predecessor wins ties. Check only margins on the chosen path and the
// terminal margin, then repeat any uncertain sequence on the host.
__global__ void viterbi(const Model *__restrict__ model,
                        const double *__restrict__ logits,
                        const Segment *__restrict__ segments, int count,
                        uint8_t *__restrict__ trace,
                        uint8_t *__restrict__ labels) {
  constexpr unsigned mask = 0xffffffff;
  int index = (blockDim.x * blockIdx.x + threadIdx.x) / 32;
  if (index >= count)
    return;
  auto s = segments[index];
  int lane = threadIdx.x % 32;
  if (!s.length)
    return;
  double prev = -INFINITY;
  for (int i = 0; i < s.length; ++i) {
    double best = 0., second = -INFINITY;
    int parent = 0;
    if (!i) {
      if (s.length > 1 && lane < 26)
        best = model->initial[lane];
    } else {
      best = __shfl_sync(mask, prev, 0) + model->transition[0][lane];
#pragma unroll
      for (int k = 1; k < 26; k++) {
        double candidate =
            __shfl_sync(mask, prev, k) + model->transition[k][lane];
        second = fmax(second, fmin(candidate, best));
        if (candidate > best) {
          best = candidate;
          parent = k;
        }
      }
      trace[(s.begin + i) * 32 + lane] =
          parent | ((best - second > s.margin) ? 0 : 128);
    }
    prev = lane < 26 ? best + logits[(s.begin + i) * 32 + lane] : -INFINITY;
  }
  double highest = prev;
#pragma unroll
  for (int k = 16; k; k >>= 1)
    highest = fmax(highest, __shfl_xor_sync(mask, highest, k));
  int label = __ffs(__ballot_sync(mask, highest == prev)) - 1;
  bool uncertain =
      __any_sync(mask, lane != label && !(highest - prev > s.margin));
  __syncwarp();
  if (lane == 0) {
    for (int i = s.length - 1; i > 0; --i) {
      auto t = trace[(s.begin + i) * 32 + label];
      labels[s.begin + i] = uint8_t(label) | (t & 128);
      label = t & 127;
    }
    labels[s.begin] = uint8_t(label) | (uncertain ? 128 : 0);
  }
}
struct Buffer {
  static constexpr int capacity = DeviceNetwork::capacity;
  static constexpr size_t bytes =
      capacity * (sizeof(DeviceKey) * 5 + sizeof(Segment) + sizeof(int));
  int id;
  cudaStream_t stream = nullptr;
  uint8_t *host = nullptr, *device = nullptr, *trace = nullptr,
          *result = nullptr;
  double *scores = nullptr;
  explicit Buffer(int dev) : id(dev) {}
  void init() {
    checked(cudaStreamCreateWithFlags(&stream, cudaStreamNonBlocking));
    checked(cudaMallocHost(&host, bytes));
    checked(cudaMalloc(&device, bytes));
    checked(cudaMalloc(&trace, capacity * 32));
    checked(cudaMalloc(&scores, capacity * 32 * sizeof(double)));
    checked(cudaMalloc(&result, capacity));
  }
  ~Buffer() {
    cudaSetDevice(id);
    if (stream)
      cudaStreamSynchronize(stream);
    if (trace)
      cudaFree(trace);
    if (scores)
      cudaFree(scores);
    if (result)
      cudaFree(result);
    if (host)
      cudaFreeHost(host);
    if (device)
      cudaFree(device);
    if (stream)
      cudaStreamDestroy(stream);
  }
};
struct Network final : DeviceNetwork {
  int id;
  bool mixed = false;
  Model *model = nullptr;
  Column *projected = nullptr, *joined = nullptr;
  // Some OpenMP runtimes keep worker threads alive until _exit(). Tie
  // stream and pinned-buffer ownership to the engine instead of TLS.
  mutable std::mutex lock;
  mutable std::vector<std::unique_ptr<Buffer>> idle;
  bool report = std::getenv("NILC_CUDA_STATS");
  mutable std::atomic<unsigned long long> calls{0}, total{0}, sentences{0},
      replays{0};
  explicit Network(int dev) : id(dev) {}
  void load(const DeviceWeights &w) {
    checked(cudaSetDevice(id));
    Model m{};
    mixed = w.mixed;
    std::memcpy(m.output, w.out, sizeof(m.output));
    if (mixed)
      for (int k = 0; k < 100; k++)
        for (int j = 0; j < 32; j++)
          m.weights[k][j] = float(m.output[k][j]);
    std::copy_n(w.offset, 100, m.offset);
    std::copy_n(w.bias, 26, m.bias);
    std::copy_n(w.initial, 26, m.initial);
    std::memcpy(m.transition, w.transition, sizeof(m.transition));
    auto bytes = sizeof(Column) * w.rows;
    checked(cudaMalloc(&model, sizeof(m)));
    checked(cudaMalloc(&projected, bytes));
    checked(cudaMalloc(&joined, bytes));
    checked(cudaMemcpy(model, &m, sizeof(m), cudaMemcpyHostToDevice));
    checked(cudaMemcpy(projected, w.projected, bytes, cudaMemcpyHostToDevice));
    checked(cudaMemcpy(joined, w.joined, bytes, cudaMemcpyHostToDevice));
  }
  void evaluate(const DeviceKey *keys, const Segment *segments, int count,
                uint8_t *labels, int words,
                const std::function<void()> &overlap) const override {
    if (words < 1 || words > capacity || count < 1 || count > capacity)
      throw std::invalid_argument("invalid GPU batch");
    checked(cudaSetDevice(id));
    std::unique_ptr<Buffer> local;
    {
      std::lock_guard<std::mutex> guard(lock);
      if (!idle.empty()) {
        local = std::move(idle.back());
        idle.pop_back();
      }
    }
    if (!local) {
      local = std::make_unique<Buffer>(id);
      local->init();
    }
    Buffer &w = *local;
    size_t nkeys = (words + 4 * count) * sizeof(DeviceKey);
    size_t nseg = count * sizeof(Segment);
    size_t bytes = nkeys + nseg + words * sizeof(int);
    std::memcpy(w.host, keys, nkeys);
    std::memcpy(w.host + nkeys, segments, nseg);
    auto windows = reinterpret_cast<int *>(w.host + nkeys + nseg);
    for (int i = 0; i < count; i++) {
      auto s = segments[i];
      std::iota(windows + s.begin, windows + s.begin + s.length,
                s.begin + 4 * i);
    }
    auto key = reinterpret_cast<DeviceKey *>(w.device);
    auto segment = reinterpret_cast<Segment *>(w.device + nkeys);
    auto win = reinterpret_cast<int *>(w.device + nkeys + nseg);
    checked(cudaMemcpyAsync(w.device, w.host, bytes, cudaMemcpyHostToDevice,
                            w.stream));
    if (mixed)
      emissions<true><<<words, 128, 0, w.stream>>>(projected, joined, model,
                                                   key, win, w.scores);
    else
      emissions<false><<<words, 128, 0, w.stream>>>(projected, joined, model,
                                                    key, win, w.scores);
    checked(cudaGetLastError());
    viterbi<<<(count + 3) / 4, 128, 0, w.stream>>>(model, w.scores, segment,
                                                   count, w.trace, w.result);
    checked(cudaGetLastError());
    checked(cudaMemcpyAsync(w.host, w.result, words, cudaMemcpyDeviceToHost,
                            w.stream));
    if (overlap)
      overlap();
    checked(cudaStreamSynchronize(w.stream));
    std::memcpy(labels, w.host, words);
    {
      std::lock_guard<std::mutex> guard(lock);
      idle.push_back(std::move(local));
    }
    if (report) {
      calls++;
      total += words;
      sentences += count;
      for (int i = 0; i < count; i++) {
        auto s = segments[i];
        for (int j = s.begin; j < s.begin + s.length; j++)
          if (labels[j] & 128) {
            replays++;
            break;
          }
      }
    }
  }
  ~Network() {
    idle.clear();
    if (report)
      std::fprintf(
          stderr,
          "device %d calls=%llu tokens=%llu sentences=%llu replay=%llu\n", id,
          calls.load(), total.load(), sentences.load(), replays.load());
    cudaSetDevice(id);
    if (model)
      cudaFree(model);
    if (projected)
      cudaFree(projected);
    if (joined)
      cudaFree(joined);
  }
};
} // namespace
std::shared_ptr<DeviceNetwork> upload_network(int id, const DeviceWeights &w) {
  auto net = std::make_shared<Network>(id);
  net->load(w);
  return net;
}
} // namespace nilc
