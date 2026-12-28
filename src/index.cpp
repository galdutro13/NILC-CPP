#include "index.hpp"
#include "lexical_lines.hpp"
#include "nilc/engine.hpp"
#include <algorithm>
#include <bit>
#include <charconv>
#include <cmath>
#include <cstring>
#include <cstdlib>
#include <fcntl.h>
#include <fstream>
#include <iterator>
#include <json-c/json.h>
#include <sstream>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include <vector>
namespace nilc::lexical {
using namespace std;
struct Region {
  void *ptr = MAP_FAILED;
  size_t length = 0;
  explicit Region(const string &path) {
    int fd = open(path.c_str(), O_RDONLY | O_CLOEXEC);
    if (fd < 0)
      throw runtime_error("cannot open " + path);
    struct stat st{};
    if (!fstat(fd, &st) && st.st_size > 0) {
      length = size_t(st.st_size);
      ptr = mmap(nullptr, length, PROT_READ, MAP_PRIVATE, fd, 0);
    }
    close(fd);
    if (ptr == MAP_FAILED)
      throw runtime_error("cannot map " + path);
  }
  Region(const Region &) = delete;
  ~Region() {
    if (ptr != MAP_FAILED)
      munmap(ptr, length);
  }
  string_view bytes() const { return {static_cast<const char *>(ptr), length}; }
};
namespace {
constexpr array files = {"bra.tsv",       "freq.tsv",   "hyp.tsv",
                         "brwac.tsv",     "tep.tsv",    "delaf.tsv",
                         "psy.tsv",       "nouns.tsv",  "lsa.words",
                         "patterns.json", "config.json"};
using SourceIds = array<uint64_t, files.size()>;
// Local cache only. Use the same implementation of std::hash to build
// and open the index. File contents, not timestamps, identify the inputs.
SourceIds identify(const string &dir) {
  SourceIds ids{};
  for (size_t i = 0; i < files.size(); i++)
    ids[i] = hash<string_view>{}(Region(dir + "/" + files[i]).bytes());
  return ids;
}
struct Header {
  char format[8] = {'N', 'I', 'L', 'C', 'I', 'D', 'X', '5'};
  SourceIds inputs;
  uint64_t vectors;
  uint64_t lengths[5], checks[5];
};
static_assert(sizeof(Header) % 8 == 0 && sizeof(size_t) == 8);
template <class T> uint64_t checksum(const T &v) {
  return hash<string_view>{}(string_view(
      reinterpret_cast<const char *>(v.data()), v.size() * sizeof(v[0])));
}
template <class T> T parse(string_view s) {
  T value{};
  auto [p, ec] = from_chars(s.data(), s.data() + s.size(), value);
  if (ec != errc{} || p != s.data() + s.size())
    throw runtime_error("invalid lexical value");
  return value;
}
pair<string_view, string_view> split(string_view s, char delim = '\t') {
  auto pos = s.rfind(delim);
  if (pos == string_view::npos)
    throw runtime_error("invalid dictionary entry");
  return {s.substr(0, pos), s.substr(pos + 1)};
}
auto readJson(const string &file) {
  unique_ptr<json_object, decltype(&json_object_put)> result(
      json_object_from_file(file.c_str()), json_object_put);
  if (!result)
    throw runtime_error("cannot read " + file);
  return result;
}
template <class F> void lines(const string &file, F process) {
  ifstream in(file);
  if (!in)
    throw runtime_error("cannot read " + file);
  if (!read_lexical_lines(in, process))
    throw runtime_error("read error " + file);
}
Id checked(size_t n) {
  if (n >= UINT32_MAX)
    throw length_error("lexical index too large");
  return Id(n);
}
} // namespace
struct Data {
  // Zero is the common miss for all resources. Unknown word spellings
  // remain distinct in document-local type counts and overlaps.
  vector<Word> words{1};
  vector<Slot> slots;
  vector<Frequency> frequencies{1};
  vector<Scores> scores{1};
  string strings;
  size_t vectors = 0;
  void grow(size_t length) {
    slots.assign(length, {});
    for (size_t j = 1; j < words.size(); j++) {
      auto &w = words[j];
      auto h =
          hash<string_view>{}(string_view(strings).substr(w.offset, w.length));
      size_t pos = h & (length - 1);
      while (slots[pos].id)
        pos = (pos + 1) & (length - 1);
      slots[pos] = {Id(h >> 32), Id(j)};
    }
  }
  Id intern(string_view key) {
    if (words.size() * 4 >= slots.size() * 3)
      grow(slots.size() * 2);
    auto h = hash<string_view>{}(key);
    for (size_t i = h;; i++) {
      auto &slot = slots[i & (slots.size() - 1)];
      if (!slot.id) {
        slot = {Id(h >> 32), checked(words.size())};
        auto &w = words.emplace_back();
        w.offset = checked(strings.size());
        w.length = checked(key.size());
        strings += key;
        return slot.id;
      }
      auto &w = words[slot.id];
      if (slot.checksum == Id(h >> 32) &&
          string_view(strings).substr(w.offset, w.length) == key)
        return slot.id;
    }
  }
  Word &entry(string_view s) {
    Id id = intern(s);
    return words[id];
  }
  explicit Data(const string &dir) {
    string prefix = dir + "/";
    grow(1u << 23);
    words.reserve(4200000);
    strings.reserve(48000000);
    frequencies.reserve(660000);
    // The model contains 26,874 score rows. Avoid repeated copies of the
    // four doubles per row while keeping growth possible for larger exports.
    scores.reserve(27000);
    lines(prefix + "bra.tsv", [&](auto s) {
      auto [w, v] = split(s);
      entry(w).bra = parse<double>(v);
    });
    lines(prefix + "freq.tsv", [&](auto s) {
      auto [w, v] = split(s);
      auto &freq = entry(w).frequency;
      if (freq)
        throw runtime_error(
            "duplicate freq.tsv entry: re-export with tools/frequencies.sql");
      freq = parse<Id>(v);
      if (!freq)
        throw runtime_error("nonpositive freq.tsv count");
    });
    // Specialized and general lookups must use one tie policy. A control
    // export with the reference's byte order is a separate set of models.
    string policy;
    auto delaf = [&](const string &name, auto consume) {
      bool header = true;
      size_t n = 0;
      lines(prefix + name + ".tsv", [&](auto s) {
        if (header) {
          auto [format, mode] = split(s);
          if (format != "#nilc-" + name + "-v2" ||
              (mode != "preferred" && mode != "binary") ||
              (!policy.empty() && mode != policy))
            throw runtime_error(
                "incompatible DELAF tables: run tools/delaf.sh");
          policy = mode;
          header = false;
          return;
        }
        ++n;
        consume(s);
      });
      if (!n)
        throw runtime_error("empty DELAF table");
    };
    delaf("hyp", [&](auto s) {
      auto [w, v] = split(s);
      auto &h = entry(w).hypernyms;
      if (h >= 0)
        throw runtime_error("duplicate hyp.tsv entry");
      h = parse<int16_t>(v);
      if (h < 0)
        throw runtime_error("negative hypernym count");
    });
    auto cfg = readJson(prefix + "config.json");
    auto tagset = json_object_object_get(cfg.get(), "tags");
    if (!tagset || json_object_array_length(tagset) != 26)
      throw runtime_error("invalid POS tags");
    array<string, 26> tags;
    for (size_t i = 0; i < tags.size(); i++) {
      tags[i] = json_object_get_string(json_object_array_get_idx(tagset, i));
      for (char &c : tags[i])
        if (c >= 'A' && c <= 'Z')
          c += 32;
    }
    size_t brwac = 0;
    lines(prefix + "brwac.tsv", [&](auto s) {
      if (brwac++ == 0) {
        if (s != "#nilc-brwac-v2\t2691373903")
          throw runtime_error("obsolete brwac.tsv: run tools/lexical.sh");
        return;
      }
      auto [key, value] = split(s);
      if (!key.contains('_'))
        return;
      auto [w, pos] = split(key, '_');
      auto tag = find(tags.begin(), tags.end(), pos) - tags.begin();
      if (tag == 26)
        return;
      auto &e = entry(w);
      double x = parse<double>(value);
      frequencies.push_back({x, Id(tag), e.head});
      e.head = checked(frequencies.size() - 1);
    });
    if (brwac != 1 + 649706)
      throw runtime_error("incomplete brwac.tsv");
    lines(prefix + "tep.tsv", [&](auto s) {
      auto [key, value] = split(s);
      auto [w, pos] = split(key);
      constexpr array<string_view, 4> tags = {"Verbo", "Substantivo",
                                              "Adjetivo", "Advérbio"};
      auto j = find(tags.begin(), tags.end(), pos) - tags.begin();
      if (j < 4)
        entry(w).tep[j] = parse<uint8_t>(value);
    });
    vector<pair<Id, int>> alternatives;
    delaf("delaf", [&](auto s) {
      auto [record, chosen] = split(s);
      auto [key, l] = split(record);
      auto [w, pos] = split(key);
      auto id = intern(l);
      auto wordId = intern(w);
      auto &row = words[wordId];
      // The class-independent fallback uses the entire inventory in
      // binary order, including alternatives not chosen within their POS.
      const auto &old = words[row.stem];
      if (!row.stem || l < string_view(strings).substr(old.offset, old.length))
        row.stem = id;
      constexpr array<string_view, 5> tags = {"V", "N", "A", "ADV", "N+Pr"};
      auto j = find(tags.begin(), tags.end(), pos) - tags.begin();
      if (j == ssize(tags) || (chosen != "1" && chosen != "0"))
        throw runtime_error("invalid DELAF class or selection");
      if (chosen == "1") {
        if (row.lemmas[j])
          throw runtime_error("multiple DELAF choices for one class");
        row.lemmas[j] = id;
      } else {
        alternatives.emplace_back(wordId, j);
      }
    });
    for (auto [word, pos] : alternatives)
      if (!words[word].lemmas[pos])
        throw runtime_error("missing DELAF choice for class");
    delaf("nouns", [&](auto s) {
      auto [w, g] = split(s);
      auto &row = entry(w);
      constexpr array<string_view, 4> tags = {"ms", "fs", "mp", "fp"};
      if (row.gender != -1)
        throw runtime_error("duplicate nouns.tsv entry");
      // DELAF degree prefixes preserve gender and number. Strip exactly
      // one at import, so candidate counting costs no extra token lookup.
      if (g.size() == 3 && (g.front() == 'D' || g.front() == 'A'))
        g.remove_prefix(1);
      row.gender = find(tags.begin(), tags.end(), g) - tags.begin();
    });
    auto patterns = readJson(prefix + "patterns.json");
    auto simple = json_object_object_get(patterns.get(), "simple");
    if (!simple)
      throw runtime_error("missing simple words");
    for (size_t i = 0; i < json_object_array_length(simple); i++)
      entry(json_object_get_string(json_object_array_get_idx(simple, i)))
          .simple = true;
    lines(prefix + "psy.tsv", [&](auto s) {
      istringstream in{string(s)};
      string name;
      getline(in, name, '\t');
      auto &x = scores.emplace_back();
      for (double &v : x)
        if (!(in >> v) || !isfinite(v))
          throw runtime_error("psy.tsv");
      entry(name).psy = checked(scores.size() - 1);
    });
    lines(prefix + "lsa.words",
          [&](auto s) { entry(s).embedding = checked(vectors++); });
    if (filesystem::file_size(prefix + "lsa.vec") != vectors * sizeof(Vector))
      throw runtime_error("LSA dimensions");
  }
  void write(const SourceIds &inputs, const string &path) const {
    Header header{};
    header.inputs = inputs;
    header.vectors = vectors;
    auto sections = [&](auto emit) {
      emit(0, words);
      emit(1, slots);
      emit(2, frequencies);
      emit(3, scores);
      emit(4, strings);
    };
    sections([&](int i, auto &v) {
      header.lengths[i] = v.size();
      header.checks[i] = checksum(v);
    });
    ofstream dest(path, ios::binary);
    dest.exceptions(ios::badbit | ios::failbit);
    dest.write(reinterpret_cast<const char *>(&header), sizeof(header));
    sections([&](int, auto &v) {
      dest.write(reinterpret_cast<const char *>(v.data()),
                 v.size() * sizeof(v[0]));
    });
    dest.close();
  }
};
void Index::load(const string &dir, const string &path, bool preferCompact) {
  size_t count;
  if (path.empty()) {
    owned = make_shared<Data>(dir);
    words = owned->words;
    slots = owned->slots;
    scores = owned->scores;
    frequencies = owned->frequencies;
    strings = owned->strings;
    count = owned->vectors;
  } else {
    indexFile = make_shared<Region>(path);
    auto bytes = indexFile->bytes();
    Header header{};
    if (bytes.size() < sizeof(header) ||
        bytes.substr(0, 8) != string_view(header.format, sizeof(header.format)))
      throw runtime_error("unknown lexical index format");
    memcpy(&header, bytes.data(), sizeof(header));
    bytes.remove_prefix(sizeof(header));
    if (header.inputs != identify(dir))
      throw runtime_error("stale lexical index");
    auto section = [&](int i, auto &view) {
      using T = typename remove_reference_t<decltype(view)>::value_type;
      auto n = header.lengths[i];
      if (!n || n > bytes.size() / sizeof(T))
        throw runtime_error("truncated index");
      view = {reinterpret_cast<const T *>(bytes.data()), n};
      if (checksum(view) != header.checks[i])
        throw runtime_error("damaged lexical index");
      bytes.remove_prefix(n * sizeof(T));
    };
    section(0, words);
    section(1, slots);
    section(2, frequencies);
    section(3, scores);
    section(4, strings);
    if (!bytes.empty() || !has_single_bit(slots.size()) ||
        words.size() >= slots.size())
      throw runtime_error("invalid lexical index");
    count = header.vectors;
  }
  vectorFile = make_shared<Region>(dir + "/lsa.vec");
  if (count != vectorFile->length / sizeof(Vector) ||
      vectorFile->length % sizeof(Vector))
    throw runtime_error("LSA vector count");
  vectors = {static_cast<const Vector *>(vectorFile->ptr), count};
  vectorCount = count;
  const auto *requested = getenv("NILC_COMPACT_LSA");
  if (requested ? string_view(requested) != "0" : preferCompact) {
    // The pinned LSA space was exported from float32 into a double file.
    // Require lossless round trips of *every* coefficient before releasing
    // the binary64 mapping. Other model versions can keep the wide file.
    auto tmp = make_shared_for_overwrite<SmallVector[]>(count);
#pragma omp parallel for schedule(static)
    for (size_t i = 0; i < count; i++)
      for (size_t k = 0; k < 300; k++)
        tmp[i][k] = float(vectors[i][k]);
    int different = 0;
#pragma omp parallel for reduction(| : different) schedule(static)
    for (size_t i = 0; i < count; i++)
      for (size_t k = 0; k < 300; k++)
        different |= bit_cast<uint64_t>(vectors[i][k]) !=
                     bit_cast<uint64_t>(double(tmp[i][k]));
    if (different && requested)
      throw runtime_error("LSA not representable exactly in float32");
    if (different)
      return; // Keep the original full-width mapping.
    compact = move(tmp);
    vectors = {};
    vectorFile.reset();
  }
}
} // namespace nilc::lexical
namespace nilc {
void prepare_index(const std::string &dir, const std::string &path) {
  namespace fs = std::filesystem;
  if (fs::exists(path))
    throw std::runtime_error("Output exists");
  auto before = lexical::identify(dir);
  lexical::Data built(dir);
  if (before != lexical::identify(dir))
    throw std::runtime_error("model changed during indexing");
  auto tmp = path + ".tmp." + std::to_string(getpid());
  try {
    built.write(before, tmp);
    fs::create_hard_link(tmp, path);
    fs::remove(tmp);
  } catch (...) {
    std::error_code ec;
    fs::remove(tmp, ec);
    throw;
  }
}
} // namespace nilc
