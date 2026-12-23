#pragma once
struct Keys : array<int, 7> {
  int row = -1;
};
using Features = array<double, 70>;
#include "fold.hpp"
struct Network {
  Fold fold;
  Keys leftId, rightId;
  bool verify = getenv("NILC_VERIFY_NLP");
  vector<int> devices;
  static inline atomic<unsigned long long> nextId{1};
  unsigned long long revision = nextId++;
  unordered_map<string, int> words, suf[5];
  array<double, 35000> packed;
  alignas(64) double outputWeights[100][32]{};
  alignas(64) double transition[26][32]{};
  vector<double> tables[7], hidden, offset, out, bias, trans;
  Features left, right;
  int rare;
  vector<string> tags;
  Features lookup(Keys keys) const {
    Features r;
    int pos = 0;
    for (int i = 0; i < 7; i++) {
      int width = i == 0 ? 50 : i == 1 ? 10 : 2;
      for (int j = 0; j < width; j++)
        r[pos++] = tables[i].at(keys[i] * width + j);
    }
    return r;
  }
  void load(J j, string path) {
    ifstream f(path, ios::binary);
    f.exceptions(ios::badbit | ios::failbit);
    auto read = [&](auto &v, int n) {
      v.resize(n);
      f.read((char *)v.data(), n * 8);
    };
    Keys l, r;
    for (int i = 0; i < 7; i++) {
      auto shape = item(at(j, "sizes"), i);
      int rows = num(item(shape, 0)), cols = num(item(shape, 1));
      if (rows < 1 || (i == 1 && rows < 4) || cols != Fold::width[i] ||
          rows > INT_MAX / cols)
        throw runtime_error("invalid NLPNet table shape");
      read(tables[i], rows * cols);
      l[i] = num(item(at(j, "left"), i));
      r[i] = num(item(at(j, "right"), i));
    }
    for (int i = 0; i < 7; i++)
      if (l[i] < 0 || r[i] < 0 ||
          size_t(max(l[i], r[i])) >= tables[i].size() / Fold::width[i])
        throw runtime_error("invalid NLPNet padding");
    leftId = l;
    rightId = r;
    left = lookup(l);
    right = lookup(r);
    read(hidden, 35000);
    for (int k = 0; k < 350; k++)
      for (int j = 0; j < 100; j++)
        packed[k * 100 + j] = hidden[j * 350 + k];
    read(offset, 100);
    read(out, 2600);
    read(bias, 26);
    read(trans, 702);
    for (int j = 0; j < 26; j++) {
      for (int k = 0; k < 100; k++)
        outputWeights[k][j] = out[j * 100 + k];
      for (int k = 0; k < 26; k++)
        transition[k][j] = trans[k * 26 + j];
    }
    if ((devices.empty() || !getenv("NILC_CUDA_LEGACY")) &&
        !getenv("NILC_PACK_NLP") && !getenv("NILC_EXACT_NLP"))
      fold.build(tables, packed, offset, out, bias, trans);
    rare = num(at(j, "rare"));
    json_object_object_foreach(at(j, "words"), k, v) { words[k] = num(v); }
    for (int i = 0; i < 5; i++) {
      json_object_object_foreach(at(at(j, "suffix"), to_string(i + 1).c_str()),
                                 s, id) {
        suf[i][s] = num(id);
      }
    }
    auto valid = [&](int t, int idx) {
      if (idx < 0 || size_t(idx) >= tables[t].size() / Fold::width[t])
        throw runtime_error("invalid NLPNet index");
    };
    valid(0, rare);
    for (auto &[name, id] : words)
      valid(0, id);
    for (int t = 0; t < 5; t++)
      for (auto &[name, id] : suf[t])
        valid(t + 2, id);
    if (!fold.data.empty()) {
      fold.prepare(rare);
      for (auto &[word, id] : words) {
        auto k = encode(word);
        if (k[0] == id && id != rare)
          fold.add(k);
      }
      // With a rare word the longest recognized suffix usually determines
      // all shorter suffixes. Resolve checks the complete tuple before use.
      for (int t = 0; t < 5; t++)
        for (auto &[suffix, id] : suf[t]) {
          auto k = encode(" " + suffix);
          k[0] = rare;
          for (int a = t + 3; a <= 6; a++)
            k[a] = 0;
          if (k[t + 2] == id)
            fold.add(k);
        }
      Keys none{};
      none[0] = rare;
      fold.add(none);
      for (auto *pad : {&leftId, &rightId}) {
        fold.add(*pad);
        fold.resolve(*pad);
      }
    }
    for (int i = 0; i < 26; i++)
      tags.push_back(str(item(at(j, "tags"), i)));
#ifdef NILC_CUDA
    upload();
#endif
  }
  Keys encode(const string &token) const {
    string w(token);
    bool letter = false, lo = false, up = false, headUp = false, tailLo = false,
         tailUp = false;
    int n = 0;
    const auto &info = Latin::table();
    for (size_t i = 0; i < token.size(); i++) {
      unsigned c = (unsigned char)token[i];
      if (c >= 128) {
        if ((c != 194 && c != 195) || i + 1 == token.size())
          return encodeUnicode(token);
        c = (c - 192) * 64 + ((unsigned char)token[++i] - 128);
        w[i - 1] = char(192 + (info[c].lower >> 6));
        w[i] = char(128 + (info[c].lower & 63));
      } else
        w[i] = (c >= '0' && c <= '9') ? '9' : char(info[c].lower);
      const auto &a = info[c];
      letter |= a.letter;
      lo |= a.lo;
      up |= a.up;
      if (!n)
        headUp = a.up;
      else {
        tailLo |= a.lo;
        tailUp |= a.up;
      }
      ++n;
    }
    Keys keys{};
    auto it = words.find(w);
    keys[0] = (it == words.end()) ? rare : it->second;
    keys[1] = !letter                                     ? 2
              : (lo && !up)                               ? 0
              : (n == 1 || (headUp && tailLo && !tailUp)) ? 1
                                                          : 3;
    size_t pos = w.size();
    for (int i = 0; i < 5 && i + 1 < n; i++) {
      --pos;
      if ((w[pos] & 192) == 128)
        --pos;
      auto it = suf[i].find(w.substr(pos));
      if (it != suf[i].end())
        keys[2 + i] = it->second;
    }
    if (verify && keys != encodeUnicode(token))
      throw logic_error("NLPNet encoding");
    return keys;
  }
  Keys encodeUnicode(const string &token) const {
    auto w = lower(token);
    for (char &c : w)
      if (c >= '0' && c <= '9')
        c = '9';
    Keys keys{};
    keys[0] = words.contains(w) ? words.at(w) : rare;
    auto u = icu::UnicodeString::fromUTF8(token);
    bool letter = false, lo = false, up = false, tailLo = false, tailUp = false;
    for (int i = 0; i < u.length();) {
      auto c = u.char32At(i);
      letter |= u_isalpha(c);
      lo |= u_isULowercase(c);
      up |= u_isUUppercase(c);
      if (i) {
        tailLo |= u_isULowercase(c);
        tailUp |= u_isUUppercase(c);
      }
      i += U16_LENGTH(c);
    }
    keys[1] = !letter     ? 2
              : lo && !up ? 0
              : u.countChar32() == 1 ||
                      (u_isUUppercase(u.char32At(0)) && tailLo && !tailUp)
                  ? 1
                  : 3;
    for (int i = 0; i < 5 && i + 1 < u.countChar32(); i++) {
      string suffix;
      u.tempSubString(u.moveIndex32(u.length(), -i - 1)).toUTF8String(suffix);
      static const Regex digit(R"(\d)");
      suffix = lower(digit.sub(suffix, "9"));
      if (suf[i].contains(suffix))
        keys[2 + i] = suf[i].at(suffix);
    }
    return keys;
  }
  Keys cached(const string &s) const {
    // Direct mapped and bounded even on streams of unique tokens. Always
    // verify the full token, and never reuse an entry across model versions.
    struct Entry {
      unsigned long long revision = 0;
      string token;
      Keys keys;
    };
    constexpr size_t slots = 32768;
    thread_local auto cache = make_unique<Entry[]>(slots);
    if (s.size() > 96)
      return encode(s);
    auto &entry = cache[hash<string>{}(s) % slots];
    if (entry.revision == revision && entry.token == s)
      return entry.keys;
    auto result = encode(s);
    fold.resolve(result);
    entry.token = s;
    entry.keys = result;
    entry.revision = revision;
    return result;
  }
  void features(vector<double> &x, const vector<string> &w) const {
    auto add = [&](const Features &f) {
      x.insert(x.end(), f.begin(), f.end());
    };
    add(left);
    add(left);
    for (auto &s : w)
      add(lookup(cached(s)));
    add(right);
    add(right);
  }
  void dense_cpu(const double *x, double *result) const {
    alignas(64) double h[100]{};
    for (int k = 0; k < 350; k++) {
#pragma omp simd
      for (int j = 0; j < 100; j++)
        h[j] += packed[k * 100 + j] * x[k];
    }
    for (int j = 0; j < 100; j++)
      h[j] = clamp(h[j] + offset[j], -1., 1.);
    output(h, result);
  }
  void output(const double *h, double *result) const {
    // Vectorize across labels, keeping the dot product order for each.
    alignas(64) double logits[32]{};
    for (int k = 0; k < 100; k++) {
#pragma omp simd
      for (int j = 0; j < 32; j++)
        logits[j] += outputWeights[k][j] * h[k];
    }
    for (int j = 0; j < 26; j++)
      result[j] = logits[j] + bias[j];
  }
  template <bool folded = false>
  vector<int> decode(size_t n, const double *x, const double *scores,
                     const Keys *ids = nullptr) const {
    if (!n)
      return {};
    struct alignas(64) Trace {
      int parent[32];
      array<double, folded ? 26 : 0> gap;
    };
    vector<Trace> back(n);
    alignas(64) array<double, 26> prev{};
    for (size_t i = 0; i < n; i++) {
      alignas(64) double cpu[26];
      if constexpr (folded) {
        if (!scores) {
          alignas(64) double h[100]{};
          fold.apply(ids + i, offset.data(), h);
          output(h, cpu);
        }
      } else if (!scores)
        dense_cpu(x + i * 70, cpu);
      alignas(64) double best[32];
      alignas(64) double second[32];
      if (i) {
        if constexpr (folded)
          fill_n(second, 32, -INFINITY);
        // Keep the first predecessor in a tie, as in numpy.argmax.
        for (int j = 0; j < 32; j++)
          best[j] = prev[0] + transition[0][j];
        for (int k = 1; k < 26; k++) {
#pragma omp simd
          for (int j = 0; j < 32; j++) {
            double score = prev[k] + transition[k][j];
            if constexpr (folded)
              second[j] = max(second[j], min(best[j], score));
            if (score > best[j]) {
              best[j] = score;
              back[i].parent[j] = k;
            }
          }
        }
        if constexpr (folded)
          for (int j = 0; j < 26; j++)
            back[i].gap[j] = best[j] - second[j];
      } else {
        for (int j = 0; j < 26; j++)
          best[j] = n == 1 ? 0. : trans[676 + j];
      }
      auto *emission = scores ? scores + i * 26 : cpu;
      for (int j = 0; j < 26; j++)
        prev[j] = best[j] + emission[j];
    }
    vector<int> labels(n);
    labels.back() = max_element(prev.begin(), prev.end()) - prev.begin();
    for (size_t i = n - 1; i > 0; i--)
      labels[i - 1] = back[i].parent[labels[i]];
    if constexpr (folded) {
      double gap = INFINITY;
      for (int j = 0; j < 26; j++)
        if (j != labels.back())
          gap = min(gap, prev[labels.back()] - prev[j]);
      for (size_t i = 1; i < n; i++)
        gap = min(gap, back[i].gap[labels[i]]);
      if (verify || !(gap > fold.margin(n))) {
        vector<double> exact;
        exact.reserve((n + 4) * 70);
        for (size_t i = 0; i < n + 4; i++) {
          auto row = lookup(ids[i]);
          exact.insert(exact.end(), row.begin(), row.end());
        }
        auto repeated = decode(n, exact.data(), nullptr);
        if (gap > fold.margin(n) && repeated != labels)
          throw logic_error("NLPNet score margin violation");
        return repeated;
      }
    }
    return labels;
  }
  vector<vector<int>> projected(span<const vector<string>> group,
                                span<const Keys> encoded = {}) const {
    Detail::Lap lap(detail);
    vector<vector<int>> labels;
    labels.reserve(group.size());
    vector<Keys> keys;
    size_t cursor = 0;
    for (auto &words : group) {
      keys.clear();
      keys.reserve(words.size() + 4);
      keys.push_back(leftId);
      keys.push_back(leftId);
      if (!encoded.empty()) {
        auto batch = encoded.subspan(cursor, words.size());
        keys.insert(keys.end(), batch.begin(), batch.end());
        cursor += words.size();
      } else
        for (auto &s : words)
          keys.push_back(cached(s));
      keys.push_back(rightId);
      keys.push_back(rightId);
      lap.mark(Detail::Features);
      labels.push_back(
          decode<true>(words.size(), nullptr, nullptr, keys.data()));
      lap.mark(Detail::Decode);
    }
    return labels;
  }
#include "offload.hpp"
  // Each input has its own two left and right padding vectors. Discard
  // the inter-sentence windows and restart the Viterbi path at every offset.
  vector<vector<int>> predict(span<const vector<string>> group,
                              const function<void()> &overlap,
                              span<const Keys> encoded = {}) const {
#ifdef NILC_CUDA
    if (!accelerators.empty())
      return offload(group, overlap, encoded);
#endif
    if (!fold.data.empty())
      return projected(group, encoded);
    Detail::Lap lap(detail);
    vector<double> x;
    size_t positions = 0;
    for (auto &words : group)
      positions += words.size() + 4;
    x.reserve(positions * 70);
    for (auto &words : group)
      features(x, words);
    lap.mark(Detail::Features);
    vector<double> scores;
    if (positions > 4 && (!devices.empty() || getenv("NILC_PACK_NLP"))) {
      scores.resize((positions - 4) * 26);
#ifdef NILC_CUDA
      if (!devices.empty())
        dense_cuda(devices[omp_get_thread_num() % devices.size()], revision,
                   packed.data(), offset.data(), out.data(), bias.data(),
                   x.data(), scores.data(), positions - 4);
      else
#endif
        for (size_t i = 0; i < positions - 4; i++)
          dense_cpu(x.data() + 70 * i, scores.data() + 26 * i);
    }
    lap.mark(Detail::Dense);
    vector<vector<int>> labels;
    size_t pos = 0;
    for (auto &words : group) {
      labels.push_back(
          decode(words.size(), x.data() + 70 * pos,
                 scores.empty() ? nullptr : scores.data() + 26 * pos));
      pos += words.size() + 4;
    }
    lap.mark(Detail::Decode);
    return labels;
  }
};
