#pragma once
#include <map>
#include <memory>
#include <string>
#include <vector>
namespace nilc {
using Result = std::map<std::string, double>;
enum class Profile { full, core };
struct Model;
struct Engine {
  explicit Engine(std::string directory, std::vector<int> devices = {},
                  Profile profile = Profile::full);
  std::vector<Result>
  process_batch(const std::vector<std::string> &texts) const;

private:
  std::shared_ptr<const Model> model;
};
} // namespace nilc
