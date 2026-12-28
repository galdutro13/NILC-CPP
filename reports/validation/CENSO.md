# Alcance das correções em toda a população brasileira do Carolina

**436.738 de 436.992 documentos (99,942%) mudaram em pelo menos uma das 135 métricas comparadas em toda a população.** Nos 58.993.920 pares de valores houve 14.334.263 diferenças (24,298%). Cada texto teve, em média, 32,80 colunas alteradas. Os dois motores publicaram números finitos em todas essas posições. A [análise amostral](IMPACTO.md) cobre 152 colunas e inclui falhas de análise, por isso a sua média de 35,09 tem outro denominador.

## O que foi medido

Cada documento entra uma vez por métrica, inclusive quando dois documentos têm conteúdo igual. O universo é o [quadro de 436.992 documentos em português brasileiro](../../docs/CAROLINA.md) da edição analisada. Todos foram incluídos, portanto as contagens nesta análise dispensam pesos amostrais. Comparações com os 1.200 textos usam os pesos do estudo principal. A unidade é o valor publicado em cinco casas. Qualquer diferença numérica conta como mudança, mesmo quando é pequena para a interpretação linguística.

| Faixa em caracteres | Documentos | Saídas comparadas entre motores | Como foram calculadas |
| --- | ---: | ---: | --- |
| Até 213 | 145.690 | 152 | `core` e `full`, contando uma vez as colunas comuns |
| 214 a 2.888 | 145.677 | 145 | `core` e, à parte, os testes adicionais de `full` em três estratos |
| 2.889 a 90.896 | 141.255 | 145 | `core` |
| Acima de 90.896 | 4.370 | 135 | Duas compilações temporárias sem as chamadas de análise semântica latente (LSA) |

