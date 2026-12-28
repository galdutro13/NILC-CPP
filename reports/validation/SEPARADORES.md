# Separadores, hífens e fronteiras de sentença

**O motor [ccebc8b](https://github.com/galdutro13/NILC-CPP/commit/ccebc8bde6175b71f1147f861be804eab9db1765) coincidiu com o NILC-Metrix corrigido nas 1.460 comparações dirigidas.** As correções [#27](https://github.com/galdutro13/NILC-CPP/issues/27) e [#28](https://github.com/galdutro13/NILC-CPP/issues/28) haviam reduzido as discordâncias de 67 para 22. Todas as 22 envolviam U+180E e já ocorriam antes dessas duas intervenções. Nenhum dos 436.992 corpos elegíveis do Carolina contém esse caractere.

A [verificação das 152 métricas e da entrada do LX](LX.md) encontrou e corrigiu uma segunda divergência na construção das árvores. Os resultados abaixo isolam a mudança anterior, que afeta a segmentação geral.

## Experimento

Comparamos o C++ de [9982d77](https://github.com/galdutro13/NILC-CPP/tree/9982d77) (A) e de [6aff89b](https://github.com/galdutro13/NILC-CPP/tree/6aff89b) (B intermediário) com uma consulta direta a [a0d1f26](https://github.com/galdutro13/nilcmetrix/tree/a0d1f26) (R). Cada implementação recebeu as mesmas 365 entradas, sem normalização adicional. Exigimos igualdade dos valores publicados a cinco casas. No [registro das divergências anteriores](spacing-cases-6aff89b.json), cada par mostra R primeiro e o C++ depois.

| Grupo | Entradas | Posições | Divergências de A | Divergências em 6aff89b | Em ccebc8b |
| --- | ---: | ---: | ---: | ---: | ---: |
| Hífens com um ou mais separadores e números com cinco formas de zero | 149 | 596 | 18 | 8 | 0 |
| Fronteiras entre palavras, entre sentenças e junto a um número | 216 | 864 | 49 | 14 | 0 |
| **Total** | **365** | **1.460** | **67** | **22** | 0 |

Os índices de 0 a 3 representam os quatro contextos de hífen e os de 4 a 9, os seis contextos adicionais. O sufixo `d` identifica os casos numéricos. Cada um dos dez contextos foi testado com os 29 caracteres reconhecidos por `str.isspace()` e sete controles, incluindo espaço de largura zero e marca de ordem dos bytes. Repetir em conjunto os dois lotes reproduziu todas as diferenças das execuções separadas. O painel foi construído para revelar erros de fronteira. Sua taxa de discordância não estima a frequência de erros em textos correntes.

| Métrica | Diferenças de A | Diferenças em 6aff89b | Em ccebc8b |
| --- | ---: | ---: | ---: |
| `words` | 9 | 9 | 0 |
| `sentences` | 4 | 4 | 0 |
| `punctuation_ratio` | 48 | 8 | 0 |
| `punctuation_diversity` | 6 | 1 | 0 |

## Origem da divergência e alcance da correção

Em `Casa\u180e-escola.`, interpretando `\u180e` como um único caractere, as duas versões anteriores publicavam duas palavras e razão 0,66667. R publica uma palavra e 0,50000. Em `Saí de casa.\u180eCheguei à escola.`, as duas versões anteriores reconheciam duas sentenças e R reconhece uma. Em `Dois casos\u180e100,00.`, a correção do separador decimal mudou a razão de 0,50000 para 0,25000, ainda diferente de 0,33333 em R. Nas três entradas, a versão atual reproduz o resultado de R.

O separador vocálico mongol pertence à categoria `Cf` e tem classe bidirecional `BN` no [Unicode 15](https://www.unicode.org/Public/15.0.0/ucd/UnicodeData.txt). Fica fora da definição de [espaço do Python](https://docs.python.org/3.12/library/stdtypes.html#str.isspace). O [PCRE2](https://www.pcre.org/current/doc/html/pcre2pattern.html) inclui U+180E entre os espaços horizontais. Com `PCRE2_UCP`, a sequência `\s` da biblioteca testada aceitava esse caractere. O leitor rápido consultava a mesma biblioteca e reproduzia a classificação divergente.

Após a aprovação da mudança em todo o processamento, [a preparação das expressões](../../src/regex.hpp) passou a explicitar a classe Unicode para `\s` e a aceitar U+180E em `\S`, inclusive dentro de classes de caracteres. A expansão ocorre uma única vez na compilação de cada expressão. O [leitor rápido](../../src/punctuation.hpp) usa a classificação da ICU. Os quatro separadores de informação de U+001C a U+001F continuam com o tratamento anterior. O código conserva os bytes originais e as posições dos tokens.

- O [teste do leitor](../../tests/text.cpp) falhou em `a\u180e-\u180eb` no motor anterior. Conferimos as duas polaridades da classe em todos os 1.112.064 valores escalares Unicode, o tratamento de literais escapados, as classes compostas e as vias rápida e de referência do tokenizador.
- O [teste de regressão da #28](../../tests/metrics_regression.py) passou de 7 para 29 acertos em 29 verificações em cada perfil. A bateria completa desse arquivo passou em 632 de 632 nos dois perfis. A [nova consulta](spacing-cases-ccebc8b.json) usou o mesmo arquivo de 365 entradas e conferiu novamente o resultado de A.
- O [controle sobre todas as colunas](spacing-effect-ccebc8b.json) comparou a CLI em uma thread e a API indexada em duas. A versão atual reproduziu 52.925 de 52.925 posições entre as duas interfaces em `core` e 55.480 de 55.480 em `full`. Ao trocar somente o código da correção de U+180E, houve 404 alterações em 74 métricas de `core` e 465 em 81 métricas de `full`. Todas se concentram nas dez entradas com o caractere. As outras 355 ficaram idênticas. Na versão atual cada uma das dez entradas também produziu os mesmos escores e estados do respectivo controle com U+2060.

Conferimos o SHA-256 de cada um dos 554 arquivos do Carolina e a identidade do [quadro amostral](../../docs/CAROLINA.md). O [censo de caracteres](spacing.json) contou documentos com ao menos uma ocorrência em 5.443.654.736 caracteres de corpos elegíveis. U+180E esteve ausente. Houve, por exemplo, 2.204 textos com U+00A0 e 458 com U+200B. O censo cobre a edição, o filtro de língua e a extração usados no estudo. Outros acervos podem exigir tratamento distinto.

## Reprodução

Use as [referências, os modelos e a rede isolada](../../docs/CAROLINA.md) do estudo. `CLI_A` e `CLI_B` apontam para os executáveis de `9982d77` e `ccebc8b`. `CLI_6AFF89B` indica o executável intermediário. Para a [API](../../docs/BENCHMARK_CORRECOES.md), `API_B` indica `bench-api` e `INDEX_B` o índice de B. `OUT` é um diretório privado existente com novos destinos. Os arquivos intermediários devem permanecer locais.

```bash
python tools/validation/spacing_cases.py "$R" "$CLI_A" "$AM" "$CLI_B" "$BM" "$OUT/casos" "$REDE"
python tools/validation/spacing.py "$CAROLINA" "$OUT/censo.json"
python tools/validation/spacing_effects.py native "$CLI_6AFF89B" "$CLI_B" \
  "$API_B" "$BM" "$INDEX_B" "$OUT/efeito"
```
