#pragma once
#include <charconv>
#include <cmath>
#include <stdexcept>
#include <string_view>

namespace nilc::publication {
// NILC-Metrix uses round(x, 5). Python float and NumPy float64 take
// different paths at decimal midpoints.
inline double roundMetric(std::string_view k, double v) {
  if (k.ends_with("_min") || k.ends_with("_max")) {
    // min/max preserve the Python float. Scaling a proportion (e.g.
    // 1/320) can round it onto an exact half. Only then does the fast
    // path need the original binary64 value for decimal rounding.
    double scaled = v * 1e5, integral = std::nearbyint(scaled);
    if (std::abs(scaled - integral) != 0.5)
      return integral / 1e5;
  }
  // The four psycholinguistic means and population deviations pass
  // through np.nan_to_num, which returns float64. Their band proportions
  // still use Python float, as do the non-span LSA means.
  if (k.ends_with("_std") || (k.ends_with("_mean") && !k.starts_with("lsa_")) ||
      k == "personal_pronouns" || k == "mean_noun_phrase" ||
      k == "std_noun_phrase" || k == "lsa_span_mean" ||
      k.contains("diversity") || k == "ttr" ||
      k.ends_with("_standard_deviation")) {
    return std::nearbyint(v * 1e5) / 1e5;
  }
  char buf[64];
  auto r =
      std::to_chars(buf, buf + sizeof(buf), v, std::chars_format::fixed, 5);
  if (r.ec != std::errc{} || std::from_chars(buf, r.ptr, v).ec != std::errc{})
    throw std::runtime_error("metric outside decimal conversion range");
  return v;
}
} // namespace nilc::publication