Usamos os executáveis de [9982d77](https://github.com/galdutro13/NILC-CPP/commit/9982d77cf2c366c6fd95d9073779aee178b00011) e [6a15be2](https://github.com/galdutro13/NILC-CPP/commit/6a15be29ca78c7ed45408cf3d10ab47f9cb7164a) nas três primeiras faixas. O [estudo das faixas curtas](IMPACTO.md#até-onde-vale-a-taxa-de-100-da-amostra) e os [contrastes](CONTRASTES.md#comparação-com-os-grupos-completos-do-carolina) preservam os resultados das colunas adicionais e os casos em que faltou análise sintática válida.

Nos textos mais longos, o custo de comparar todos os pares de sentenças cresce quadraticamente. Para medir o mesmo conjunto de 135 colunas no tempo disponível, o [programa de verificação](../../tools/validation/tail_columns.py) criou duas cópias temporárias dos commits e suprimiu quatro chamadas que alimentam, encerram ou publicam a LSA. As versões de produção, a biblioteca e os binários de desempenho conservaram todos os cálculos. Escolhemos as 135 métricas de `core` que não dependem da LSA antes de processar a faixa. Nenhum dos dez resultados de LSA foi preenchido por aproximação.

Antes de estender a medição, as duas compilações de controle reproduziram **324.000 de 324.000 valores** dos executáveis completos nos 1.200 documentos, incluindo os 54 textos sorteados da faixa mais longa. Foram 135 métricas por texto e por versão. A [conferência dos 58 lotes](tail-columns.json) repetiu o teste nas entradas comuns, verificou os executáveis e modelos, o conteúdo, a ordem dos documentos e os comprovantes de execução. A [análise de desempenho](DESEMPENHO.md) usa os perfis completos e painéis próprios.

A mudança em uma das 135 colunas basta para identificar um documento afetado, mesmo sem calcular as outras 17. Se as 135 colunas permanecerem iguais, é preciso examinar as outras antes de classificar o documento como inalterado em `full`. Os **254 textos** sem mudanças nas 135 colunas estão na primeira faixa. Nos [resultados completos](IMPACTO.md#até-onde-vale-a-taxa-de-100-da-amostra), todos os 254 também ficaram estáveis em `core`. Dois mudaram apenas nas métricas de constituintes. Assim, há diferenças conhecidas em 436.738 documentos nas colunas de `core` e em **436.740** entre todas as colunas de `full`. Há 252 documentos com igualdade completa observada. A contagem identifica documentos com pelo menos uma diferença. Não se pode deduzir dela quantas das 152 colunas mudaram na população, nem quantas execuções de `full` teriam terminado sem falha.

## Comprimento, gênero e fonte

Os [histogramas por documento](census-documents.json) contam quantas das 135 colunas mudaram em cada texto. A mediana passou de 10 nos textos mais curtos a 82 nos mais longos. Mesmo o documento menos afetado da última faixa teve 42 mudanças, mais que o percentil 95 da primeira. Um texto longo oferece mais oportunidades para que uma construção ou um item lexical afetado apareça pelo menos uma vez.

| Caracteres | Textos com mudança | Células alteradas | Média por texto | P5 | Mediana | P95 | Mínimo a máximo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 a 213 | 145.436 | 1.843.942 | 12,66 | 4 | 10 | 29 | 0 a 74 |
| 214 a 2.888 | 145.677 | 5.328.065 | 36,57 | 16 | 39 | 45 | 1 a 109 |
| 2.889 a 90.896 | 141.255 | 6.800.218 | 48,14 | 40 | 45 | 63 | 1 a 125 |
| Acima de 90.896 | 4.370 | 362.038 | 82,85 | 58 | 82 | 106 | 42 a 125 |
| **População** | **436.738** | **14.334.263** | **32,80** | **5** | **38** | **57** | **0 a 125** |

A contagem de palavras mostra como uma média geral pode esconder a concentração do efeito. `words` mudou em apenas três documentos da primeira faixa e em 1.534 dos 4.370 da última (35,10%). A mediana da população permaneceu em 251 nas duas versões. A diferença líquida foi de +576.245 palavras no total. Os textos da última faixa responderam por +504.395 (87,53% desse saldo), embora representem cerca de 1% da população. Uma análise com peso por palavra pode assim ter um resultado bem diferente da média por documento.

A [tabela por grupo](census-domain-counts.csv) traz 5.805 combinações de grupo e métrica. As médias abaixo incluem os textos em que o valor permaneceu igual.

- **Fonte.** Na Olist foram 11,75 mudanças por documento. Na B2W foram 14,69. Na Folha e UOL foram 40,88, no STF 51,88 e no Diário da Câmara dos Deputados 81,94. Dos 254 documentos sem mudança nas 135 colunas, 235 vieram da Olist, nove da B2W, nove do conjunto de tuítes financeiros e um da Folha e UOL.
- **Gênero.** A razão de pronomes oblíquos cresceu em média 0,01803 nas 160.614 resenhas e 0,21731 nos 32.361 acórdãos. A média de `punctuation_ratio` caiu 0,03124 nos 4.271 tuítes e 0,00013 nas 30.516 legendas. O aumento em `content_words_ambiguity` foi de 0,63167 nas resenhas e 1,48365 nos tuítes.
- **Comprimento.** A proporção com mudança em `oblique_pronouns_ratio` foi de 5,18%, 56,03%, 94,63% e 99,95% nas quatro faixas. Em `punctuation_ratio` foi de 1,57%, 28,36%, 60,55% e 99,98%, respectivamente.

Essas associações marginais misturam composição por fonte, gênero e comprimento. Para comparar grupos mantendo as demais características dentro do suporte comum, ver os [cinco contrastes](CONTRASTES.md#comparação-com-os-grupos-completos-do-carolina). O critério de divulgação é o mesmo das tabelas amostrais, pelo menos cinco textos sorteados por grupo. As quatro faixas e as 15 fontes cobrem os 436.992 textos. Os 24 grupos de gênero cobrem 436.578. Os outros 414 textos continuam nos totais gerais e nas demais margens. As três classificações se sobrepõem.

## Mudanças nas distribuições

Em 134 das 135 colunas houve alguma mudança. A exceção foi `subtitles`. Entre as que mudaram, 133 tiveram movimentos nos dois sentidos. Só `paragraphs` se moveu em uma única direção, com 1.006 aumentos. Contamos 7.484.021 aumentos e 6.850.242 quedas. A média cresceu em 70 métricas e caiu em 64. A mediana mudou em 81 e o percentil 95 em 63. Cada escala tem significado próprio. Somar diferenças brutas de métricas distintas não produziria uma medida interpretável de gravidade.

| Métrica | Textos com mudança | Média anterior → final | Desvio padrão anterior → final | Mediana anterior → final |
| --- | ---: | ---: | ---: | ---: |
| `positive_words` | 427.955 | 0,39989 → 0,10670 | 0,22868 → 0,09948 | 0,36341 → 0,07475 |
| `negative_words` | 398.502 | 0,21637 → 0,03528 | 0,13473 → 0,03383 | 0,20885 → 0,03204 |
| `dalechall_adapted` | 407.298 | 10,21077 → 7,93199 | 2,35046 → 2,52654 | 10,64634 → 8,36727 |
| `content_words_ambiguity` | 381.636 | 4,61269 → 5,65213 | 1,49093 → 1,43589 | 4,36321 → 5,47273 |
| `hypernyms_verbs` | 296.692 | 0,50921 → 0,60819 | 0,38682 → 0,54938 | 0,50000 → 0,52201 |
| `oblique_pronouns_ratio` | 227.200 | 0,05013 → 0,10807 | 0,10923 → 0,14490 | 0 → 0,07692 |
| `demonstrative_pronoun_ratio` | 61.636 | 0,90194 → 0,94544 | 1,30582 → 1,34257 | 0,25862 → 0,29032 |

**Uma média maior pode coexistir com mais quedas do que aumentos.** Em `hypernyms_verbs` houve 113.606 aumentos e 183.086 quedas. O saldo médio na população foi de +0,09898. Nos documentos mais curtos foi de +0,30626, nos da segunda faixa +0,00428 e nas duas últimas −0,01388 e −0,00621. Uma correção aditiva única para séries antigas manteria parte desse viés e introduziria outro nas faixas de sinal oposto.

A [tabela das distribuições](census-distributions.csv) contém também a média das diferenças absolutas e os percentis 5, 25, 75, 95 e 99. As somas usam unidades inteiras de 10⁻⁵ e as somas de quadrados, 10⁻¹⁰. O desvio padrão é populacional. Cada percentil usa o primeiro valor ordenado cuja frequência acumulada atinge a fração indicada. As comparações de motores medem o efeito conjunto. A [atribuição por etapa](ATRIBUICAO.md) e as [consultas ao Python](PYTHON.md) têm coberturas próprias.

## Seleção por escore

No [teste de sensibilidade à seleção](SELECAO.md), fixamos uma cota de 21.849 documentos, a parte inteira de 5% do total. Ao selecionar os maiores escores, `positive_words` exigiu substituir pelo menos 12.459 documentos, `dalechall_adapted` exigiu 6.538 e `words` apenas quatro. O mínimo leva em conta a possibilidade de escolher os empatados para preservar o maior número de textos. Mesmo uma correlação global de postos de 0,854, como em `content_word_standard_deviation`, é compatível com a substituição obrigatória de mais de 70% da seleção.

## O que o sorteio capturou

A estimativa ponderada para essas mesmas 135 métricas foi de 32,51 colunas alteradas por texto. A contagem completa deu 32,80. A mediana do erro absoluto de incidência por coluna foi de 0,255 ponto percentual. Em `punctuation_diversity`, o maior afastamento, a estimativa foi de 25,07% (IC 95% de 23,00% a 27,15%) e o censo encontrou 27,50%.

Dos [106 intervalos publicados para a incidência](census-incidence.csv), 94 continham o valor da população. As 12 exceções ficaram abaixo da incidência real. Dez são máximos e desvios de adjetivos, advérbios, substantivos, pronomes e verbos. As duas restantes são `min_cw_freq` e `punctuation_diversity`. Essas métricas compartilham textos e etapas. Os 12 desvios não representam 12 ensaios independentes. Nas outras 29 colunas não houve intervalo publicável pelo critério amostral. Por exemplo, `tmp_neg_conn_ratio` mudou em dois textos sorteados e em 43 na população.

Para verificar a dependência, contamos quantas das dez estatísticas morfossintáticas mudaram [no mesmo documento](census-ranks.json). Em 49.457 textos houve ao menos uma mudança e em 39.045 mudaram as dez. Esses últimos concentraram 390.450 das 433.503 mudanças do grupo (90,07%). As correlações entre os indicadores de mudança nas 45 duplas de métricas foram de 0,911 a 0,984, com mediana de 0,945. Contar as dez como confirmações independentes superestimaria a evidência.

O resultado exato vale para as saídas dessas versões nesta edição. Conferir a implementação contra o NILC-Metrix, atribuir mudanças a uma correção ou avaliar a adequação linguística de uma heurística exige evidência adicional.

## Como verificar

Uma segunda implementação refez as 58.993.920 comparações com aritmética decimal de escala fixa e ordenação integral para os quantis. Confirmou as somas, as somas de quadrados, as 5.805 linhas por grupo e os 44 histogramas, incluindo o geral. Em cópias de teste, o verificador público rejeitou 43 alterações propositais nos agregados, na cobertura e nas identificações de grupo.

Quem tem apenas os resultados agregados pode conferir a incidência por coluna nas quatro faixas, o total de mudanças por texto, o sinal e o valor médio dos deslocamentos, os desvios e a ordenação dos quantis. Sem as observações individuais não é possível reconstruir os quantis de origem só a partir dessas tabelas. O programa também verifica se as contagens, somas e histogramas publicados por fonte e por faixa reconstituem o total da população.

```bash
V=tools/validation
D=reports/validation
python tests/tail_columns.py
python "$V/tail_columns.py" published "$D/tail-columns.json"
python "$V/census_incidence.py" "$D/short-texts.json" "$D/census-support.json" \
  "$D/tail-columns.json" "$D/census-incidence.csv" --check
python "$V/census_moments.py" published "$D"
```

Para recalcular com os textos, siga o [protocolo do Carolina](../../docs/CAROLINA.md) em diretórios privados. Complete o [censo das duas primeiras faixas](IMPACTO.md#como-refazer-o-censo) e a [extensão dos contrastes](CONTRASTES.md#reprodução-dos-contrastes-censitários). Use o mesmo `OUT`, a árvore de fontes do KenLM 0.3.0 em `KENLM`, os históricos Git dos dois motores e a cadeia de compilação do macOS. Os comandos abaixo mantêm os textos, os identificadores e as matrizes por documento no diretório privado de trabalho.

```bash
V=tools/validation
Z="$OUT/longos"
mkdir "$Z"
python "$V/tail_columns.py" build "$Z/bin" "$KENLM" --jobs 2
python "$V/tail_columns.py" extract "$CAROLINA" "$Z/text"
args=("$W" "$Z/bin" "$AM" "$BM" "$Z/results")
python "$V/tail_columns.py" pilot "${args[@]}"
args+=("$Z/text" "$PAINEIS/ptbr.parquet")
python "$V/tail_columns.py" run "${args[@]}"
python "$V/tail_columns.py" check "${args[@]}" "$OUT/tail-columns.json"
python "$V/census_incidence.py" "$OUT/short-texts.json" "$OUT/census-support.json" \
  "$OUT/tail-columns.json" "$OUT/census-incidence.csv"
python "$V/census_moments.py" calculate "$PAINEIS/ptbr.parquet" \
  "$OUT/curtos" "$OUT/contrastes" "$Z" "$OUT/short-texts.json" \
  "$OUT/census-support.json" "$OUT/tail-columns.json" "$OUT"
```
