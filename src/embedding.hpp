#pragma once
// The original model contains float32 vectors. An unknown word or an empty
// sentence promotes the reduction to double, as in numpy.array(...).mean(0).
struct Embedding {
  Vec x{};
  bool single = false;
  double norm = 0;
  void measure();
  void promoteForSpan() {
    if (single) {
      single = false;
      measure();
    }
  }
};
inline double dot(const Vec &a, const Vec &b) {
  double r = 0;
#pragma omp simd reduction(+ : r)
  for (int j = 0; j < 300; j++)
    r += a[j] * b[j];
  return r;
}
float sdot(const Vec &a, const Vec &b) {
  float r = 0;
  for (int k = 0; k < 300; k++)
    r += float(a[k]) * float(b[k]);
  return r;
}
void Embedding::measure() {
  norm = single ? double(sqrt(sdot(x, x))) : sqrt(dot(x, x));
}
double cosine(const Embedding &a, const Embedding &b) {
  double denom = a.norm * b.norm;
  if (!denom)
    return 0;
  if (a.single && b.single)
    return sdot(a.x, b.x) / float(denom);
  return dot(a.x, b.x) / denom;
}
