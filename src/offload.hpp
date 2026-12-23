#pragma once
#ifdef NILC_CUDA
vector<shared_ptr<DeviceNetwork>> accelerators;
vector<shared_ptr<DensePool>> densePools;
bool verifyGpu = getenv("NILC_VERIFY_CUDA");
bool mixed = false;
bool denseReplay = getenv("NILC_DENSE_REPLAY");
bool verifyReplay = getenv("NILC_VERIFY_REPLAY");
void upload() {
  if (fold.data.empty()) {
    for (auto device : devices)
      densePools.push_back(make_dense_pool(device));
    return;
  }
  if (devices.empty())
    return;
  static_assert(sizeof(Fold::Column) == 104 * sizeof(double));
  DeviceWeights w{fold.data.data(),  fold.combined.data(),
                  fold.data.size(),  mixed,
                  offset.data(),     &outputWeights[0][0],
                  bias.data(),       &transition[0][0],
                  trans.data() + 676};
  vector<future<shared_ptr<DeviceNetwork>>> tasks;
  for (auto device : devices)
    tasks.push_back(
        async(launch::async, [=] { return upload_network(device, w); }));
  for (auto &f : tasks)
    accelerators.push_back(f.get());
}
DeviceKey deviceKey(const Keys &k) const {
  DeviceKey key;
  for (int i = 0; i < 7; i++)
    key.table[i] = fold.start[i] + k[i];
  key.combined = k.row;
  return key;
}
vector<vector<int>> offload(span<const vector<string>> group,
                            const function<void()> &overlap,
                            span<const Keys> encoded) const {
  size_t n = 0;
  for (auto &words : group)
    n += words.size();
  if (!n || n > DeviceNetwork::capacity ||
      group.size() > DeviceNetwork::capacity)
    return projected(group, encoded);
  Detail::Lap lap(detail);
  vector<DeviceKey> keys;
  vector<Segment> segments;
  keys.reserve(n + 4 * group.size());
  segments.reserve(group.size());
  int begin = 0;
  for (auto &words : group) {
    keys.insert(keys.end(), 2, deviceKey(leftId));
    if (!encoded.empty()) {
      for (auto &k : encoded.subspan(begin, words.size()))
        keys.push_back(deviceKey(k));
    } else
      for (auto &word : words)
        keys.push_back(deviceKey(cached(word)));
    keys.insert(keys.end(), 2, deviceKey(rightId));
    double margin = fold.margin(words.size());
    if (mixed)
      margin += 2. * words.size() * fold.emissionError;
    segments.push_back({begin, int(words.size()), margin});
    begin += words.size();
  }
  lap.mark(Detail::Features);
  auto &device = accelerators[omp_get_thread_num() % accelerators.size()];
  vector<uint8_t> predictions(n);
  device->evaluate(keys.data(), segments.data(), segments.size(),
                   predictions.data(), n, overlap);
  lap.mark(Detail::Dense);
  vector<vector<int>> tags;
  tags.reserve(group.size());
  for (size_t i = 0; i < group.size(); i++) {
    auto s = segments[i];
    auto p = predictions.data() + s.begin;
    bool replay = any_of(p, p + s.length, [](uint8_t k) { return k >= 26; });
    if (replay && !denseReplay) {
      // Reuse the encoded words. The projected binary64 path has its own
      // error bound and goes back to the dense model if that is inconclusive.
      vector<Keys> host(s.length + 4);
      auto *deviceKeys = keys.data() + s.begin + 4 * i;
      for (size_t j = 0; j < host.size(); j++) {
        host[j].row = deviceKeys[j].combined;
        for (int k = 0; k < 7; k++)
          host[j][k] = deviceKeys[j].table[k] - fold.start[k];
      }
      tags.push_back(decode<true>(s.length, nullptr, nullptr, host.data()));
      if (verifyReplay || verify || verifyGpu) {
        vector<double> exact;
        exact.reserve((s.length + 4) * 70);
        features(exact, group[i]);
        if (tags.back() != decode(s.length, exact.data(), nullptr))
          throw logic_error("projected CUDA replay mismatch");
      }
    } else if (replay || verify || verifyGpu) {
      vector<double> exact;
      exact.reserve((s.length + 4) * 70);
      features(exact, group[i]);
      auto labels = decode(s.length, exact.data(), nullptr);
      if (!replay && !equal(labels.begin(), labels.end(), p))
        throw logic_error("CUDA sequence mismatch");
      tags.push_back(move(labels));
    } else
      tags.emplace_back(p, p + s.length);
  }
  lap.mark(Detail::Decode);
  return tags;
}
#endif
