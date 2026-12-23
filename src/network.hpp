#pragma once
using Keys = array<int, 7>;
using Features = array<double, 70>;
struct Network {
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
    array<int, 7> l, r;
    for (int i = 0; i < 7; i++) {
      auto shape = item(at(j, "sizes"), i);
      read(tables[i], num(item(shape, 0)) * num(item(shape, 1)));
      l[i] = num(item(at(j, "left"), i));
      r[i] = num(item(at(j, "right"), i));
    }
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
    rare = num(at(j, "rare"));
    json_object_object_foreach(at(j, "words"), k, v) { words[k] = num(v); }
    for (int i = 0; i < 5; i++) {
      json_object_object_foreach(at(at(j, "suffix"), to_string(i + 1).c_str()),
                                 s, id) {
        suf[i][s] = num(id);
      }
    }
    for (int i = 0; i < 26; i++)
      tags.push_back(str(item(at(j, "tags"), i)));
  }
  Keys encode(const string &token) const {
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
  vector<int> decode(size_t n, const double *x, const double *scores) const {
    if (!n)
      return {};
    struct alignas(64) Trace {
      int parent[32];
    };
    vector<Trace> back(n);
    alignas(64) array<double, 26> prev{};
    for (size_t i = 0; i < n; i++) {
      alignas(64) double cpu[26];
      if (!scores)
        dense_cpu(x + i * 70, cpu);
      alignas(64) double best[32];
      if (i) {
        // Keep the first predecessor in a tie, as in numpy.argmax.
        for (int j = 0; j < 32; j++)
          best[j] = prev[0] + transition[0][j];
        for (int k = 1; k < 26; k++) {
#pragma omp simd
          for (int j = 0; j < 32; j++) {
            double score = prev[k] + transition[k][j];
            if (score > best[j]) {
              best[j] = score;
              back[i].parent[j] = k;
            }
          }
        }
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
    return labels;
  }
  // Each input has its own two left and right padding vectors. Discard
  // the inter-sentence windows and restart the Viterbi path at every offset.
  vector<vector<int>> predict(const vector<vector<string>> &group) const {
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
