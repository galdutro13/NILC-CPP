#pragma once
// Dependencies of the implementation fragments included inside namespaces.
#include <algorithm>
#include <array>
#include <atomic>
#include <bit>
#include <bitset>
#include <cassert>
#include <cctype>
#include <charconv>
#include <chrono>
#include <climits>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <exception>
#include <fstream>
#include <functional>
#include <iomanip>
#include <iostream>
#include <iterator>
#include <limits>
#include <map>
#include <memory>
#include <mutex>
#include <numeric>
#include <optional>
#include <queue>
#include <ranges>
#include <set>
#include <span>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#if __has_include(<syncstream>)
#include <syncstream>
#endif
#include <tuple>
#include <unordered_map>
#include <unordered_set>
#include <utility>
#include <vector>

#ifndef __cpp_lib_syncbuf
// libc++ can ship <syncstream> without enabling it. Only diagnostic lines
// need serialization. Format each line locally before locking the sink.
class osyncstream : public std::ostringstream {
  std::ostream &sink;

public:
  explicit osyncstream(std::ostream &out) : sink(out) {}
  ~osyncstream() override {
    static std::mutex lock;
    std::lock_guard guard(lock);
    sink << view();
  }
};
#endif
