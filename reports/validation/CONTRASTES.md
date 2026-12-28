# Quando uma comparação entre grupos muda de direção

Nas cinco comparações com suporte comum, **26 de 760 diferenças entre médias mudaram de sinal** entre o C++ anterior (A) e o corrigido (B). As inversões atingiram 22 métricas. Em 22 dos 26 casos, B passou a ter o mesmo sinal do NILC-Metrix corrigido (R). Nos outros quatro, as preferências de lema da [#15](../../docs/LEMAS.md) explicam a diferença em relação a R.

**Não há evidência de 26 inversões na população.** Das 26 observadas na amostra, 13 tinham intervalos de 95% tanto em A quanto em B. Em todas as 13 pelo menos um desses intervalos incluía zero. Nas demais, o tamanho efetivo ou a variação observada não sustentavam intervalos para ambos os lados. A tabela é descritiva e as 760 comparações compartilham textos e métricas.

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

## Cobertura dos contrastes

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

## Como verificar

- [Médias e intervalos](carolina/group-means.csv) usam os cinco contrastes definidos na [análise de impacto](IMPACTO.md). Não houve lacuna ou falha nos grupos comparados, mesmo em R. Os intervalos de cada versão usam os valores por documento. Para `ba`, `br` e `ar` usam as diferenças B−A, B−R e A−R dentro do mesmo documento. Em todos os casos, `diff` equivale a `right` menos `left`. Para `ba` isso mede quanto o contraste se deslocou após as correções.
- [Contribuições por issue](carolina/group-contributions.csv) registram toda etapa que altera ao menos uma célula nos grupos, inclusive quando suas mudanças se compensam. A soma das contribuições recuperou exatamente o deslocamento de cada um dos 760 contrastes a partir das frações originais. Um texto pode participar em várias etapas.
- O [programa](../../tools/validation/group_means.py) dá a cada bloco comparável peso proporcional ao número combinado de documentos no universo, igual nos dois lados. Os valores publicados em cinco casas são convertidos a inteiros e as médias são frações exatas. Assim, erros de soma em ponto flutuante não criam inversões. A variância usa os estratos de amostragem e a correção para população finita. Como os grupos comparados pertencem a estratos disjuntos, suas variâncias são somadas. Exigimos tamanho efetivo de pelo menos 30 e erro padrão positivo em cada lado para publicar um intervalo. Os limites são exploratórios, sem ajuste para comparações múltiplas.
- As [provas com populações pequenas](../../tests/survey.py) cobrem um empate exato, uma inversão de 0,0000025 para −0,0000025, movimentos sucessivos, ausência dentro do suporte e a variância pareada conhecida. Uma segunda conta, por frações diretamente da matriz privada, reproduziu as 4.560 estimativas, os 3.680 limites disponíveis e todas as 760 somas por intervenção. A [reprodução](../../docs/CAROLINA.md) parte dos mesmos textos, estratos, resultados e versões congeladas.
