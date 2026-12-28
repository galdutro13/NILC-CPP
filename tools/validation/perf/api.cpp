// Use the common pre/post public API. The timer excludes I/O, construction,
// the primer call and equality checks. The parent measures whole-process RSS.
#include "nilc/engine.hpp"
#include <bit>
#include <charconv>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <ctime>
#include <fstream>
#include <iostream>
#include <omp.h>
#include <set>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace {
using namespace std;
using Clock = chrono::steady_clock;
static_assert(endian::native == endian::little);
static_assert(sizeof(double) == 8);

uint64_t integer(istream &input) {
  uint64_t n;
  if (!input.read(reinterpret_cast<char *>(&n), sizeof n))
    throw runtime_error("truncated input");
  return n;
}
string field(istream &input) {
  auto n = integer(input);
  if (n > (1ULL << 30))
    throw runtime_error("field too large");
  string data(n, '\0');
  if (!input.read(data.data(), n))
    throw runtime_error("short string");
  return data;
}
int number(string_view s, int min = 1) {
  int x;
  auto end = s.data() + s.size();
  auto [p, ec] = from_chars(s.data(), end, x);
  if (ec != errc{} || p != end || x < min)
    throw runtime_error("invalid number");
  return x;
}
uint64_t nanos(Clock::time_point begin) {
  return chrono::duration_cast<chrono::nanoseconds>(Clock::now() - begin)
      .count();
}
void put(uint64_t x) {
  cout.write(reinterpret_cast<const char *>(&x), sizeof x);
}
void put(const string &s) {
  put(s.size());
  cout.write(s.data(), s.size());
}
} // namespace

int main(int argc, char **argv) try {
  if (argc != 8)
    throw runtime_error(
        "usage: bench-api FILE MODELS PROFILE INDEX THREADS DEVICES CALLS");
  string mode = argv[3];
  if (mode != "core" && mode != "full")
    throw runtime_error("invalid profile");
  auto which = mode == "core" ? nilc::Profile::core : nilc::Profile::full;
  string index = argv[4];
  if (index == "-")
    index.clear();
  int threads = number(argv[5]), calls = number(argv[7]);
  if (threads > omp_get_thread_limit() || threads > 1024)
    throw runtime_error("threads");
  omp_set_num_threads(threads);
  string_view devices = argv[6];
  vector<int> cards;
  if (devices != "-") {
    while (true) {
      auto end = devices.find(',');
      cards.push_back(number(devices.substr(0, end), 0));
      if (end == string_view::npos)
        break;
      devices.remove_prefix(end + 1);
    }
    if (set<int>(cards.begin(), cards.end()).size() != cards.size())
      throw runtime_error("duplicate devices");
  }
  ifstream input(argv[1], ios::binary);
  if (field(input) != "NILCINPUT1")
    throw runtime_error("input format");
  auto n = integer(input);
  if (!n || n > (mode == "core" ? 8192 : 2048))
    throw runtime_error("expected one production-size batch");
  vector<string> ids(n), data(n);
  vector<string_view> texts;
  for (size_t i = 0; i < n; ++i) {
    ids[i] = field(input);
    data[i] = field(input);
    texts.emplace_back(data[i]);
  }
  if (input.peek() != EOF || set<string>(ids.begin(), ids.end()).size() != n)
    throw runtime_error("extra data or duplicate IDs");
  auto start = Clock::now();
  nilc::Engine engine(argv[2], cards, which, index, nilc::SpanSolver::adaptive);
  auto load_ns = nanos(start);
  vector<string_view> primer = {"O livro chegou. Ana leu o livro."};
  if (engine.process_dense(primer).rows != 1)
    throw runtime_error("primer");
  nilc::DenseBatch baseline;
  uint64_t time_ns = 0;
  clock_t ticks = 0;
  for (int i = 0; i < calls; ++i) {
    vector<nilc::Diagnostics> diagnostics;
    auto cpu = clock();
    auto begin = Clock::now();
    auto result =
        engine.process_dense(texts, mode == "full" ? &diagnostics : nullptr);
    time_ns += nanos(begin);
    ticks += clock() - cpu;
    if (result.rows != n ||
        result.names.size() != (mode == "core" ? 145 : 152) ||
        result.values.size() != n * result.names.size())
      throw runtime_error("wrong dimensions");
    if (!i)
      baseline = std::move(result);
    else if (result.names != baseline.names ||
             memcmp(result.values.data(), baseline.values.data(),
                    result.values.size() * sizeof(double)))
      throw runtime_error("inconsistent calls");
  }
  put("NILCOUTPUT1"s);
  put(n);
  put(baseline.names.size());
  put(load_ns);
  put(time_ns);
  put(uint64_t(1e9 * double(ticks) / CLOCKS_PER_SEC));
  put(calls);
  for (auto &key : ids)
    put(key);
  for (auto &name : baseline.names)
    put(name);
  cout.write(reinterpret_cast<const char *>(baseline.values.data()),
             baseline.values.size() * sizeof(double));
  cout.flush();
  if (!cout)
    throw runtime_error("output failure");
} catch (const exception &e) {
  cerr << e.what() << '\n';
  return 1;
}
