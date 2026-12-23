#pragma once
struct EmbeddingBatch {
  vector<uint32_t> ids;
  vector<PoolStep> steps;
  vector<PoolGroup> groups;
  shared_ptr<const PoolRow> values;
  template <class Documents, class Overlap>
  void evaluate(const PoolDevice &device, const Documents &docs,
                const Prepared &prepared, const lexical::Index &lex,
                size_t minimum, Overlap &overlap) {
    size_t n = prepared.offsets.size() - 1;
    if (n > PoolDevice::sentences || n == 0 || docs.size() < minimum ||
        prepared.tokens.size() > PoolDevice::capacity)
      return overlap();
    steps.reserve(n);
    ids.reserve(prepared.tokens.size());
    int rows = 2 * n;
    for (const auto &doc : docs) {
      int first = steps.size(), begin = ids.size(), paragraph = begin;
      int prev = 0;
      bool prefix = true;
      for (auto end : doc.ends) {
        bool par = true;
        auto count = int(end) - prev;
        while (prev < int(end)) {
          ++prev;
          int flags =
              (prefix && begin < int(ids.size())) ? PoolStep::History : 0;
          auto start = ids.size();
          bool known = true;
          for (auto *word : prepared.words(steps.size())) {
            if (word->rawLengthDiff)
              flags |= PoolStep::Different;
            if (!word->semantic)
              continue;
            uint32_t pos = lex.words[word->key].embedding;
            if (pos == UINT32_MAX)
              known = prefix = par = false;
            else if (pos >= lex.vectorCount)
              throw runtime_error("invalid pooling ID");
            ids.push_back(pos);
          }
          if (known && ids.size() > start)
            flags |= PoolStep::Single;
          int target = -2;
          if (prev == int(end)) {
            if (par && paragraph < int(ids.size()))
              flags |= PoolStep::Paragraph;
            target = count > 1 ? rows++ : -1;
            paragraph = ids.size();
          }
          steps.push_back({int(ids.size()), target, flags});
        }
      }
      if (first < int(steps.size()))
        groups.push_back({first, int(steps.size())});
    }
    if (steps.size() != n)
      throw logic_error("pooling offsets");
    if (ids.empty() || groups.size() < minimum)
      return overlap();
    values =
        device.evaluate(ids.data(), ids.size(), groups.data(), groups.size(),
                        steps.data(), steps.size(), rows, overlap);
  }
  void attach(Semantics &lsa, size_t first, size_t n) const {
    if (!n || !values)
      return;
    int offset = first ? steps[first - 1].end : 0;
    lsa.deviceRows = values.get();
    lsa.deviceSteps = std::span(steps).subspan(first, n);
    lsa.deviceStart = first;
    lsa.checkDevice = getenv("NILC_VERIFY_POOL");
    for (auto &step : lsa.deviceSteps) {
      lsa.endings.push_back(step.end - offset);
      lsa.differentLengths |= bool(step.flags & PoolStep::Different);
    }
    lsa.delayed.assign(ids.begin() + offset,
                       ids.begin() + lsa.deviceSteps.back().end);
  }
};
