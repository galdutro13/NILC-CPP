#include <cuda_runtime.h>
#include "gpu_gram.hpp"
#include <cstdio>
#include <cstdlib>
#include <atomic>
#include <memory>
#include <mutex>
#include <vector>
#include <stdexcept>

namespace nilc::grams {
namespace {
void checked(cudaError_t status) {
  if (status != cudaSuccess)
    throw std::runtime_error(cudaGetErrorString(status));
}
struct Candidates {
  Value unigram, bigram;
  float trigram;
  Id matched;
};
__global__ void identify(Table<Id> vocabulary, const Key *__restrict__ keys,
                         Id *__restrict__ ids, int size, Id limit,
                         int *failure) {
  int i = blockIdx.x * blockDim.x + threadIdx.x;
  if (i < size) {
    Id word = 0;
    vocabulary.get(keys[i], word);
    if (word >= limit) {
      atomicExch(failure, 1);
      word = 0;
    }
    ids[i] = word;
  }
}
__global__ void candidates(Tables tables, const Id *__restrict__ ids,
                           Candidates *__restrict__ entries, int size) {
  int i = blockIdx.x * blockDim.x + threadIdx.x;
  if (i >= size)
    return;
  Id word = ids[i];
  Candidates c{};
  c.unigram = tables.unigram(word);
  c.matched = 1;
  if (i && dependent(c.unigram.probability)) {
    Key k = join(word, ids[i - 1]);
    if (tables.bigrams.get(k, c.bigram)) {
      c.matched = 2;
      if (i > 1 && dependent(c.bigram.probability) &&
          tables.trigrams.get(join(k, ids[i - 2]), c.trigram))
        c.matched = 3;
    }
  }
  entries[i] = c;
}
// Probes are speculative. A context straddling two phrases can never
// contribute, since the state starts at order one for every segment.
__global__ void accumulate(State start, const Candidates *__restrict__ entries,
                           const Sentence *__restrict__ segments, int count,
                           float *__restrict__ output) {
  int i = blockIdx.x * blockDim.x + threadIdx.x;
  if (i >= count)
    return;
  Sentence sentence = segments[i];
  auto state = start;
  float sum = 0;
  for (int j = 1; j < sentence.length; j++) {
    auto c = entries[sentence.begin + j];
    sum += state.advance(c.unigram, c.matched >= 2 ? &c.bigram : nullptr,
                         c.matched == 3 ? &c.trigram : nullptr);
  }
  output[i] = sum;
}

constexpr int capacity = GramDevice::capacity;
struct Buffer {
  int id;
  cudaStream_t stream = nullptr;
  static constexpr size_t input =
      capacity * (sizeof(Key) + sizeof(Sentence) / 2);
  char *host = nullptr, *device = nullptr;
  Id *words = nullptr;
  Candidates *entries = nullptr;
  float *results = nullptr;
  explicit Buffer(int deviceId) : id(deviceId) {}
  void init() {
    checked(cudaStreamCreateWithFlags(&stream, cudaStreamNonBlocking));
    checked(cudaMallocHost(&host, input));
    checked(cudaMalloc(&device, input));
    checked(cudaMalloc(&words, capacity * sizeof(Id)));
    checked(cudaMalloc(&entries, capacity * sizeof(Candidates)));
    checked(cudaMalloc(&results, capacity / 2 * sizeof(float) + sizeof(int)));
  }
  ~Buffer() {
    cudaSetDevice(id);
    if (stream) {
      cudaStreamSynchronize(stream);
      cudaStreamDestroy(stream);
    }
    if (host)
      cudaFreeHost(host);
    if (device)
      cudaFree(device);
    if (words)
      cudaFree(words);
    if (entries)
      cudaFree(entries);
    if (results)
      cudaFree(results);
  }
};

struct Device final : GramDevice {
  int id;
  Tables tables{};
  State start{};
  char *base = nullptr;
  mutable std::mutex lock;
  mutable std::vector<std::unique_ptr<Buffer>> idle;
  mutable std::atomic<unsigned long long> launches{}, tokens{}, sentences{};
  bool report = std::getenv("NILC_CUDA_STATS");
  explicit Device(int deviceId) : id(deviceId) {}
  void init(Tables source) {
    checked(cudaSetDevice(id));
    start = source.initial();
    tables = source;
    size_t wordBytes = size_t(tables.count) * sizeof(Value);
    auto bytes = tables.vocabulary.bytes() + wordBytes +
                 tables.bigrams.bytes() + tables.trigrams.bytes();
    checked(cudaMalloc(&base, bytes));
    // GramModel checked all table boundaries against the mapped file.
    checked(cudaMemcpy(base, source.vocabulary.base, bytes,
                       cudaMemcpyHostToDevice));
    tables.vocabulary.base = base;
    tables.words = base + tables.vocabulary.bytes();
    tables.bigrams.base = tables.words + wordBytes;
    tables.trigrams.base = tables.bigrams.base + tables.bigrams.bytes();
  }
  void evaluate(const Key *keys, int words, const Sentence *segments, int count,
                float *results) const override {
    if (count < 1 || words < 2 * count || words > capacity)
      throw std::invalid_argument("invalid CUDA trigram batch");
    checked(cudaSetDevice(id));
    std::unique_ptr<Buffer> local;
    {
      std::lock_guard guard(lock);
      if (!idle.empty()) {
        local = std::move(idle.back());
        idle.pop_back();
      }
    }
    if (!local) {
      local = std::make_unique<Buffer>(id);
      local->init();
    }
    Buffer &b = *local;
    auto bytes = words * sizeof(Key), extra = count * sizeof(Sentence);
    memcpy(b.host, keys, bytes);
    memcpy(b.host + bytes, segments, extra);
    auto *input = reinterpret_cast<const Key *>(b.device);
    auto *parts = reinterpret_cast<const Sentence *>(b.device + bytes);
    int *failure = reinterpret_cast<int *>(b.results + count);
    checked(cudaMemcpyAsync(b.device, b.host, bytes + extra,
                            cudaMemcpyHostToDevice, b.stream));
    checked(cudaMemsetAsync(failure, 0, sizeof(int), b.stream));
    identify<<<(words + 127) / 128, 128, 0, b.stream>>>(
        tables.vocabulary, input, b.words, words, tables.count, failure);
    checked(cudaGetLastError());
    candidates<<<(words + 127) / 128, 128, 0, b.stream>>>(tables, b.words,
                                                          b.entries, words);
    checked(cudaGetLastError());
    accumulate<<<(count + 63) / 64, 64, 0, b.stream>>>(start, b.entries, parts,
                                                       count, b.results);
    checked(cudaGetLastError());
    checked(cudaMemcpyAsync(b.host, b.results,
                            count * sizeof(float) + sizeof(int),
                            cudaMemcpyDeviceToHost, b.stream));
    checked(cudaStreamSynchronize(b.stream));
    int invalid;
    memcpy(&invalid, b.host + count * sizeof(float), sizeof(int));
    if (invalid)
      throw std::runtime_error("invalid KenLM vocabulary ID");
    memcpy(results, b.host, count * sizeof(float));
    {
      std::lock_guard guard(lock);
      idle.push_back(std::move(local));
    }
    if (report) {
      launches++;
      tokens += words;
      sentences += count;
    }
  }
  ~Device() override {
    idle.clear();
    if (report)
      std::fprintf(
          stderr,
          "trigrams device=%d batches=%llu padded=%llu sentences=%llu\n", id,
          launches.load(), tokens.load(), sentences.load());
    cudaSetDevice(id);
    if (base)
      cudaFree(base);
  }
};
} // namespace
std::shared_ptr<GramDevice> upload_grams(int device, const Tables &tables) {
  auto p = std::make_shared<Device>(device);
  p->init(tables);
  return p;
}
} // namespace nilc::grams
