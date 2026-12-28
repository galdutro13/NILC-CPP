# Separadores, hífens e fronteiras de sentença

As correções [#27](https://github.com/galdutro13/NILC-CPP/issues/27) e [#28](https://github.com/galdutro13/NILC-CPP/issues/28) reduziram as discordâncias de 67 para 22 em 1.460 comparações dirigidas com o NILC-Metrix corrigido. **Todas as 22 posições restantes já divergiam em A e envolvem U+180E.** Nenhum dos 436.992 corpos elegíveis do Carolina contém esse caractere.

## Experimento

Comparamos o C++ de [9982d77](https://github.com/galdutro13/NILC-CPP/tree/9982d77) (A) e de [6aff89b](https://github.com/galdutro13/NILC-CPP/tree/6aff89b) (B) com uma consulta direta a [a0d1f26](https://github.com/galdutro13/nilcmetrix/tree/a0d1f26) (R). Cada implementação recebeu as mesmas 365 entradas, sem normalização adicional. Exigimos igualdade dos valores publicados a cinco casas. No [registro de divergências](spacing-cases-6aff89b.json), cada par mostra R primeiro e o C++ depois.

| Grupo | Entradas | Posições | Divergências de A | Divergências de B |
| --- | ---: | ---: | ---: | ---: |
| Hífens com um ou mais separadores e números com cinco formas de zero | 149 | 596 | 18 | 8 |
| Fronteiras entre palavras, entre sentenças e junto a um número | 216 | 864 | 49 | 14 |
| **Total** | **365** | **1.460** | **67** | **22** |

Os índices de 0 a 3 representam os quatro contextos de hífen e os de 4 a 9, os seis contextos adicionais. O sufixo `d` identifica os casos numéricos. Cada um dos dez contextos foi testado com os 29 caracteres reconhecidos por `str.isspace()` e sete controles, incluindo espaço de largura zero e marca de ordem dos bytes. Repetir em conjunto os dois lotes reproduziu todas as diferenças das execuções separadas. O painel foi construído para revelar erros de fronteira. Sua taxa de discordância não estima a frequência de erros em textos correntes.

| Métrica | Diferenças de A | Diferenças de B |
| --- | ---: | ---: |
| `words` | 9 | 9 |
| `sentences` | 4 | 4 |
| `punctuation_ratio` | 48 | 8 |
| `punctuation_diversity` | 6 | 1 |

## Limite de equivalência

Em `Casa\u180e-escola.`, interpretando `\u180e` como um único caractere, A e B publicam duas palavras e razão 0,66667. R publica uma palavra e 0,50000. Em `Saí de casa.\u180eCheguei à escola.`, A e B reconhecem duas sentenças e R reconhece uma. Em `Dois casos\u180e100,00.`, a correção do separador decimal muda a razão de 0,50000 para 0,25000, ainda diferente de 0,33333 em R. A divergência na contagem de palavras permanece em todas as versões do C++ examinadas nesse ensaio.

O separador vocálico mongol pertence à categoria `Cf` e tem classe bidirecional `BN` no [Unicode 15](https://www.unicode.org/Public/15.0.0/ucd/UnicodeData.txt). Fica fora da definição de [espaço do Python](https://docs.python.org/3.12/library/stdtypes.html#str.isspace). O [PCRE2](https://www.pcre.org/current/doc/html/pcre2pattern.html) inclui U+180E entre os espaços horizontais. Com [`PCRE2_UCP`](../../src/regex.hpp) na compilação avaliada, `\s` o aceita. O [caminho rápido](../../src/punctuation.hpp) consulta o comportamento da biblioteca para concordar com a [via de controle](../../tests/text.cpp). Esse acordo interno pode coexistir com discordância externa. Mudar a classe na tokenização afetaria as entradas de outras métricas. Preservamos a definição do C++ nesta revisão e registramos essa escolha de escopo para decisão separada.

Conferimos o SHA-256 de cada um dos 554 arquivos do Carolina e a identidade do [quadro amostral](../../docs/CAROLINA.md). O [censo de caracteres](spacing.json) contou documentos com ao menos uma ocorrência em 5.443.654.736 caracteres de corpos elegíveis. U+180E esteve ausente. Houve, por exemplo, 2.204 textos com U+00A0 e 458 com U+200B. O censo cobre a edição, o filtro de língua e a extração usados no estudo. Outros acervos podem exigir tratamento distinto.

## Reprodução

Use as [referências, os modelos e a rede isolada](../../docs/CAROLINA.md) do estudo. `CLI_A` e `CLI_B` são os caminhos absolutos dos executáveis das revisões acima. `OUT` é um diretório privado existente com novos destinos. Os arquivos intermediários devem permanecer locais.

```bash
python tools/validation/spacing_cases.py "$R" "$CLI_A" "$AM" "$CLI_B" "$BM" "$OUT/casos" "$REDE"
python tools/validation/spacing.py "$CAROLINA" "$OUT/censo.json"
```
