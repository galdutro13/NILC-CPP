#include <cuda_runtime.h>
#include "gpu_pool.hpp"
#include <algorithm>
#include <atomic>
#include <memory>
#include <cstring>
#include <cstdio>
#include <mutex>
#include <vector>
#include <stdexcept>

namespace nilc {
namespace {
void checked(cudaError_t status) {
  if (status != cudaSuccess)
    throw std::runtime_error(cudaGetErrorString(status));
}
struct Vector {
  float x[300];
};
struct Sum {
  double wide;
  float narrow;
  __device__ void add(float x, bool missing) {
    wide += missing ? .001 : double(x);
    narrow += x;
  }
  __device__ double value(int n, bool single) const {
    if (!n)
      return 0.;
    if (single)
      return double(narrow / float(n));
    return wide / double(n);
  }
};
// One block per document. Each coordinate is accumulated independently,
// in token order, from the same immutable lossless float32 embedding table.
// A history starts before the first sentence and is never shared between
// documents. Missing entries promote the entire corresponding reduction.
__global__ void pool(const Vector *__restrict__ table,
                     const std::uint32_t *__restrict__ ids,
                     const PoolGroup *__restrict__ docs,
                     const PoolStep *__restrict__ steps,
                     PoolRow *__restrict__ rows) {
  int lane = threadIdx.x;
  if (lane >= 300)
    return;
  PoolGroup doc = docs[blockIdx.x];
  Sum h{}, p{};
  int begin = doc.first ? steps[doc.first - 1].end : 0;
  int paragraph = begin, initial = begin;
  for (int s = doc.first; s < doc.last; ++s) {
    auto step = steps[s];
    Sum current{};
    rows[s * 2 + 1].x[lane] =
        h.value(begin - initial, step.flags & PoolStep::History);
    int k = begin;
    // Unroll only independent loads. The updates below are serialized.
    for (; k + 4 <= step.end; k += 4) {
      float x[4];
      bool missing[4];
#pragma unroll
      for (int i = 0; i < 4; i++) {
        auto id = ids[k + i];
        missing[i] = id == UINT32_MAX;
        x[i] = missing[i] ? 0.f : table[id].x[lane];
      }
#pragma unroll
      for (int i = 0; i < 4; i++) {
        current.add(x[i], missing[i]);
        h.add(x[i], missing[i]);
        p.add(x[i], missing[i]);
      }
    }
    for (; k < step.end; ++k) {
      auto id = ids[k];
      bool missing = id == UINT32_MAX;
      float x = missing ? 0.f : table[id].x[lane];
      current.add(x, missing);
      h.add(x, missing);
      p.add(x, missing);
    }
    rows[s * 2].x[lane] =
        current.value(step.end - begin, step.flags & PoolStep::Single);
    if (step.paragraph >= -1) {
      if (step.paragraph >= 0)
        rows[step.paragraph].x[lane] =
            p.value(step.end - paragraph, step.flags & PoolStep::Paragraph);
      p = {};
      paragraph = step.end;
    }
    begin = step.end;
  }
}
struct Buffer {
  int id;
  cudaStream_t stream = nullptr;
  char *device = nullptr, *input = nullptr;
  PoolRow *rows = nullptr, *host = nullptr;
  explicit Buffer(int id) : id(id) {}
  void init() {
    checked(cudaStreamCreateWithFlags(&stream, cudaStreamNonBlocking));
    size_t request =
        PoolDevice::capacity * sizeof(std::uint32_t) +
        PoolDevice::sentences * (sizeof(PoolGroup) + sizeof(PoolStep));
    size_t response = PoolDevice::sentences * 3 * sizeof(PoolRow);
    checked(cudaMallocHost(&input, request));
    checked(cudaMalloc(&device, request));
    checked(cudaMallocHost(&host, response));
    checked(cudaMalloc(&rows, response));
  }
  ~Buffer() {
    cudaSetDevice(id);
    if (stream) {
      cudaStreamSynchronize(stream);
      cudaStreamDestroy(stream);
    }
    if (device)
      cudaFree(device);
    if (input)
      cudaFreeHost(input);
    if (host)
      cudaFreeHost(host);
    if (rows)
      cudaFree(rows);
  }
};
struct Card final : PoolDevice, std::enable_shared_from_this<Card> {
  int id;
  Vector *table = nullptr;
  mutable std::mutex lock;
  mutable std::vector<std::unique_ptr<Buffer>> idle;
  mutable std::atomic<unsigned long long> calls{}, total{}, documents{},
      transferred{};
  bool report = std::getenv("NILC_CUDA_STATS");
  explicit Card(int id) : id(id) {}
  void init(const void *source, size_t vectors) {
    checked(cudaSetDevice(id));
    checked(cudaMalloc(&table, vectors * sizeof(Vector)));
    checked(cudaMemcpy(table, source, vectors * sizeof(Vector),
                       cudaMemcpyHostToDevice));
  }
  std::shared_ptr<const PoolRow>
  evaluate(const std::uint32_t *ids, int words, const PoolGroup *docs,
           int count, const PoolStep *steps, int n, int rows,
           const std::function<void()> &overlap) const override {
    if (words < 1 || words > capacity || n < 1 || n > sentences || count < 1 ||
        count > n || rows < 2 * n || rows > 3 * n)
      throw std::invalid_argument("invalid pooling dimensions");
    checked(cudaSetDevice(id));
    std::unique_ptr<Buffer> w;
    {
      std::lock_guard guard(lock);
      if (!idle.empty()) {
        w = std::move(idle.back());
        idle.pop_back();
      }
    }
    if (!w) {
      w = std::make_unique<Buffer>(id);
      w->init();
    }
    size_t a = sizeof(std::uint32_t) * words, b = sizeof(PoolGroup) * count,
           c = sizeof(PoolStep) * n;
    auto &buf = *w;
    std::memcpy(buf.input, ids, a);
    std::memcpy(buf.input + a, docs, b);
    std::memcpy(buf.input + a + b, steps, c);
    auto pos = reinterpret_cast<const std::uint32_t *>(buf.device);
    auto header = reinterpret_cast<const PoolGroup *>(buf.device + a);
    auto offsets = reinterpret_cast<const PoolStep *>(buf.device + a + b);
    checked(cudaMemcpyAsync(buf.device, buf.input, a + b + c,
                            cudaMemcpyHostToDevice, buf.stream));
    pool<<<count, 320, 0, buf.stream>>>(table, pos, header, offsets, buf.rows);
    checked(cudaGetLastError());
    checked(cudaMemcpyAsync(buf.host, buf.rows, rows * sizeof(PoolRow),
                            cudaMemcpyDeviceToHost, buf.stream));
    overlap();
    checked(cudaSetDevice(id));
    checked(cudaStreamSynchronize(buf.stream));
    if (report) {
      calls++;
      total += n;
      documents += count;
      transferred += rows * sizeof(PoolRow);
    }
    // The caller reads pinned rows in place until its last dependent
    // metric has been published. Returning a lease avoids an extra copy.
    auto *out = buf.host;
    return std::shared_ptr<const PoolRow>(
        out, [card = shared_from_this(),
              p = std::move(w)](const PoolRow *) mutable noexcept {
          try {
            std::lock_guard guard(card->lock);
            card->idle.push_back(std::move(p));
          } catch (...) {
            p.reset();
          }
        });
  }
  ~Card() override {
    idle.clear();
    if (report)
      std::fprintf(
          stderr,
          "pool device=%d calls=%llu docs=%llu sentences=%llu bytes=%llu\n", id,
          calls.load(), documents.load(), total.load(), transferred.load());
    cudaSetDevice(id);
    if (table)
      cudaFree(table);
  }
};
} // namespace
std::shared_ptr<PoolDevice> upload_pool(int id, const void *source,
                                        size_t count) {
  auto card = std::make_shared<Card>(id);
  card->init(source, count);
  return card;
}
} // namespace nilc
