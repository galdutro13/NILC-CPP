# Quando uma comparação entre grupos muda de direção

Nas cinco comparações com suporte comum, **26 de 760 diferenças entre médias mudaram de sinal na amostra** entre o C++ anterior (A) e o corrigido (B). As inversões atingiram 22 métricas. Em 22 dos 26 casos, B passou a ter o mesmo sinal do NILC-Metrix corrigido (R). Nos outros quatro, as preferências de lema da [#15](../../docs/LEMAS.md) explicam a diferença em relação a R.

**O [censo dos mesmos grupos](#comparação-com-os-grupos-completos-do-carolina) confirmou sete dessas inversões e encontrou outras 16.** Das 26 observadas na amostra, 13 tinham intervalos de 95% tanto em A quanto em B. Em todas as 13 pelo menos um desses intervalos incluía zero. Nas demais, o tamanho efetivo ou a variação observada não sustentavam intervalos para ambos os lados. As 760 comparações compartilham textos e métricas.

## Exemplo de uma conclusão que merece revisão

Em resenhas com até 213 caracteres, a versão anterior indicava média menor de `positive_words` na Olist do que na B2W. Com a correção, a diferença ficou próxima de zero. A inferência de que a Olist teria **mais** palavras positivas também não se sustenta.

| Versão | B2W, 243 textos | Olist, 78 textos | Olist menos B2W | IC 95% pontual |
| --- | ---: | ---: | ---: | ---: |
| A | 0,53274 | 0,41787 | −0,11488 | −0,19840 a −0,03136 |
| B | 0,19322 | 0,20657 | +0,01335 | −0,02753 a +0,05424 |
| R | 0,19322 | 0,20657 | +0,01335 | −0,02753 a +0,05424 |

O deslocamento pareado da diferença foi de **+0,12823** (IC 95% de +0,05024 a +0,20621). Na [sequência de intervenções](ATRIBUICAO.md), +0,10726 veio da contagem por palavra e categoria na [#1](https://github.com/galdutro13/NILC-CPP/issues/1) e +0,02097 do tratamento de caixa e acentos na [#2](https://github.com/galdutro13/NILC-CPP/issues/2). A inferência vale para essa comparação específica do Carolina. O indicador mede correspondências com o léxico. Ele não determina a opinião global de quem escreveu a resenha.

### Conferência nas 140.652 resenhas curtas

No censo da primeira faixa, a inversão observada no sorteio **não se repetiu**. A diferença Olist menos B2W em `positive_words` ficou menos negativa após as correções. O NILC-Metrix reproduziu cada valor do [motor final nessas resenhas](IMPACTO.md#oito-métricas-em-toda-a-primeira-faixa). São médias das razões por documento, sem ponderação pelo número de palavras de cada resenha.

| Versão | B2W, 106.901 textos | Olist, 33.751 textos | Olist menos B2W |
| --- | ---: | ---: | ---: |
| A | 0,51215 | 0,42100 | −0,09115 |
| 6a15be2 | 0,18906 | 0,16998 | −0,01908 |
| R | 0,18906 | 0,16998 | −0,01908 |

O deslocamento censitário de **+0,07207** está dentro do intervalo amostral de +0,05024 a +0,20621. Os dois contrastes censitários também estão dentro dos respectivos intervalos. O sinal da estimativa pontual corrigida, isoladamente, sugeria uma ordenação diferente da observada no conjunto inteiro.

A [reconstituição das 29 etapas](ATRIBUICAO.md#o-percurso-em-todos-os-textos-de-até-213-caracteres) mostra de onde vieram as mudanças. Para `positive_words`, o bloco de limpeza e segmentação deslocou o contraste em −0,00000059. A correção da unidade de contagem na #1 contribuiu com +0,06812746 e o tratamento de caixa e acentos na #2, com +0,00393975. A contribuição da #2 no censo foi menor do que os +0,02097 estimados na amostra.

Em `negative_words` aconteceu o inverso quanto à detecção do sinal. A amostra indicou +0,02342 em A e +0,00102 depois. No censo o contraste passou de +0,00549 para −0,00007. Após a #1 já era −0,00113 e a #2 o aproximou de zero. Tanto a média corrigida de B2W quanto a de Olist foram calculadas com valores individuais confirmados por R. A inversão é exata para os valores publicados nessa edição. O contraste final é pequeno demais para sustentar, por si só, uma conclusão sobre diferenças de avaliação dos consumidores.

## Cobertura dos contrastes na amostra

Cada linha considera as mesmas 152 métricas. A direção é a média do segundo grupo menos a do primeiro. As diferenças usam a precisão disponível antes de formatar a tabela. Um empate exato entra em categoria própria.

| Primeiro e segundo grupos | Característica mantida | n | Inversões A → B | Dessas, B com o sinal de R |
| --- | --- | ---: | ---: | ---: |
| Até 213 e de 214 a 2.888 caracteres | Resenhas B2W | 243 e 47 | 4 | 3 |
| De 214 a 2.888 e de 2.889 a 90.896 | Notícias da Folha ou seções do Jornal da USP, cada gênero em sua fonte | 263 e 162 | 2 | 1 |
| Seção e rádio | Jornal da USP, de 214 a 2.888 caracteres | 32 e 8 | 6 | 6 |
| `APPELLATE_DECISION_RECORDS_JUR_W` e `REQUEST_FOR_PROPOSALS_JUR_W` | STF, de 2.889 a 90.896 caracteres | 74 e 6 | 6 | 5 |
| B2W e Olist | Resenhas de até 213 caracteres | 243 e 78 | 8 | 7 |

Em 711 comparações, A e B conservaram o mesmo sinal não nulo. Houve 21 empates persistentes, um empate novo (`nouns_max` por gênero no STF) e um desfeito (`second_person_pronouns` por fonte). Entre os contrastes de B e R, quatro tinham sinais opostos. Foram `idade_aquisicao_1_25_ratio` nas duas comparações de comprimento, `idade_aquisicao_25_4_ratio` no STF e `stem_ovl` nas resenhas de duas fontes. A diferença absoluta até o contraste de R diminuiu em 405 comparações, aumentou em 58 e ficou igual em 297. Aproximação de R e validade linguística são questões distintas.

Há outra mudança expressiva em `hypernyms_verbs`. Dentro da B2W, a diferença da segunda faixa de comprimento para a primeira foi de +0,02573 em A (IC de −0,07007 a +0,12154), −0,32147 em B (−0,45663 a −0,18631) e −0,32012 em R. O deslocamento pareado de −0,34721 (−0,46134 a −0,23307) reúne −0,22849 na etapa de lemas e −0,11872 na normalização das chaves de hiperônimos. Esses valores dependem da ordem das intervenções.

## Comparação com os grupos completos do Carolina

**Sete das 26 inversões da amostra ocorreram na mesma direção no censo.** As outras 19 não se repetiram. Houve ainda 16 inversões na população que o sorteio não revelou. As 23 inversões censitárias atingiram 19 métricas. São diferenças entre médias de grupos nesta edição, sem interpretação causal sobre o gênero ou a fonte.

Recontamos os dez estratos necessários usando o mesmo peso de cada par nos dois lados. O suporte reúne **382.822 documentos distintos**, incluindo 881 da amostra. Todos os 26 casos em que a estimativa amostral trocou de sinal puderam ser conferidos. Dos 760 contrastes, 733 têm cobertura integral com valores válidos. Em 696 deles o mesmo sinal não nulo persistiu, em 12 houve empate nas duas versões e em dois surgiu um empate.

| Segundo grupo menos primeiro | N do primeiro | N do segundo | Completos / 152 | Inversões na amostra | Repetidas | Só no censo | Total no censo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| B2W, segunda faixa menos primeira | 106.901 | 19.959 | 146 | 4 | 1 | 1 | 2 |
| Folha e USP, terceira faixa menos segunda | 115.453 | 70.531 | 145 | 2 | 1 | 2 | 3 |
| Jornal da USP, rádio menos seção | 13.507 | 2.441 | 145 | 6 | 0 | 2 | 2 |
| STF, `REQUEST_FOR_PROPOSALS` menos `APPELLATE_DECISION_RECORDS` | 31.825 | 1.961 | 145 | 6 | 5 | 4 | 9 |
| Resenhas, Olist menos B2W | 106.901 | 33.751 | 152 | 8 | 0 | 7 | 7 |
| **Total de comparações** | | | **733** | **26** | **7** | **16** | **23** |

Os tamanhos por linha não se somam porque há grupos repetidos. As duas primeiras linhas mantêm a fonte e o gênero dentro de cada par de faixas. Na segunda linha, a ponderação comum impede que uma mudança na composição de Folha e USP crie um efeito de comprimento. As últimas três mantêm a faixa de comprimento. Os rótulos completos estão na [tabela de resultados](census-contrasts.csv).

Três exemplos ilustram por que a magnitude importa.

- Na B2W, a diferença de `hypernyms_verbs` entre a segunda e a primeira faixa passou de +0,04503 para −0,22472. O deslocamento de −0,26974 está dentro do intervalo amostral. A diferença final tem o mesmo sinal na amostra e na população.
- No STF, a diferença de `lsa_all_std` entre os grupos jurídicos passou de −0,04252 para +0,01867. O movimento de +0,06119 superou o de +0,02701 estimado na amostra. A métrica descreve a dispersão das similaridades entre sentenças.
- No contraste de comprimento da Folha e da USP, `familiaridade_1_25_ratio` passou de +0,0000359 para −0,0000267. Essa é a menor distância de um dos lados até zero entre as 23 inversões. Mesmo o menor sinal é maior em módulo que 0,00001. A resolução de publicação não basta, sozinha, para explicar essas trocas de sinal. A relevância linguística de cada tamanho de efeito continua exigindo avaliação própria.

Em A, 401 dos 422 intervalos amostrais disponíveis para contrastes completos continham o resultado do censo. No motor final foram 405 de 423 e, para o deslocamento pareado, 206 de 213. Esses números descrevem uma amostra específica e apenas os intervalos que o desenho permitiu estimar. As métricas e os textos se repetem entre comparações.

### As duas inversões do Jornal da USP

Os 40 textos sorteados para esse contraste sugeriam que a média da rádio superava a das seções nas duas versões, em ambas as métricas abaixo. Ao incluir os **15.948 textos de rádio e seção da segunda faixa**, as duas diferenças mudaram de sinal. A consulta ao [NILC-Metrix corrigido](census-usp.json) foi dirigida a esse resultado depois de identificadas as inversões. Os outros 1.368 textos dessa fonte na segunda faixa pertencem a sete gêneros fora do contraste inicial.

| Métrica | Versão | Seção, 13.507 textos | Rádio, 2.441 textos | Rádio menos seção |
| --- | --- | ---: | ---: | ---: |
| `negative_words` | A | 0,19505 | 0,19465 | −0,00040 |
| `negative_words` | Final e R | 0,02593 | 0,02910 | +0,00317 |
| `oblique_pronouns_ratio` | A | 0,03571 | 0,03685 | +0,00114 |
| `oblique_pronouns_ratio` | Final e R | 0,10007 | 0,09704 | −0,00303 |

Conferimos 95.688 respostas em seis métricas. A concordância passou de 59.141 para 95.688. O motor final recuperou 15.931 valores de `negative_words` e 8.126 de `oblique_pronouns_ratio`. As quatro colunas de controle foram palavras, sentenças, razão de pontuação e diversidade de pontuação. Uma segunda conta, a partir dos registros da consulta ao Python, reproduziu as 12 médias por gênero e os seis contrastes.

As estatísticas são médias de razões por texto. O deslocamento em `oblique_pronouns_ratio` foi de −0,00417, embora a média dos dois grupos tenha aumentado. A comparação usa o [padrão da #17](../../docs/PRONOMES.md), com tratamento de “se”. A equivalência com R não distingue o papel sintático de cada ocorrência. A contagem lexical de `negative_words` também não classifica o tom geral da matéria.

### Por que 27 contrastes ficaram sem resultado

As sete métricas adicionais de `full` não foram calculadas em todo o suporte do STF nem na comparação de comprimento da Folha e da USP. Isso deixa 14 comparações sem cobertura. As outras 13 exigem pelo menos um valor sintático que faltou ou foi obtido com árvores parciais. Mantivemos o denominador e deixamos o contraste sem estimativa. Descartar os documentos problemáticos mudaria a população comparada.

Em 35.907 textos de três estratos da segunda faixa, a conferência de `full` com `core` recuperou as mesmas 145 colunas comuns em cada versão. Cinco documentos exigiram uma [consulta ao analisador de referência](census-lx.json).

| Situação | Documentos | Resultado |
| --- | ---: | --- |
| Uma sentença com 875 ou 965 posições excedeu o limite | 2 | A calculou a partir de quatro de cinco árvores em cada texto. O motor final restringiu a invalidação aos seis campos do LX e R deu erro nesses 12 cálculos. |
| Um token com 1.528 sinais de adição consecutivos | 1 | A criou 1.533 posições, omitiu a única sentença e publicou `yngve` igual a zero. Com seis posições, o motor final e R obtiveram 1,16667 e coincidiram também nas outras cinco métricas. |
| Uma sentença perdeu todas as posições na entrada do LX | 1 | A publicou valores com 11 árvores para 12 sentenças. O motor final marcou os seis campos ausentes e R registrou seis erros. Caso já contado no [estudo de U+200B](LX.md#avaliação-dos-documentos-expostos-no-carolina). |
| Uma linha só com [hifens opcionais](LX.md#hífen-opcional-em-uma-linha-isolada) | 1 | A interrompeu o lote. A repetição individual preservou `core`. O motor final analisou as 17 sentenças e coincidiu com R nos seis escores. |

Obtivemos **12 coincidências em 12 números de R** e identificamos 18 erros explícitos de R, todos com os respectivos campos ausentes no motor final. Os 12 números incluem os seis do caso de hífen opcional conferido em separado. A [regressão do símbolo repetido](../../tests/syntax_regression.py) verifica que a extensão de uma cadeia de caracteres não determina a quantidade de folhas. Em 4772929 o exemplo `Ana foi para a escola` seguido por um espaço e 1.528 sinais `+` ainda levava a 1.533 posições. Em 3fe19e6 já produzia seis. Nos dois controles sintéticos e no texto completo, R e o motor final coincidiram em 33 resultados. Essa contagem inclui os seis escores do LX no texto completo.

## Como verificar

- [Médias e intervalos](carolina/group-means.csv) usam os cinco contrastes definidos na [análise de impacto](IMPACTO.md). Não houve lacuna ou falha nos grupos comparados, mesmo em R. Os intervalos de cada versão usam os valores por documento. Para `ba`, `br` e `ar` usam as diferenças B−A, B−R e A−R dentro do mesmo documento. Em todos os casos, `diff` equivale a `right` menos `left`. Para `ba` isso mede quanto o contraste se deslocou após as correções.
- [Contribuições por issue](carolina/group-contributions.csv) registram toda etapa que altera ao menos uma célula nos grupos, inclusive quando suas mudanças se compensam. A soma das contribuições recuperou exatamente o deslocamento de cada um dos 760 contrastes a partir das frações originais. Um texto pode participar em várias etapas.
- O [programa](../../tools/validation/group_means.py) dá a cada bloco comparável peso proporcional ao número combinado de documentos no universo, igual nos dois lados. Os valores publicados em cinco casas são convertidos a inteiros e as médias são frações exatas. Assim, erros de soma em ponto flutuante não criam inversões. A variância usa os estratos de amostragem e a correção para população finita. Como os grupos comparados pertencem a estratos disjuntos, suas variâncias são somadas. Exigimos tamanho efetivo de pelo menos 30 e erro padrão positivo em cada lado para publicar um intervalo. Os limites são exploratórios, sem ajuste para comparações múltiplas.
- As [provas com populações pequenas](../../tests/survey.py) cobrem um empate exato, uma inversão de 0,0000025 para −0,0000025, movimentos sucessivos, ausência dentro do suporte e a variância pareada conhecida. Uma segunda conta, por frações diretamente da matriz privada, reproduziu as 4.560 estimativas, os 3.680 limites disponíveis e todas as 760 somas por intervenção. A [reprodução](../../docs/CAROLINA.md) parte dos mesmos textos, estratos, resultados e versões congeladas.

### Reprodução dos contrastes censitários

A [tabela por contraste](census-contrasts.csv) conserva os 760 pares de grupos e métricas da análise amostral, na mesma ordem. `sample_order` registra o resultado do sorteio e `order` o do censo. `reversed` denota sinais opostos e não nulos em A e no motor final. `tie` exige diferença zero em ambos. `split` significa que um empate foi desfeito, `joined` que houve novo empate e `preserved` que o sinal não nulo se manteve. `not_covered` marca uma coluna sem cobertura integral. `incomplete` impede estimar a média se faltar um resultado válido no suporte.

As [somas por estrato](census-support.json) são inteiras em unidades de 10⁻⁵. Para cada lado guardamos a soma nos documentos válidos, a soma entre os sorteados e o número de valores inválidos. O [verificador](../../tools/validation/census_contrasts.py) recusa registros faltantes, confere os tamanhos com o desenho amostral, refaz as médias da amostra e recompõe os contrastes exatos sem acesso aos textos. Com `--steps`, confere ainda se as somas por fonte das duas razões lexicais nas resenhas curtas coincidem com as obtidas no [percurso por etapa](ATRIBUICAO.md#como-conferir-o-percurso-no-censo). Nos contrastes com mais de um par de estratos, o peso de cada par é proporcional ao número de documentos dos dois lados somados e é aplicado igualmente aos dois lados.

```bash
V=tools/validation
D=reports/validation
python tests/census_contrasts.py
python "$V/census_contrasts.py" published "$D/short-texts.json" \
  "$D/census-support.json" "$D/census-contrasts.csv" \
  --steps "$D/short-stages.json" --direct "$D"
```

Para recalcular os agregados a partir dos textos, concluir primeiro o [censo das faixas curtas](IMPACTO.md#como-refazer-o-censo). Usar os mesmos caminhos absolutos e executáveis. `third` calcula as 145 colunas de `core` nos 141.255 textos entre 2.889 e 90.896 caracteres. `extra` calcula as 152 colunas de `full` nos 35.907 textos de três estratos da segunda faixa e confere as 145 colunas comuns com o censo anterior. Cada um dos 554 arquivos de origem passa novamente pela verificação do conteúdo.

```bash
V=tools/validation
X="$OUT/contrastes"
python "$V/extend_census.py" extract "$CAROLINA" "$X"
args=("$X" "$PAINEIS/ptbr.parquet" "$A_BIN" "$AM" "$CLI_LX" "$BM"
      "$(shasum -a 256 "$A_BIN" | cut -d' ' -f1)"
      "$(shasum -a 256 "$CLI_LX" | cut -d' ' -f1)")
python "$V/extend_census.py" run "${args[@]}" third
python "$V/extend_census.py" run "${args[@]}" extra
python "$V/census_contrasts.py" check "${args[@]}" "$OUT/curtos" "$W" \
  "$OUT/short-texts.json" "$OUT/census-support.json" "$OUT/census-contrasts.csv" \
  --steps "$OUT/short-stages.json"
```

A [reexecução da versão anterior](../../tools/validation/census_recovery.py) conserva os registros do lote interrompido. Para a mensagem exata `LX tree has no leaves`, a rotina começa com blocos de até 256 e divide os que falharem ao meio até isolar cada documento. Só usa `core` como último recurso no documento que falhou isoladamente. Na montagem separada, as sete colunas exclusivas de `full` e os três campos técnicos permanecem ausentes. A rotina confere a identidade das entradas, a ordem e os recibos de cada bloco. Qualquer outro erro interrompe o procedimento. Os [testes](../../tests/census_recovery.py) cobrem múltiplas falhas, alteração de registro e mensagens ambíguas.

Para a [consulta direta de sintaxe](../../tools/validation/census_syntax.py), `REDE` e `R` apontam para o ambiente do NILC-Metrix descrito no [protocolo](../../docs/CAROLINA.md). A opção `--reuse` é facultativa e recebe os recibos da [consulta anterior ao LX](LX.md#como-reproduzir-o-censo). O programa exige a mesma entrada, implementação, rede e grupo de métricas para aproveitar uma resposta.

```bash
python tests/census_recovery.py
args=("$PAINEIS/ptbr.parquet" "$X" "$OUT/census-support.json" "$R"
      "$OUT/contrastes-lx" "$OUT/census-lx.json" "$REDE")
python "$V/census_syntax.py" "${args[@]}" --reuse "$OUT/referencia-lx"
python "$V/census_syntax.py" "${args[@]}" --reuse "$OUT/referencia-lx" --check
```

Para repetir a seleção dirigida do Jornal da USP, o [programa](../../tools/validation/census_usp.py) separa os dois gêneros da segunda faixa, faz as consultas no contêiner local do NILC-Metrix e confere seis respostas por documento. A validação agregada com `--direct` requer também o [controle de hifens opcionais](LX.md#hífen-opcional-em-uma-linha-isolada). O código verifica a identidade da referência, o vínculo com os registros de origem, as somas por grupo e a conciliação das omissões. As contagens de igualdade em nível de documento só podem ser recalculadas com os textos.

```bash
args=("$PAINEIS/ptbr.parquet" "$X" "$OUT/census-support.json" "$R"
      "$OUT/contrastes-usp" "$OUT/census-usp.json" "$REDE")
python "$V/census_usp.py" "${args[@]}"
python "$V/census_usp.py" "${args[@]}" --check
```
