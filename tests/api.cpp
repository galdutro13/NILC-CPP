// The public library is also used without Arrow or a process per batch.
#include "nilc/engine.hpp"
#include <algorithm>
#include <cmath>
#include <iostream>
#include <omp.h>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
using namespace nilc;
void require(bool ok) {
  if (!ok)
    throw std::runtime_error("API consistency failure");
}
void compare(const std::vector<Result> &expected, const DenseBatch &batch) {
  require(expected.size() == batch.rows);
  const auto width = batch.names.size();
  require(width == 145 || width == 152);
  require(batch.values.size() == width * batch.rows);
  for (size_t i = 0; i < batch.rows; ++i) {
    const Result &row = expected.at(i);
    require(row.size() == width);
    size_t col = 0;
    for (auto &[name, value] : row) {
      require(name == batch.names.at(col));
      auto x = batch.values.at(i * width + col++);
      require(is_query_error(value) == is_query_error(x));
      require(is_syntax_error(value) == is_syntax_error(x));
      require(is_missing(value) == is_missing(x));
      require(value == x || (std::isnan(value) && std::isnan(x)));
    }
  }
}
} // namespace

int main(int argc, char **argv) try {
  if (argc < 2 || argc > 3)
    throw std::runtime_error("test-api MODELS [DEVICE|--full]");
  const bool full = argc == 3 && std::string_view(argv[2]) == "--full";
  const auto profile = full ? Profile::full : Profile::core;
  std::vector<std::string> data = {"",
                                   "Eu.",
                                   "O gato viu a menina.\n\nEla voltou.",
                                   "Óleo & água!",
                                   "João voltou? João voltou.",
                                   "İa e Érica foram à estação.",
                                   "• Um <t>exemplo</t> de pontuação...",
                                   "Palavras repetidas repetidas.",
                                   "...",
                                   "Ele veio.\n...\nPai feliz hoje."};
  for (int i = 0; i < 32; i++)
    data.emplace_back("A casa fica perto da escola. Há " + std::to_string(i) +
                      " livros na mesa.");
  auto long_index = data.size();
  std::string long_text = "O gato dorme.\n";
  for (int i = 0; i < 700; ++i)
    long_text += "casa ";
  data.push_back(long_text + ".");
  constexpr char embedded[] = "A ca\0sa é boa.";
  data.emplace_back(embedded, sizeof(embedded) - 1);
  // A string_view can refer to an interior region of an input buffer.
  // Leave nonzero data immediately after every view.
  std::vector<std::string> buffers;
  for (const auto &text : data)
    buffers.push_back("prefix" + text + " Do not count this.");
  std::vector<std::string_view> views;
  for (size_t i = 0; i < data.size(); ++i)
    views.emplace_back(buffers[i].data() + 6, data[i].size());
  std::vector<Diagnostics> diagnostics(1);
  std::vector<Result> expected;
  omp_set_num_threads(2);
  {
    Engine first(argv[1], {}, profile);
    expected = first.process_batch(data, &diagnostics);
    require(diagnostics.size() == data.size());
    require(expected.front().size() == (full ? 152 : 145));
    require(is_query_error(expected.back().at("cw_freq")));
    if (full) {
      require(diagnostics.at(2).lx_trees > 0);
      auto &d = diagnostics.at(long_index);
      require(d.lx_trees == 1 && d.lx_omitted == 1 && d.lx_max_tokens == 701 &&
              !d.lx_incomplete && !d.dep_incomplete);
      const auto &row = expected.at(long_index);
      require(std::count_if(row.begin(), row.end(), [](const auto &kv) {
                return is_syntax_error(kv.second);
              }) == 6);
      require(is_syntax_error(row.at("yngve")) &&
              !is_query_error(row.at("yngve")) &&
              std::isfinite(row.at("dep_distance")));
      require(!is_syntax_error(expected.front().at("mean_noun_phrase")));
    } else
      require(std::all_of(diagnostics.begin(), diagnostics.end(), [](auto d) {
        return !d.lx_trees && !d.lx_omitted && !d.lx_max_tokens;
      }));
    require(expected.front().at("words") == 0);
    for (size_t i : {0, 8}) {
      const auto &r = expected.at(i);
      require(std::count_if(r.begin(), r.end(), [](const auto &kv) {
                return is_missing(kv.second);
              }) == 18);
      for (const auto &c : {"verbs", "nouns", "adjectives", "adverbs",
                            "pronouns", "content_word"})
        for (const auto &stat : {"_min", "_max", "_standard_deviation"}) {
          auto value = r.at(std::string(c) + stat);
          require(is_missing(value) && !is_query_error(value) &&
                  !is_syntax_error(value));
        }
    }
    require(expected.at(9).at("verbs_min") == 0);
    require(expected.at(9).at("nouns_standard_deviation") == 0.16667);
    require(expected.at(2).at("sentences") == 2);
    auto empty = first.process_dense({}, &diagnostics);
    require(!empty.rows && empty.values.empty() && diagnostics.empty());
    compare(expected, first.process_dense(views));
    std::reverse(views.begin(), views.end());
    std::reverse(expected.begin(), expected.end());
    compare(expected, first.process_dense(views));
  }
  // Exercise worker-local caches across engine destruction and recreation.
  std::vector<int> devices;
  if (argc == 3 && !full)
    devices.push_back(std::stoi(argv[2]));
  Engine second(argv[1], devices, profile);
  omp_set_num_threads(3);
  compare(expected, second.process_dense(views, &diagnostics));
  require(diagnostics.size() == views.size());
  auto view = std::span<const std::string_view>(views).subspan(1, 4);
  compare({expected.begin() + 1, expected.begin() + 5},
          second.process_dense(view));
  require(second.process_batch({}, &diagnostics).empty() &&
          diagnostics.empty());
  std::cout << (full ? "full" : "core") << " API ok\n";
} catch (const std::exception &e) {
  std::cerr << e.what() << "\n";
  return 1;
}
