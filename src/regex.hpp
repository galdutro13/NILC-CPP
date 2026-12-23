#pragma once
struct Regex {
  shared_ptr<pcre2_code> re;
  Regex(string p) {
    int err;
    size_t pos;
    re.reset(pcre2_compile((PCRE2_SPTR)p.data(), p.size(),
                           PCRE2_UTF | PCRE2_UCP, &err, &pos, nullptr),
             pcre2_code_free);
    if (!re)
      throw runtime_error(p);
    pcre2_jit_compile(re.get(), PCRE2_JIT_COMPLETE);
  }
  template <class F> void scan(const string &s, F f) const {
    unique_ptr<pcre2_match_data, decltype(&pcre2_match_data_free)> d(
        pcre2_match_data_create_from_pattern(re.get(), nullptr),
        pcre2_match_data_free);
    for (size_t i = 0; i < s.size();) {
      int n = pcre2_match(re.get(), (PCRE2_SPTR)s.data(), s.size(), i,
                          PCRE2_NO_UTF_CHECK, d.get(), nullptr);
      if (n == -1)
        return;
      if (n < 0)
        throw runtime_error("PCRE " + to_string(n));
      auto o = pcre2_get_ovector_pointer(d.get());
      f(o, n);
      i = o[1];
    }
  }
  string sub(const string &s, string_view replacement) const {
    string r;
    size_t last = 0;
    scan(s, [&](auto o, int n) {
      r.append(s, last, o[0] - last);
      last = o[1];
      for (size_t i = 0; i < replacement.size(); i++) {
        if (replacement[i] == '$') {
          int k = replacement[++i] - '0';
          if (k < n && o[k * 2] != string::npos)
            r.append(s, o[k * 2], o[k * 2 + 1] - o[k * 2]);
        } else
          r += replacement[i];
      }
    });
    r.append(s, last);
    return r;
  }
  vector<string> split(const string &s) const {
    vector<string> ret;
    scan(s, [&](auto o, int) { ret.push_back(s.substr(o[0], o[1] - o[0])); });
    return ret;
  }
};
