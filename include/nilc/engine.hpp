#pragma once
#include <cstdint>
#include <map>
#include <memory>
#include <string>
#include <string_view>
#include <span>
#include <vector>
namespace nilc {
using Result = std::map<std::string, double>;
enum class Profile { full, core };
// reference solves every LSA system using the pinned DGELSD implementation.
enum class SpanSolver { adaptive, reference };
struct Diagnostics {
  std::uint32_t lx_max_tokens = 0, lx_omitted = 0, lx_trees = 0;
};
// Sorted feature names and row-major values in input order.
struct DenseBatch {
  std::vector<std::string> names;
  std::vector<double> values;
  std::size_t rows = 0;
};
struct Model;
void prepare_index(const std::string &directory, const std::string &output);
struct Engine {
  explicit Engine(std::string directory, std::vector<int> devices = {},
                  Profile profile = Profile::full, std::string index = {},
                  SpanSolver solver = SpanSolver::adaptive);
  std::vector<Result>
  process_batch(const std::vector<std::string> &texts,
                std::vector<Diagnostics> *diagnostics = nullptr) const;

  DenseBatch
  process_dense(std::span<const std::string_view> texts,
                std::vector<Diagnostics> *diagnostics = nullptr) const;

private:
  std::shared_ptr<const Model> model;
};
} // namespace nilc
