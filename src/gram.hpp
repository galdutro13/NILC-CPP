#pragma once
#include "gram_tables.hpp"
#include <string>
#include <memory>
#include <vector>
#include <span>
namespace lm::base {
class Model;
}
namespace nilc::grams {
struct GramModel {
  Tables data;
  Key start = 0, end = 0;
  std::shared_ptr<void> owner;
  void load(const std::string &file, const lm::base::Model &model);
  static void hash(const char *sentence, std::vector<Key> &keys);
  float score(const char *sentence, bool prefetch) const;
};
} // namespace nilc::grams
