# Equivalência com o NILC-Metrix no Corpus Carolina

A é o [C++ anterior, 9982d77](https://github.com/galdutro13/NILC-CPP/tree/9982d77cf2c366c6fd95d9073779aee178b00011). B é a [candidata, 22a1704](https://github.com/galdutro13/NILC-CPP/tree/22a170475348d84d36b5819f07a0b7c60b4e4b46), com as mesmas saídas nos dois perfis após a [reexecução de 6a15be2](revalidate-6a15be2.json). R é o [NILC-Metrix corrigido, a0d1f26](https://github.com/galdutro13/nilcmetrix/tree/a0d1f264e12a2d1ae668ac39283bf40702597a84). A comparação exige igualdade do número publicado em cinco casas, sem arredondar novamente. Os controles numéricos intermediários e as recontagens independentes permanecem separados.

Em `full`, **163.093 de 182.286** comparações numéricas com o padrão de B coincidem. As 19.193 diferenças aparecem nas opções aprovadas para frequências, lemas e demonstrativos. Quando o C++ usa as mesmas opções de R no experimento de controle, coincidem **182.286 de 182.286**. Esse último resultado vale apenas para as células diretamente comparáveis. Ele não mostra que as escolhas de R sejam linguisticamente superiores.

## O que se recupera e o que se perde

A unidade é uma métrica de um documento. As colunas comuns entram em ambos os perfis. Cada linha usa as mesmas células válidas em A, B e R. As contagens são da amostra e as taxas estimadas usam os pesos proporcionais dos [120 estratos](../../docs/CAROLINA.md).

| Perfil | Células comparáveis | A = R | B = R | A = R ponderada | B = R ponderada | Saldo em p.p. (IC 95%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| core | 173.898 | 131.776 | 154.705 | 78,21% | 89,68% | 11,47 (11,05 a 11,89) |
| full | 182.286 | 137.575 | 163.093 | 77,92% | 90,16% | 12,24 (11,81 a 12,66) |

| Conjunto em `full` | Colunas | Pares | Ambas iguais a R | Só B igual | Só A igual | Nenhuma igual |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fora das três escolhas | 112 | 134.287 | 115.847 | 18.440 | 0 | 0 |
| Potencialmente dependentes | 40 | 47.999 | 19.528 | 9.278 | 2.200 | 16.993 |
| Total | 152 | 182.286 | 135.375 | 27.718 | 2.200 | 16.993 |

A divisão em 112 e 40 colunas foi definida pelas dependências do código, sem consultar as respostas de R. Nas 112, B concorda em 134.287 comparações. Entre todas as colunas, 2.200 células que antes coincidiam com R deixaram de coincidir. As perdas estão no grupo em que o desempate dos lemas alterou o cálculo. A [avaliação com anotação linguística](../../docs/LEMAS.md) complementa a comparação numérica. Em 616 desacordos persistentes o C++ manteve o valor anterior e em 16.377 mudou para outro valor ainda diferente de R.

## Três escolhas que alteram a comparação

Repetimos o cálculo com ordem binária no empate de lemas, menor ID nas frequências conflitantes e reconhecimento literal dos pares demonstrativos. Cada passo foi medido contra o anterior antes de confrontar o resultado com R. A unidade agora é a célula que efetivamente mudou na intervenção, independentemente da lista de dependências.

| Intervenção no controle | Documentos expostos | Células expostas | Com resposta de R | Controle igual a R |
| --- | ---: | ---: | ---: | ---: |
| #14, frequência | 221 | 351 | 351 | 351 |
| #15, lema | 790 | 18.646 | 18.645 | 18.645 |
| #19, pares | 195 | 195 | 195 | 195 |
| #15 e #19, juntas | 2 | 2 | 2 | 2 |
| União | 817 | 19.194 | 19.193 | 19.193 |
| Sem alteração no controle | 1.200 | 163.206 | 163.093 | 163.093 |

Os conjuntos por intervenção separam células, mas podem compartilhar documentos. As contagens de exposição vêm da comparação entre as opções finais de B e as de R. A [trajetória desde A](ATRIBUICAO.md) mede outro efeito. Por exemplo, na #15 a classe contextual participa da trajetória, enquanto a troca das 25 preferências pela ordem binária isola o desempate no controle. O valor de uma métrica pode concordar com R por coincidência em A mesmo se os procedimentos forem diferentes.

## Cobertura, falhas e sensibilidade

| Versão × R em `full` | Todos os campos comparáveis | Todas as 152 iguais | Alguma diferença conhecida | Ainda indeterminado |
| --- | ---: | ---: | ---: | ---: |
| A | 1.181 | 0 | 1.200 | 0 |
| B | 1.181 | 382 | 817 | 1 |
| Controle | 1.181 | 1.181 | 0 | 19 |

Cada documento com ao menos uma diferença observada já é um desacordo conhecido, ainda que faltem outros resultados. As últimas três colunas somam 1.200 em cada linha. No C++, 1.198 documentos tiveram todos os campos numéricos em `full`. A [#31](https://github.com/galdutro13/NILC-CPP/issues/31) trata as duas análises sintáticas incompletas. No primeiro documento, B contou 125 árvores e omitiu seis sentenças por capacidade, com máximo de 3.671 tokens. Em chamadas distintas, o adaptador de R recebeu 118 e 120 árvores não vazias das 131 esperadas. No segundo documento, com uma única sentença de 795 tokens, B omitiu a análise por capacidade e a JVM de R esgotou a memória do heap. A coincidência de indisponibilidade não implica que os analisadores tenham o mesmo limite ou que as contagens internas coincidam. As seis colunas dependentes da árvore em cada texto ficaram indisponíveis em B. R devolveu exceções nos mesmos 12 campos. Os valores parciais de A foram excluídos desses pares.

Além dessas 12 exceções, **102 células** de R ficaram sem resultado numérico direto. O [registro de cobertura](carolina/python/reference-gaps.csv) distingue chamadas sem resultado, interrupções e erros. Mantivemos os documentos íntegros. Nenhuma lacuna foi preenchida com uma previsão do C++.

As lacunas adicionais concentram-se no grupo de 24 textos de maior custo. A tabela distingue o padrão da candidata e o controle com as escolhas do Python. Em cada linha havia 1.200 resultados de B. As ausências em R correspondem ao que faltou para atingir 1.200 nessa linha.

| Métrica | R numérico | A = R | B = R | Controle = R | Sem valor de R |
| --- | ---: | ---: | ---: | ---: | ---: |
| `arg_ovl` | 1.199 | 1.149 | 1.199 | 1.199 | 1 |
| `stem_ovl` | 1.199 | 485 | 541 | 1.199 | 1 |
| `lsa_all_mean` | 1.184 | 1.111 | 1.184 | 1.184 | 16 |
| `lsa_all_std` | 1.184 | 750 | 1.184 | 1.184 | 16 |
| `lsa_givenness_mean` | 1.183 | 1.110 | 1.183 | 1.183 | 17 |
| `lsa_givenness_std` | 1.183 | 1.115 | 1.183 | 1.183 | 17 |
| `lsa_span_mean` | 1.183 | 1.123 | 1.183 | 1.183 | 17 |
| `lsa_span_std` | 1.183 | 1.134 | 1.183 | 1.183 | 17 |

Os [resultados por issue](carolina/issue-scopes.csv) distinguem o efeito de cada etapa e o conjunto de colunas potencialmente afetadas. Uma coluna pode estar em mais de um conjunto. A [descrição dos campos](../../docs/CAROLINA.md#conferir-as-colunas-associadas-a-cada-issue) explica a igualdade no conjunto numérico comum.

| Caracteres | Textos | Completos nas três versões | Cobertura de células | A = R | B = R |
| --- | ---: | ---: | ---: | ---: | ---: |
| Até 213 | 341 | 341 | 100,00% | 92,76% | 97,95% |
| 214 a 2.888 | 398 | 398 | 100,00% | 76,02% | 89,63% |
| 2.889 a 90.896 | 407 | 406 | >99,99% | 65,78% | 82,96% |
| Acima de 90.896 | 54 | 36 | 97,51% | 37,42% | 80,22% |

A cobertura e as duas taxas são ponderadas por documento dentro da faixa. As duas últimas colunas usam somente pares válidos. Os intervalos de confiança da primeira tabela vêm de 2.000 réplicas pareadas e refletem o desenho amostral. Não incorporam erros de anotação, dependência por obra ou ausência de resultados.

Se todas as comparações em falta entre células válidas de B fossem desacordos ou todas fossem acordos, a taxa ponderada B × R em `full` ficaria entre 90,135% e 90,160%. Com peso igual por gênero, os limites passam a 84,167% e 84,548%. Estes são limites de sensibilidade, distintos dos intervalos amostrais. A diferença entre as duas ponderações importa ao generalizar para gêneros raros.

## Comparação das distribuições

As médias abaixo usam a mesma seleção de pares válidos em A, B e R para cada métrica. O [impacto nativo](IMPACTO.md) usa todos os pares nativos disponíveis. Uma alteração da população comparável pode mudar a média mesmo quando a métrica coincide individualmente.

| Métrica | Textos | Média A | Média B | Média R | Dif. abs. média A × R | Dif. abs. média B × R |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `positive_words` | 1.200 | 0,40348 | 0,11023 | 0,11023 | 0,30311 | 0,00000 |
| `negative_words` | 1.200 | 0,21241 | 0,03399 | 0,03399 | 0,17970 | 0,00000 |
| `dalechall_adapted` | 1.200 | 10,21835 | 7,99119 | 7,99657 | 2,22178 | 0,00552 |
| `idade_aquisicao_mean` | 1.200 | 4,64373 | 4,63058 | 4,61341 | 0,04129 | 0,02350 |
| `oblique_pronouns_ratio` | 1.200 | 0,04793 | 0,10477 | 0,10477 | 0,06799 | 0,00000 |
| `demonstrative_pronoun_ratio` | 1.200 | 0,93811 | 0,98613 | 0,99941 | 0,08238 | 0,03503 |
| `lsa_all_std` | 1.184 | 0,09682 | 0,10420 | 0,10420 | 0,01675 | 0,00000 |

Uma média de diferenças exibida como 0,00000 pode resultar de uma mudança rara. Consulte as contagens exatas em [concordância](carolina/python/agreement.csv). Os [demais agregados](carolina/python/distributions.csv) incluem dispersão, quantis, frequência de zeros e mudanças na ordenação. Há tabelas separadas para [pares de documentos](carolina/python/ordering.csv), [decisões por texto](carolina/python/document-agreement.csv), [ganhos e perdas](carolina/python/transitions.csv), [domínios](carolina/python/reference-groups.csv) e [limites por ponderação](carolina/python/limits.csv).

A [recontagem lexical](lexical.json), a [sobreposição entre sentenças](../../docs/CAROLINA.md#sobreposição-com-entradas-do-próprio-nilc-metrix) e a [verificação de LSA](LSA.md) dão evidência adicional para os documentos longos. Essas verificações não entram nos totais de execução direta de R.
