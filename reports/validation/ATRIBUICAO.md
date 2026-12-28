# Quais mudanças produziram o resultado final

A [revisão dos 33 diagnósticos](REVISAO.md) inclui dois controles de execução e proveniência, #32 e #33. As outras 31 questões compõem a trajetória abaixo. O painel de [1.200 documentos do Corpus Carolina](IMPACTO.md) tem 182.400 células em `full`. Cada célula corresponde a um documento e uma métrica. Há 174.000 células comuns a `core`.

**46.381 células terminaram diferentes.** Em 38.002 houve uma única mudança observável. Em 8.379 houve duas ou mais. Outras 43 voltaram ao estado de A depois de duas mudanças. As 135.976 restantes não mudaram em nenhuma etapa. A soma dos eventos intermediários é 55.529 em `full`, incluindo 52.720 em `core`. Os perfis compartilham as colunas comuns.

| Mudanças observadas na mesma célula | Diferentes ao final | Iguais ao final |
| ---: | ---: | ---: |
| 0 | 0 | 135.976 |
| 1 | 38.002 | 0 |
| 2 | 7.751 | 43 |
| 3 | 576 | 0 |
| 4 | 49 | 0 |
| 5 | 3 | 0 |

## Incidência na ordem das alterações

A tabela usa o conjunto de documentos com ao menos uma mudança na etapa indicada. A porcentagem estima sua incidência nos 436.992 documentos da população-alvo, com ponderação proporcional. Os demais números são contagens da amostra. A coluna **Única** conta células cuja única mudança ocorreu nessa etapa. **Compartilhada** conta eventos em células que mudaram mais de uma vez e terminaram diferentes. **Anulada** conta eventos em células que voltaram a A. A soma das três colunas é o número de eventos da etapa. A coluna **Métricas** inclui efeitos indiretos.

