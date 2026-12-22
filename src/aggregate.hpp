#pragma once
struct Mean {
  double sum = 0, err = 0, n = 0, least = INFINITY;
  void add(double x) {
    double t = sum + x;
    err += abs(sum) >= abs(x) ? (sum - t) + x : (x - t) + sum;
    sum = t;
    n++;
    least = min(least, x);
  }
  double value() const { return n ? (sum + err) / n : 0.; }
};
double pairSum(const double *p, size_t n) {
  if (n < 8)
    return accumulate(p, p + n, 0.);
  if (n > 128) {
    auto h = n / 2 / 8 * 8;
    return pairSum(p, h) + pairSum(p + h, n - h);
  }
  double a[8] = {};
  size_t i = 0;
  for (; i + 8 <= n; i += 8)
    for (int j = 0; j < 8; j++)
      a[j] += p[i + j];
  return accumulate(p + i, p + n,
                    ((a[0] + a[1]) + (a[2] + a[3])) +
                        ((a[4] + a[5]) + (a[6] + a[7])));
}
double avg(const vector<double> &v) {
  return v.empty() ? 0. : pairSum(v.data(), v.size()) / v.size();
}
double deviation(vector<double> v) {
  double m = avg(v);
  for (auto &x : v)
    x = (x - m) * (x - m);
  return sqrt(avg(v));
}
