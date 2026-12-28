#pragma once
#include <bit>
#include <cstdint>
#include <map>
#include <memory>
#include <string>
#include <string_view>
#include <span>
#include <vector>
namespace nilc {
// Dedicated quiet NaN payload for a failed PostgreSQL text lookup. A plain
// mathematical NaN remains distinct from a Parquet null in those columns.
inline constexpr auto query_error =
    std::bit_cast<double>(std::uint64_t{0x7ff8000000004e55ULL});
inline constexpr bool is_query_error(double value) noexcept {
  return std::bit_cast<std::uint64_t>(value) ==
         std::bit_cast<std::uint64_t>(query_error);
}
// A failed sentence invalidates only its parser's document-level aggregates.
inline constexpr auto syntax_error =
    std::bit_cast<double>(std::uint64_t{0x7ff8000000004e53ULL});
inline constexpr bool is_syntax_error(double value) noexcept {
  return std::bit_cast<std::uint64_t>(value) ==
         std::bit_cast<std::uint64_t>(syntax_error);
}
// No eligible observations, distinct from a failed lookup or parser.
inline constexpr auto missing_value =
    std::bit_cast<double>(std::uint64_t{0x7ff8000000004e4dULL});
inline constexpr bool is_missing(double value) noexcept {
  return std::bit_cast<std::uint64_t>(value) ==
         std::bit_cast<std::uint64_t>(missing_value);
}
using Result = std::map<std::string, double>;
enum class Profile { full, core };
// reference solves every LSA system using the pinned DGELSD implementation.
enum class SpanSolver { adaptive, reference };
// Opt-in experiments affect only oblique_pronouns_ratio.
enum class ExperimentalObliques { off, mesoclisis, infinitive, both };
struct Diagnostics {
  std::uint32_t lx_max_tokens = 0, lx_omitted = 0, lx_trees = 0;
  std::uint32_t lx_incomplete = 0, dep_incomplete = 0;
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
  Engine(std::string directory, std::vector<int> devices, Profile profile,
         std::string index, SpanSolver solver, ExperimentalObliques experiment);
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