| Issue e componente | Textos | % estimada | Métricas | Eventos | Única | Compartilhada | Anulada |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [#25](https://github.com/galdutro13/NILC-CPP/issues/25) Limpeza de marcadores | 27 | 0,76 | 143 | 2.099 | 1.059 | 1.032 | 8 |
| [#26](https://github.com/galdutro13/NILC-CPP/issues/26) Segunda segmentação | 106 | 5,48 | 117 | 2.788 | 1.543 | 1.237 | 8 |
| [#27](https://github.com/galdutro13/NILC-CPP/issues/27) Separadores de números | 370 | 26,25 | 2 | 702 | 491 | 211 | 0 |
| [#28](https://github.com/galdutro13/NILC-CPP/issues/28) Identidade do hífen | 135 | 8,40 | 2 | 148 | 17 | 131 | 0 |
| [#30](https://github.com/galdutro13/NILC-CPP/issues/30) Entrada do LX | 636 | 49,06 | 6 | 2.466 | 2.297 | 169 | 0 |
| [#31](https://github.com/galdutro13/NILC-CPP/issues/31) Falha sintática parcial | 2 | 0,00057 | 6 | 12 | 7 | 5 | 0 |
| [#14](https://github.com/galdutro13/NILC-CPP/issues/14) Frequências conflitantes | 0 | 0,00 | 0 | 0 | 0 | 0 | 0 |
| [#29](https://github.com/galdutro13/NILC-CPP/issues/29) Agregação brWaC | 894 | 70,14 | 4 | 3.426 | 3.085 | 341 | 0 |
| [#1](https://github.com/galdutro13/NILC-CPP/issues/1) LIWC por palavra e categoria | 1.173 | 97,82 | 2 | 2.254 | 941 | 1.312 | 1 |
| [#2](https://github.com/galdutro13/NILC-CPP/issues/2) Caixa e acentos no LIWC | 860 | 68,23 | 2 | 1.340 | 30 | 1.309 | 1 |
| [#15](https://github.com/galdutro13/NILC-CPP/issues/15) Homografia e escolha de lema | 1.019 | 82,78 | 38 | 23.917 | 18.444 | 5.443 | 30 |
| [#3](https://github.com/galdutro13/NILC-CPP/issues/3) Dale–Chall por forma ou lema | 1.117 | 92,04 | 1 | 1.117 | 254 | 855 | 8 |
| [#4](https://github.com/galdutro13/NILC-CPP/issues/4) Biderman com grafia protegida | 133 | 8,47 | 2 | 157 | 0 | 157 | 0 |
| [#5](https://github.com/galdutro13/NILC-CPP/issues/5) Densidade de palavras de conteúdo | 1.162 | 96,40 | 3 | 2.654 | 2.445 | 209 | 0 |
| [#6](https://github.com/galdutro13/NILC-CPP/issues/6) Estatísticas sem sentença lexical | 146 | 8,65 | 17 | 1.629 | 1.483 | 146 | 0 |
| [#7](https://github.com/galdutro13/NILC-CPP/issues/7) Intervalos psicolinguísticos | 937 | 74,95 | 6 | 3.029 | 372 | 2.651 | 6 |
| [#16](https://github.com/galdutro13/NILC-CPP/issues/16) Populações de ambiguidade | 1.109 | 91,08 | 5 | 3.540 | 2.320 | 1.218 | 2 |
| [#21](https://github.com/galdutro13/NILC-CPP/issues/21) Chave de hiperônimos | 789 | 62,31 | 1 | 789 | 436 | 347 | 6 |
| [#20](https://github.com/galdutro13/NILC-CPP/issues/20) Gênero e número de substantivos | 99 | 5,92 | 4 | 221 | 178 | 37 | 6 |
| [#8](https://github.com/galdutro13/NILC-CPP/issues/8) Pessoa do discurso | 101 | 7,80 | 2 | 202 | 200 | 2 | 0 |
| [#22](https://github.com/galdutro13/NILC-CPP/issues/22) Sufixos nominais | 418 | 29,87 | 1 | 418 | 398 | 20 | 0 |
| [#9](https://github.com/galdutro13/NILC-CPP/issues/9) Etiqueta de “nenhum” | 139 | 8,42 | 1 | 139 | 124 | 15 | 0 |
| [#13](https://github.com/galdutro13/NILC-CPP/issues/13) Operador composto incompleto | 0 | 0,00 | 0 | 0 | 0 | 0 | 0 |
| [#17](https://github.com/galdutro13/NILC-CPP/issues/17) Pronomes oblíquos | 678 | 52,03 | 1 | 678 | 667 | 11 | 0 |
| [#18](https://github.com/galdutro13/NILC-CPP/issues/18) Concordância demonstrativa | 174 | 10,01 | 1 | 174 | 89 | 85 | 0 |
| [#19](https://github.com/galdutro13/NILC-CPP/issues/19) Artigo com “mesmo” ou “próprio” | 109 | 5,38 | 1 | 109 | 33 | 76 | 0 |
| [#23](https://github.com/galdutro13/NILC-CPP/issues/23) Inventários de conjunções | 672 | 52,12 | 2 | 836 | 642 | 189 | 5 |
| [#24](https://github.com/galdutro13/NILC-CPP/issues/24) Ocorrências de conjunções | 159 | 9,39 | 2 | 234 | 53 | 176 | 5 |
| [#10](https://github.com/galdutro13/NILC-CPP/issues/10) Pares da similaridade LSA | 436 | 24,70 | 1 | 436 | 384 | 52 | 0 |
| [#11](https://github.com/galdutro13/NILC-CPP/issues/11) Fronteira do histórico LSA | 4 | 0,22 | 2 | 4 | 3 | 1 | 0 |
| [#12](https://github.com/galdutro13/NILC-CPP/issues/12) Precisão da projeção LSA | 9 | 0,62 | 2 | 11 | 7 | 4 | 0 |

As incidências pequenas, em especial os dois textos da #31 e os quatro da #11, têm pouca sustentação amostral. O [arquivo de incidências](carolina/issues/issues.csv) omite intervalos quando o suporte é insuficiente. Um zero na tabela indica ausência de mudanças observadas nesse passo.

- A #13 depende de um prefixo de operador incompleto com a etiqueta correspondente. O [controle dirigido](REVISAO.md) reproduziu o problema. A [verificação dos 436.992 documentos](#operadores-incompletos-no-fim-da-sentença) não encontrou nenhuma ativação com as etiquetas previstas.
- A #14 formalizou a escolha do maior ID na exportação do C++, preservando os resultados. O experimento que escolhe o menor ID para comparar com o Python responde a outra pergunta. Nenhum dos dois identifica a frequência verdadeira das entradas em conflito.
- Na #15 os 1.019 textos cobrem a mudança completa, incluindo a classe gramatical. A incidência das [25 preferências aprendidas](../../docs/LEMAS.md) isoladamente é menor. O mesmo cuidado vale para as 109 mudanças da #19, que introduz as expressões com o filtro aprovado. A comparação do filtro com a versão que aceita todos os pares altera 197 documentos na [análise de variantes](../../docs/PRONOMES.md).
- Em #17 houve 632 aumentos e 46 reduções na proporção de oblíquos. As extensões para mesóclises e sujeitos de infinitivo ficaram desativadas durante a comparação principal. As incidências de [48, 25 e 61 textos](variants.csv) referem-se às intervenções experimentais.

## Dependências e efeitos indiretos

Um evento mede a diferença imediatamente antes e depois da etapa na ordem de integração. Alterações que não chegam à quinta casa, ou que preservam o mesmo estado de ausência, podem não gerar um evento. Uma sequência compartilhada evidencia dependência do resultado em relação a vários passos do percurso. Determinar causalidade independente ou uma interação estatística exigiria comparações adicionais.

- Em `idade_aquisicao_std`, 820 documentos seguiram exatamente a sequência #15 → #7. A lematização altera quais predições entram no cálculo. A limitação dos escores altera a dispersão. A mesma sequência aparece em 819 médias e em 751 proporções da faixa superior.
- Em `positive_words`, 753 documentos seguiram #1 → #2, combinando a unidade de contagem com a normalização das consultas. Em `negative_words` foram 473.
- Em `dalechall_adapted`, 703 documentos terminaram diferentes após a sequência exata #15 → #3 e oito voltaram ao valor inicial. Em 113, somou-se a decisão de grafia da #4. Os únicos três casos de cinco mudanças foram #25 → #26 → #15 → #3 → #4, todos nessa métrica.
- Na LSA, #10 alterou `lsa_all_std` em 436 textos, com 261 aumentos e 175 reduções. Há quatro eventos na fronteira da #11, todos de 0,00001. A #12 produziu 11 eventos em nove textos, chegando a 0,00075 em `lsa_span_std`. A [verificação independente](LSA.md) cobre também os documentos mais longos.

### Componentes corrigidos juntos

Três pares foram decompostos com versões intermediárias. Para cada um, reexecutamos as combinações com nenhuma, com cada uma separadamente e com as duas correções, mantendo as demais etapas fixas. O efeito conjunto é contado uma vez por célula, ainda que ambos os passos tenham alterado seu valor.

| Par | Eventos na sequência da tabela, por issue | Eventos invertendo a ordem, por issue | Mudanças conjuntas | Textos com mudança conjunta |
| --- | ---: | ---: | ---: | ---: |
| #25 e #26 | 2.099 e 2.788 | 2.096 e 2.784 | 4.405 | 118 |
| #27 e #28 | 702 e 148 | 701 e 147 | 717 | 386 |
| #5 e #6 | 2.654 e 1.629 | 2.689 e 1.629 | 4.137 | 1.162 |

Na #28, por exemplo, a segunda posição após #27 tem 135 documentos afetados. Ao aplicar #28 primeiro, são 134. A decomposição por ordem preserva os dois números. Dividir o efeito conjunto de forma aditiva entre os dois defeitos omitiria essa diferença.

### Heterogeneidade

Sob as restrições de suporte descritas na [avaliação do impacto](IMPACTO.md), a incidência da #7 nas resenhas da B2W passou de 31,28% na faixa de até 213 caracteres para 70,21% entre 214 e 2.888. A diferença estimada foi de 38,94 pontos percentuais, com intervalo pontual de 95% de 24,50 a 53,37. Ao padronizar por fonte e gênero nas notícias da Folha e seções do Jornal da USP, a incidência de #17 subiu de 59,72% na segunda faixa para 93,90% na terceira. O contraste foi de 34,17 pontos, com intervalo de 27,26 a 41,09. Calculamos diferenças antes do arredondamento. São comparações exploratórias entre grupos, sujeitas a diferenças na oportunidade de ocorrência dos fenômenos. Comprimento, origem e gênero não foram aleatorizados.

## Conferência e reprodução

O [protocolo de reconstrução](../../docs/CAROLINA.md) preserva os executáveis, entradas e recursos de cada etapa. A [trajetória](../../tools/validation/trajectory.py) controla o conteúdo de cada extremidade. A [atribuição](../../tools/validation/attribution.py) rejeita eventos fora de ordem, saltos de valor, células finais sem explicação ou controles fatoriais incompletos. O [montador](../../tools/validation/tables.py) cruza as somas por métrica, issue, tamanho do percurso e resultado final. Os agregados podem ser explorados nas tabelas de [transições por métrica](carolina/issues/transitions.csv), [sequências](carolina/issues/sequences.csv), [número de etapas](carolina/issues/paths.csv), [inversão de ordem](carolina/issues/order.csv), [domínios](carolina/issues/issue-domains.csv) e [contrastes](carolina/issues/issue-contrasts.csv).

## O percurso em todos os textos de até 213 caracteres

Há uma diferença entre **quanto cada correção modifica no momento da aplicação** e **o que permanece diferente ao final**. Repetimos a trajetória em todos os 145.690 documentos da primeira faixa do Carolina. Foram 29 passos de `core` com os executáveis históricos. A última etapa coincidiu com o [motor final](https://github.com/galdutro13/NILC-CPP/commit/6a15be29ca78c7ed45408cf3d10ab47f9cb7164a) nas 21.125.050 posições. A mesma trajetória permite [separar as contribuições das #1 e #2 nas resenhas](CONTRASTES.md#conferência-nas-140652-resenhas-curtas).

| Mudanças até a última etapa | Posições |
| ---: | ---: |
| Nenhuma | 19.272.458 |
| Uma | 1.713.254 |
| Duas | 139.010 |
| Três | 328 |

As 1.992.258 mudanças intermediárias deixaram 1.847.245 posições diferentes das de A. Das que mudaram duas ou três vezes, **5.347 voltaram ao valor original**, incluindo 2.883 em `dalechall_adapted`, 822 em `idade_aquisicao_55_7_ratio` e 755 em `hypernyms_verbs`. Uma segunda leitura das 261 saídas intermediárias conferiu 612.626.450 posições, incluindo estados de ausência, e reproduziu as contagens por etapa e as somas das razões lexicais por fonte.

| Etapa na ordem observada | Documentos com mudança | Colunas | Mudanças | Dessas, chegaram ao valor final |
| --- | ---: | ---: | ---: | ---: |
| #25 e #26 | 46 | 112 | 1.477 | 1.138 |
| #27 e #28 | 2.301 | 2 | 4.325 | 4.325 |
| #30 | 0 | 0 | 0 | 0 |
| #31 | 0 | 0 | 0 | 0 |
| #14 | 0 | 0 | 0 | 0 |
| #29 | 27.488 | 4 | 87.030 | 87.030 |
| #1 | 136.485 | 2 | 235.562 | 189.414 |
| #2 | 52.942 | 2 | 55.717 | 55.717 |
| #15 | 77.335 | 34 | 739.476 | 647.261 |
| #3 | 114.926 | 1 | 114.926 | 113.973 |
| #4 | 1.106 | 2 | 1.255 | 1.255 |
| #5 e #6 | 128.818 | 18 | 374.581 | 374.581 |
| #7 | 50.078 | 6 | 150.336 | 150.336 |
| #16 | 107.541 | 5 | 163.684 | 163.684 |
| #21 | 40.117 | 1 | 40.117 | 40.117 |
| #20 | 72 | 4 | 138 | 138 |
| #8 | 793 | 2 | 1.586 | 1.586 |
| #22 | 1.463 | 1 | 1.463 | 1.463 |
| #9 | 1.201 | 1 | 1.201 | 1.201 |
| #13 | 0 | 0 | 0 | 0 |
| #17 | 7.543 | 1 | 7.543 | 7.543 |
| Controle da #17 | 0 | 0 | 0 | 0 |
| #18 | 27 | 1 | 27 | 27 |
| #19 | 171 | 1 | 171 | 171 |
| #23 | 8.390 | 2 | 8.412 | 8.401 |
| #24 | 129 | 2 | 130 | 130 |
| #10 | 1.597 | 1 | 1.597 | 1.597 |
| #11 | 0 | 0 | 0 | 0 |
| #12 | 1.481 | 2 | 1.504 | 1.504 |

Usamos blocos conjuntos quando a mesma revisão introduziu mais de uma correção. Esta série conserva os blocos #25 com #26, #27 com #28 e #5 com #6. A [separação por componente](#componentes-corrigidos-juntos) usa controles distintos no painel de 1.200 textos. O passo de configuração da #17 com os experimentos desligados é um controle. As #30 e #31 tratam de sintaxe, fora das colunas de `core`. Ausência de mudanças nesta faixa não exclui efeitos em outros domínios ou perfis.

A [comparação direta com o Python em oito colunas](IMPACTO.md#oito-métricas-em-toda-a-primeira-faixa) permite interpretar as etapas correspondentes com um referencial adicional. Na #23 mudaram 8.179 razões de conjunções fáceis e 233 de difíceis. Em onze das primeiras ainda faltava a #24 para coincidir com o resultado final. As 130 alterações da #24 incluíram 96 razões de fáceis e 34 de difíceis. As contagens dependem da ordem de aplicação. O efeito de uma correção isolada sobre A pode ser diferente.

### Como conferir o percurso no censo

O [agregado](short-stages.json) identifica as revisões, as assinaturas dos binários e os recibos. `changes` em cada passo conta os eventos por coluna. `reached` conta os que passaram a coincidir com o valor final e `left` os que deixaram de coincidir. Uma posição pode passar pelo valor de chegada e voltar a mudar. `histogram` registra o número de mudanças por posição e `cancelled` registra as que voltaram ao valor inicial. `sums` preserva as somas das duas razões lexicais nas resenhas de B2W e Olist, nessa ordem, em unidades de 10⁻⁵. O [verificador](../../tools/validation/short_stages.py) confere as transições possíveis, a conservação das contagens e as margens da [primeira faixa](short-texts.json).

```bash
python tests/short_stages.py
python tools/validation/short_stages.py published \
  reports/validation/short-texts.json reports/validation/short-stages.json
```

Para executar a série com os textos, use os caminhos absolutos do [censo de textos curtos](IMPACTO.md#como-refazer-o-censo) e os [controles de desempenho](../../docs/BENCHMARK_CORRECOES.md) gerados com os mesmos binários. O executável de cada etapa é conferido com o recibo de `bench-long`. Cada uma usa a combinação de recursos da respectiva revisão. A primeira chamada coleta e confere os arquivos. A segunda relê os resultados e grava o agregado.

```bash
T=tools/validation/short_stages.py
args=("$OUT/curtos" "$PAINEIS/ptbr.parquet" "$A_BIN" "$AM" "$CLI_LX" "$BM"
      "$OUT/short-texts.json" "$W/bin" "$P/bench-long"
      "$(cat "$P/seals/bench-long.sha")" "$OUT/etapas-curtos")
python "$T" run "${args[@]}"
python "$T" run "${args[@]}" --check "$OUT/short-stages.json"
```

### Ordem de aplicação nos textos de até 213 caracteres

Repetimos o [estudo dos três pares](#componentes-corrigidos-juntos) na primeira faixa inteira. Mantivemos as demais etapas fixas no ponto em que cada par entrou. Em cada linha, X e Y denotam as duas issues listadas. As contagens são de células. A última coluna conta os documentos em que o valor de ao menos uma métrica difere após as duas intervenções.

| Par X e Y | X primeiro | Y depois de X | Y primeiro | X depois de Y | Mudanças conjuntas | Documentos |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| #25 e #26 | 125 | 1.352 | 1.352 | 125 | 1.477 | 46 |
| #27 e #28 | 4.266 | 73 | 73 | 4.266 | 4.325 | 2.301 |
| #5 e #6 | 308.211 | 73.439 | 73.439 | 312.041 | 374.581 | 128.818 |

- **Limpeza e segmentação.** Os 2 documentos alterados pela #25 e os 44 pela #26 foram disjuntos nesta faixa. As três mudanças em `words` que o NILC-Metrix confirmou dividem-se em duas na #25 e uma na #26. `sentences` não mudou. O total de palavras pode mudar mesmo com o mesmo número de sentenças.
- **Pontuação.** A #27 alterou 2.243 razões e 2.023 diversidades. A #28 alterou uma razão e 72 diversidades. Houve 14 documentos em que as duas alteraram `punctuation_diversity`. Em cada um, o resultado conjunto também diferiu do inicial. Por isso a soma das duas contagens de eventos excede em 14 o número de posições alteradas pelo par.
- **Estatísticas morfossintáticas.** A #5 alterou 128.813 documentos e a #6, 7.073. Houve interseção em 7.068. Ao passar para o segundo lugar, a contribuição da #5 aumentou 6.806 eventos em `content_word_min` e caiu 2.976 em `content_word_standard_deviation`. Um desvio voltou ao valor inicial depois dos dois passos, em qualquer das ordens. A contagem simples dos dois efeitos isolados não prevê a incidência conjunta.

Para as #25 e #26, rodamos os dois executáveis com uma única mudança em relação a A. Para as demais combinações, usamos as [recontagens de pontuação](../../tools/validation/boundaries.py) e [proporções por sentença](../../tools/validation/language.py) sobre os textos e as sequências observadas de tokens e etiquetas. O registro das sequências preservou as 21.125.050 posições de `core`. Conferimos contra os executáveis históricos os dois extremos de cada recontagem, somando 5.827.600 verificações. Os casos intermediários das recontagens representam combinações experimentais de regras.

O [agregado dos três pares](short-factors.json) registra, por documento e coluna, frequências de padrões de mudança sem identificadores ou dados individuais. Cada chave numérica codifica cinco indicadores pelos pesos 1, 2, 4, 8 e 16 na ordem das cinco colunas de mudanças da tabela. O padrão 31 representa mudança nas cinco comparações. Na contagem por documento, cada indicador assinala mudança em pelo menos uma coluna. O [verificador](../../tools/validation/short_factors.py) compara as margens do efeito conjunto com as 29 etapas.

```bash
D=reports/validation
T=tools/validation/short_factors.py
python "$T" published "$D/short-texts.json" "$D/short-stages.json" \
  "$D/short-factors.json"
```

Após refazer o percurso acima, reutilize os binários `only25` e `only26` produzidos por `snapshots.py` e os mesmos diretórios privados.

```bash
args=("$OUT/curtos" "$PAINEIS/ptbr.parquet" "$AM" "$BM" "$CLI_LX"
      "$W/bin" "$OUT/pares-curtos" "$OUT/short-texts.json")
python "$T" run "${args[@]}"
python "$T" check "${args[@]}" "$OUT/etapas-curtos" \
  "$OUT/short-stages.json" "$OUT/short-factors.json"
```

## Operadores incompletos no fim da sentença

**A #13 é um defeito confirmado sem efeito observado no Carolina.** O [contador anterior](https://github.com/galdutro13/NILC-CPP/blob/04f57f5469712a28deda4bd36649d326128b8ca7/src/extra.hpp#L31-L45) interrompia o teste no fim da sentença mesmo que faltassem palavras da expressão. Isso podia dar um acerto a um prefixo. Para disparar o defeito, o primeiro termo precisa exigir uma etiqueta gramatical. Nas onze expressões compostas do inventário que atendem a essa condição, todos os componentes exigem `KS`.

No [teste com as etiquetas fixadas](../../tests/lexical_regression.py), mantivemos o inventário e atribuímos `KS` às formas sem pontuação. Os 15 prefixos próprios distintos deram contagem indevida em 04f57f5. O caso isolado “a” produziu dois acertos, por “a menos que” e “a não ser que”. Na [correção](https://github.com/galdutro13/NILC-CPP/commit/17b498f728da1945ce3043cb2fdf722e65234e37), todos deram zero. As onze expressões completas conservaram o resultado esperado, inclusive o operador simples “se” no interior de “salvo se” e “exceto se”. O [contador de R](https://github.com/galdutro13/nilcmetrix/blob/a0d1f264e12a2d1ae668ac39283bf40702597a84/text_metrics/utils.py#L158-L219) confirmou os 26 numeradores nessas condições.

### Verificação com etiquetas previstas

Nas duas revisões históricas, segmentamos novamente os 436.992 corpos integrais, somando 134.300.604 sentenças e 1.043.320.743 tokens. A condição necessária é que o fim da sentença coincida com um prefixo próprio de uma dessas expressões. Testamos os três últimos inícios possíveis, pois a expressão mais longa tem quatro componentes. Um sinal de pontuação posterior faz parte da sequência e impede a coincidência. Em cada sentença candidata usamos todos os seus tokens na predição das etiquetas e chamamos a função `Extra::sentence` da revisão correspondente. Uma segunda varredura com o código de 6a15be2, partindo do último token de cada prefixo, reproduziu por documento as contagens de sentenças, tokens, candidaturas e ativações.

| Caracteres por documento | Documentos com candidatos | Sentenças candidatas | Prefixos, com multiplicidade | Ativações indevidas | Sentenças consultadas em R |
| --- | ---: | ---: | ---: | ---: | ---: |
| Até 213 | 54 | 54 | 70 | 0 | 54 |
| 214 a 2.888 | 716 | 973 | 1.774 | 0 | 973 |
| 2.889 a 90.896 | 55.846 | 403.936 | 723.059 | 0 | 1.024 |
| Acima de 90.896 | 4.272 | 1.401.972 | 2.491.019 | 0 | 1.024 |
| **Total** | **60.888** | **1.806.935** | **3.215.922** | **0** | **3.075** |

Havia pelo menos um prefixo em 13,93% dos documentos. Nenhum reuniu as etiquetas necessárias. O total de operadores nas sentenças candidatas foi de 577.303 em cada versão, com diferença zero em cada documento. Essas contagens incluem operadores completos em outras posições da mesma sentença. As [39.937 diferenças em `logic_operators`](census-incidence.csv) entre os motores completos não podem ser atribuídas a esta etapa. A incidência pode ser diferente com outro etiquetador, inventário ou corpus.

Na consulta a R, entregamos as sequências de tokens do C++ ao etiquetador e ao contador do NILC-Metrix corrigido. Para cada faixa com `n` sentenças candidatas, usamos `k = min(1.024, n)` posições igualmente espaçadas na ordem dos lotes, de índice `⌊(2i + 1)n/(2k)⌋` para `0 ≤ i < k`. R confirmou, sentença por sentença, a presença de 5.499 prefixos com multiplicidade, nenhuma ativação indevida e 1.005 ocorrências válidas. A conferência é condicional à tokenização. Esses resultados não entram na contagem de execuções das 152 métricas por documento.

### Como reproduzir a verificação de prefixos

O [programa de comparação](../../tools/validation/prefix_history.py) compila o [instrumento de contagem](../../tools/validation/prefix_probe.cpp) sobre cópias das duas revisões. São necessários os diretórios `curtos`, `contrastes` e `longos` do [censo](CENSO.md#como-verificar), o histórico Git, as fontes locais do KenLM, a ferramenta Ninja e o ambiente macOS do estudo. Use um diretório privado novo para `P`. Ele guarda contagens por documento e tokens da seleção. Apenas o [agregado](operator-prefix.json) é público.

```bash
umask 077
T=tools/validation/prefix_history.py
P="$OUT/operadores"
python "$T" build "$P" "$KENLM"
OMP_NUM_THREADS=4 python "$T" run "$P" "$OUT" "$PAINEIS/ptbr.parquet" "$AM" "$BM"
python "$T" compare "$P" "$OUT" "$PAINEIS/ptbr.parquet" "$R" \
  "$OUT/operator-prefix.json" "$REDE"
```

Para verificar os totais publicados sem o corpus, execute `python tools/validation/prefix_history.py published reports/validation/operator-prefix.json` e `python tests/operator_prefix.py`. Com o ambiente do Mac preparado, `python tests/lexical_regression.py Lexical.test_all_tagged_operator_prefixes` reproduz o controle de 26 entradas.
