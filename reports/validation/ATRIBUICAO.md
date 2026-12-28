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

- A #13 depende de um prefixo de operador incompleto com a etiqueta correspondente. O [controle dirigido](REVISAO.md) reproduziu o problema mesmo sem variação no painel.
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
