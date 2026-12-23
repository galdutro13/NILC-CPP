#include "gram.hpp"
#include <lm/model.hh>
#include <python/score_sentence.hh>
#include <random>
#include <iostream>
#include <cmath>
#include <bit>
int main(int argc, char **argv) {
  if (argc != 2)
    return 2;
  using namespace nilc::grams;
  std::unique_ptr<lm::base::Model> ref(lm::ngram::LoadVirtual(argv[1]));
  GramModel m;
  m.load(argv[1], *ref);
  std::mt19937_64 gen(20261223);
  for (int i = 0; i < 100000; i++) {
    auto k = i ? gen() : UINT64_MAX;
    auto right = [&](auto table) { return table.bucket(k) == k % table.count; };
    if (!right(m.data.bigrams) || !right(m.data.trigrams) ||
        !right(m.data.vocabulary))
      return 3;
    if (join(k, i) != lm::ngram::detail::CombineWordHash(k, i))
      return 4;
  }
  static const char *parts[] = {"a",
                                "á",
                                "A",
                                "de",
                                "O",
                                "o",
                                "Brasil",
                                "<NUM>",
                                "se",
                                "com",
                                "à",
                                "vida",
                                "mensagem",
                                "muito",
                                "ainda",
                                "eles",
                                "em",
                                "não",
                                "esta",
                                "você",
                                "Portugal",
                                "e",
                                "ele",
                                "rapidamente",
                                "eles",
                                "para",
                                "é",
                                "para",
                                "à",
                                "nenhum",
                                "que",
                                "M",
                                "<s>",
                                "</s>",
                                "<unk>",
                                "XxXxX",
                                "123542367035548",
                                "😄",
                                "cavalo",
                                "\"\"",
                                "o",
                                "",
                                "<UNK>"};
  static const char separators[] = {' ',  ' ',  ' ',  '\n', '\v',
                                    '\t', '\r', '\f', '\0'};
  for (int i = 0; i < 12000; i++) {
    std::string s;
    int n = i % 77;
    for (int j = 0; j < n; j++) {
      if (j)
        s += separators[gen() % std::size(separators)];
      s += parts[gen() % std::size(parts)];
    }
    auto expected = lm::base::ScoreSentence(ref.get(), s.c_str());
    for (bool prefetch : {false, true}) {
      float x = m.score(s.c_str(), prefetch);
      if (bits(x) != bits(expected)) {
        std::cerr << "score mismatch " << i << " " << prefetch << " "
                  << expected << " " << x << "\n";
        return 5;
      }
    }
  }
}
