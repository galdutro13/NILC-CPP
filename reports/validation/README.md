# Revisão científica e experimental do NILC-CPP

**Recomendamos recalcular o corpus antes de combinar resultados de revisões diferentes.** O [censo do Carolina](CENSO.md) identificou pelo menos uma mudança em 436.738 dos 436.992 documentos brasileiros em `core` e em 436.740 em `full`. Só 252 mantiveram todos os resultados. Na amostra de 1.200, os dois perfis mudaram em todos os textos. Conserve junto aos resultados a revisão, o perfil, a versão dos recursos e os estados de falha. Para executar no Mac, siga o [guia de Apple Silicon](../../docs/MACOS.md) e gere um índice próprio para os modelos novos.

## Diagnóstico e correção

A [matriz das 33 issues](REVISAO.md) relaciona severidade, issue e commit do NILC-Metrix, evidência de reprodução, teste e commits de correção. Confirmamos defeitos em 32 registros e implementamos as correções aprovadas. Na #17 identificamos uma regressão adicional compartilhada com o Python. Na abertura, 21 issues foram classificadas como de severidade alta, 11 média e uma baixa. A [#14](https://github.com/galdutro13/NILC-CPP/issues/14) foi parcialmente refutada. Há 36 chaves de frequência com conflitos. O fluxo oficial do C++ já escolhia a linha de maior ID. Formalizamos a escolha sem mudar os valores. A frequência linguisticamente correta de cada chave não decorre do ID. Não encontramos duplicatas integrais. As #32 e #33 protegem a integridade das execuções e dos artefatos. As demais 31 questões foram avaliadas também quanto ao efeito sobre os escores.

| Referência | Papel na comparação |
| --- | --- |
| [A, 9982d77](https://github.com/galdutro13/NILC-CPP/tree/9982d77cf2c366c6fd95d9073779aee178b00011) | NILC-CPP anterior e [recursos originais](models-A.sha256) |
| [B, 22a1704](https://github.com/galdutro13/NILC-CPP/tree/22a170475348d84d36b5819f07a0b7c60b4e4b46) | Integração dos 33 registros com [recursos corrigidos](models-B.sha256) e resultados por etapa |
| [96b2be6](https://github.com/galdutro13/NILC-CPP/tree/96b2be6bb7e4dba94a945152cf5938bf66cfe719) | Motor com as verificações adicionais de fronteiras de publicação e compilação |
| [6aff89b](https://github.com/galdutro13/NILC-CPP/tree/6aff89b1a5511c6986b7dd728c353f0b1b250914) | Primeira campanha completa de desempenho após otimizar LSA, KenLM e índice |
| [ccebc8b](https://github.com/galdutro13/NILC-CPP/tree/ccebc8bde6175b71f1147f861be804eab9db1765) | Ajuste da classe geral de espaços para U+180E |
| [6a15be2](https://github.com/galdutro13/NILC-CPP/tree/6a15be29ca78c7ed45408cf3d10ab47f9cb7164a) | Motor final com a separação adicional restrita ao LX e nova campanha de desempenho |
| [R, a0d1f26](https://github.com/galdutro13/nilcmetrix/tree/a0d1f264e12a2d1ae668ac39283bf40702597a84) | NILC-Metrix corrigido como referência de comparação, com primazia da definição científica |

Os [controles dirigidos](../../docs/CONTROLES.md) revelaram dois erros residuais em B nas fronteiras decimais. O primeiro afetava mínimos e máximos de proporções por sentença nas #5 e #6. O segundo atingia a publicação de médias e desvios psicolinguísticos da #7. A [reexecução intermediária](revalidate-f1c08b9.json) e a [do motor 96b2be6](revalidate-96b2be6.json) preservaram cada uma as 356.400 saídas de B e os 3.600 diagnósticos de sintaxe do Carolina. Os seis Parquets permaneceram idênticos byte a byte. O [motor otimizado](revalidate-6aff89b.json), a [revisão de U+180E](revalidate-ccebc8b.json) e o [motor final](revalidate-6a15be2.json) também reproduziram os seis arquivos. A [biblioteca nativa](api-sample-6a15be2.json) confirmou as 356.400 posições em ordem inversa, inclusive os estados de ausência.

Nos [testes de separadores](SEPARADORES.md), a versão anterior apresentou 67 divergências em 1.460 comparações com R. Após tratar a pontuação ainda restavam 22. O tratamento global aprovado para U+180E eliminou todas. O caractere não apareceu em nenhum dos 436.992 corpos elegíveis. Na construção de árvores, o LX separa U+180E, U+200B e U+2060 uma segunda vez. A [correção restrita ao LX](LX.md) eliminou as 40 divergências que restavam nas 1.520 comparações em dez exemplos com U+180E. As duas mudanças preservaram os resultados da amostra principal.

Nos 30 exemplos com uma das três marcas, o teste das 152 colunas passou de 4.440 para [4.560 acertos em 4.560](lx-direct-6a15be2.json), incluindo os dez exemplos anteriores.

O [censo complementar](LX.md#avaliação-dos-documentos-expostos-no-carolina) encontrou 471 documentos com as marcas. Só o ajuste na entrada do LX alterou 289, ou 0,0661% da população elegível. Foram 851 mudanças numéricas e 48 valores que passaram a indicar análise incompleta. A incidência em legendas foi de 0,4162% e em notícias, 0,0893%. Mesmo a retirada de marcas apenas nas bordas alterou escores em 191 documentos. Em um painel dirigido, o padrão corrigido reproduziu as 138 saídas numéricas do Python, contra 96 na revisão imediatamente anterior. Essa verificação é separada da avaliação amostral.

## Impacto na interpretação

A [amostra estratificada](../../docs/CAROLINA.md) representa 436.992 documentos marcados como `pt-BR` no Carolina v2.0.1. As estimativas usam os pesos de expansão do sorteio. O resultado de 100% na amostra não garante que qualquer texto mude. Também não representa todas as variedades, fontes e gêneros do português brasileiro.

| Perfil | Mudanças observadas | Média ponderada de colunas alteradas por documento | IC 95% |
| --- | ---: | ---: | ---: |
| `core` | 43.780 / 174.000 | 33,12 | 32,62 a 33,63 |
| `full` | 46.381 / 182.400 | 35,09 | 34,56 a 35,62 |

Em `full` houve 46.369 alterações numéricas e 12 mudanças de estado. Duas análises incompletas passaram a sinalizar falha nas seis métricas de constituintes afetadas em cada texto. As outras métricas desses documentos continuaram disponíveis. Só `subtitles` permaneceu sem mudança em toda a amostra. Os perfis compartilham 145 colunas.

Na [amostra ponderada](IMPACTO.md), a média de colunas alteradas de `full` foi de 13,35 por texto de até 213 caracteres e 95,40 acima de 90.896. Por gênero, foram 14,58 em resenhas de produtos, 43,27 em notícias, 55,16 em legendas e 57,45 em acórdãos. Gênero, extensão e fonte variam em conjunto. Um documento longo oferece mais oportunidades de encontrar ao menos uma construção afetada.

O [censo de 135 métricas](CENSO.md) encontrou **436.738 documentos com mudanças em 436.992**. Foram 14.334.263 diferenças em 58.993.920 comparações. A média foi de 32,80 colunas por texto, contra 32,51 estimadas para as mesmas métricas. O 1% de textos mais longos respondeu por 87,53% do acréscimo líquido de palavras. Nessa última faixa usamos compilações de controle sem LSA, conferidas em 324.000 posições da amostra. As médias completas dos dois perfis continuam sendo estimativas amostrais.

Nessas 135 colunas, a média de mudanças por documento foi de 11,75 na Olist, 14,69 na B2W, 40,88 na Folha e UOL e 51,88 no STF. Na população inteira, 134 métricas tiveram alguma mudança, 81 mudaram de mediana e 63 de percentil 95. A proporção de textos com mudança em `oblique_pronouns_ratio` cresceu de 5,18% na faixa mais curta a 99,95% na mais longa.

O [teste de seleção por escore](SELECAO.md) mostra que, mesmo escolhendo os empates da forma mais favorável à continuidade, pelo menos 12.459 dos 21.849 textos com maior `positive_words` seriam substituídos. Em `words` seriam quatro.

Todos os 254 textos sem mudança nas 135 colunas estavam na primeira faixa. [R confirmou](IMPACTO.md#até-onde-vale-a-taxa-de-100-da-amostra) os 36.830 resultados de `core` nesses textos. Dois tiveram mudanças em `full` e R confirmou os sete valores novos. Nos demais 252, nenhuma das 152 colunas mudou.

Nos [mesmos grupos da análise de contrastes](CONTRASTES.md#comparação-com-os-grupos-completos-do-carolina), **sete das 26 inversões da amostra se repetiram e apareceram outras 16**. Havia valores válidos para todo o grupo em 733 de 760 comparações. As outras 27 ficaram separadas por cobertura ou perda de resultados sintáticos. R reproduziu os 95.688 valores finais das seis métricas consultadas em 15.948 textos de rádio e seção do Jornal da USP, incluindo as duas inversões encontradas só no censo desse contraste.

- A [análise das distribuições](IMPACTO.md) mostra a média ponderada de `positive_words` caindo de 0,40348 para 0,11023 e a de `negative_words` de 0,21241 para 0,03399. Em Dale–Chall a média passou de 10,21835 para 7,99119. As três métricas inverteram a ordem de 29,35%, 24,99% e 11,89% dos pares estimados, respectivamente.
- Na amostra, a [comparação de grupos](CONTRASTES.md) encontrou inversões de sinal em 26 dos 760 contrastes observados. Nas resenhas curtas, a diferença Olist menos B2W em `positive_words` passou de −0,11488 a +0,01335. O intervalo corrigido inclui zero. Nas 140.652 resenhas curtas das duas fontes, a diferença passou de −0,09115 a −0,01908. A inversão ficou restrita à amostra. As diferenças marginais entre gêneros também refletem composição por fonte e comprimento.
- A [reconstituição por issue](ATRIBUICAO.md) mostrou que, entre as 46.381 diferenças finais, 38.002 células mudaram uma vez e 8.379 mudaram mais de uma vez. Outras 43 voltaram ao valor inicial. Somar os impactos por issue contaria algumas células várias vezes.
- Na [#13](ATRIBUICAO.md#operadores-incompletos-no-fim-da-sentença), as 15 expressões incompletas falharam no controle com classe gramatical fixada e passaram após o ajuste. Em 1.806.935 sentenças candidatas no corpus completo, nenhuma recebeu todas as etiquetas necessárias para acionar o erro.

## Comparação com o NILC-Metrix

Em `full`, A reproduziu 137.575 e o padrão corrigido reproduziu **163.099 dos 182.292 valores numéricos** observados nas três versões. Com os pesos da população, a concordância passou de 77,92% para 90,16%. Houve 27.724 ganhos e 2.200 perdas de concordância. Essas perdas ocorreram na escolha de lemas.

| Origem das 19.193 diferenças com R | Células |
| --- | ---: |
| Preferências entre lemas da mesma classe, #15 | 18.645 |
| Desempate de frequências, #14 | 351 |
| Filtro de pares demonstrativos, #19 | 195 |
| Interação entre #15 e #19 | 2 |

Nas 112 colunas que independem dessas escolhas, o resultado corrigido coincidiu nas 134.293 posições comparáveis. No controle que aplica as três regras de R ao C++, a concordância chegou a **182.292 de 182.292**. Esse controle isola as diferenças entre as definições operacionais. O produto conserva as escolhas aprovadas. Comparamos o que cada programa publica a cinco casas decimais, sem margem adicional.

Das 182.400 posições possíveis, 12 ficaram sem comparação por exceção do analisador sintático de R e 96 pela falta de resposta direta em cálculos de custo quadrático. As 96 posições têm conferência independente, 94 em [LSA](LSA.md) e duas em [sobreposição de argumentos e radicais](../../docs/CAROLINA.md#sobreposição-com-entradas-do-próprio-nilc-metrix). Elas continuam fora da taxa de concordância direta. Os 1.200 textos contribuíram para as comparações A/B.

O [estudo de equivalência](PYTHON.md) preserva as discordâncias brutas e os casos sem comparação. Nos [12 controles oficiais](../../docs/CONTROLES.md), a configuração padrão de B reproduziu 1.577 de 1.824 valores de R. Das 247 diferenças, 243 se devem ao desempate de lemas e quatro à regra de frequência. O controle com as mesmas escolhas reproduziu os 1.824 valores.

## Decisões linguísticas e limites

- **Lemas.** A [#15](../../docs/LEMAS.md) preserva a classe contextual e usa as 25 preferências aprendidas, com ordem binária nos empates e casos inéditos. O ganho em relação à ordem binária nos empates avaliáveis do teste jornalístico foi de 131 para 381 acertos em 436. Permanecem perdas em formas como “foi” e “foram” com sentido de ir.
- **Oblíquos.** A [#17](../../docs/PRONOMES.md) mantém o padrão de R, inclusive “se”. No teste do Porttinari, com as etiquetas automáticas, a precisão passou de 0,916 para 0,912, a revocação de 0,592 para 0,633 e o F1 de 0,719 para 0,747. A mesóclise, o filtro de sujeito de infinitivo e a combinação foram avaliados separadamente. No Carolina alteraram a razão em 48, 25 e 61 documentos, respectivamente. Isso mede exposição à mudança. A [precisão, revocação e F1 por domínio](DOMINIOS.md) e a [sensibilidade aos expletivos](EXPLETIVOS.md) não sustentam incorporar as extensões por padrão em nenhum dos projetos.
  No [painel de quatro bases](../../docs/PRONOMES.md#validação-externa-das-variantes-de-oblíquos), o filtro de sujeito eliminou um falso positivo no PetroGold (F1 de 0,72081 a 0,72265). Na avaliação adicional, a mesóclise recuperou um objeto no PortJur e um em Alienista. As respectivas variações de F1 foram de +0,00262 e +0,00159. Nos três casos a combinação teve o mesmo resultado que a extensão individual que atuou. No Porttinari as três variantes empataram com o padrão em precisão, revocação e F1.
- **Regressão observada na #17.** Em “Ana considera-a boa.”, os dois motores atuais perdem o pronome ligado quando a forma recebe etiqueta pronominal. O valor esperado é 1 e o observado é zero. O [teste da ênclise](../../docs/PRONOMES.md#ênclise-com-etiqueta-pronominal) isolou a mudança em 3f9a9b5. Encontramos a mesma condição em um documento do Carolina e uma ocorrência fora do alinhamento estrito dos painéis anotados. A regra de compatibilidade permanece ativa. Uma mudança no reconhecimento requer decisão metodológica.
- **Demonstrativos.** A [#18 e a #19](../../docs/PRONOMES.md) conservam “aquilo” e “naquilo” no masculino singular por compatibilidade, uma limitação da heurística. Aceitar ambos os gêneros depende de validação com correferência anotada e de aprovação metodológica. O filtro aprovado exclui artigo com “mesmo” ou “próprio” imediatamente antes de `N` ou `NPROP`. Em 298 pares com função identificável nas cinco partições externas, o F1 passou de 0,237 para 0,874. Para os outros 59 pares, o [teste de sensibilidade](../../docs/PRONOMES.md#sensibilidade-aos-59-pares-de-função-indeterminada) examinou todas as atribuições binárias. Com os 357 pares, o ganho de F1 foi de pelo menos 0,310 e a perda de revocação de pelo menos 0,021 em valor arredondado.
- **Controles independentes.** A [recontagem lexical](lexical.json), a [coesão](cohesion.json) e a [LSA](LSA.md) cobriram, respectivamente, 60.000, 8.400 e 9.600 resultados. Algumas métricas e insumos se sobrepõem. Esses cálculos verificam a implementação condicionada aos recursos e às anotações disponíveis. A [enumeração independente](ENUMERACAO.md) dos 16.752.832.683 pares de sentenças reproduziu as 2.400 médias e desvios globais. O [estudo entre plataformas](EMULACAO.md) isolou diferenças em quatro posições da projeção LSA na versão anterior.

## Desempenho e ambientes

No Apple M5, a [comparação do motor final com 9982d77](DESEMPENHO.md#motor-final) encontrou ganho de vazão em 38 das 40 configurações principais e redução do pico de memória nas 40. As duas comparações de vazão inicialmente inconclusivas mostraram ganho nas repetições. Na repetição da API `full` em uma thread, o intervalo do pico de memória ainda inclui aumento de 2,88%. Os 670 pares do motor final não demonstraram regressão. Algumas condições permanecem inconclusivas.

| CLI com dez threads | Vazão anterior → final, em documentos/s | Variação da vazão [IC 95%] | Variação do pico de RSS | Aceleração do motor final de uma para dez threads |
| --- | ---: | ---: | ---: | ---: |
| `core`, 320 textos | 110,57 → 167,99 | +51,56% [+50,42 a +52,32] | −37,58% | 1,55× |
| `full`, 320 textos | 16,45 → 18,98 | +15,34% [+12,01 a +21,73] | −4,42% | 2,73× |
| `core`, 40 textos longos | 66,26 → 100,46 | +52,21% [+49,03 a +55,59] | −43,97% | 2,35× |
| `full`, 40 textos longos | 15,70 → 19,82 | +26,29% [+23,87 a +27,68] | −22,37% | 3,61× |

As medições da CLI incluem leitura, inicialização e escrita e as da API medem a biblioteca carregada. A variação é a mediana das razões pareadas. As [tabelas com todas as condições](performance/REVALIDACAO.md) separam séries originais e repetições. As três condições de sensibilidade da API `full` com quatro threads continuaram inconclusivas em vazão nas [duas séries de confirmação](DESEMPENHO.md#condições-que-exigiram-repetição). Sem índice, com os recursos de cada versão, a vazão variou **−5,94% [−11,63 a +6,78]** e **−3,49% [−9,28 a +6,72]**. Há risco de perda nessa configuração. O pico de memória caiu nas seis repetições.

Na [comparação funcional](PLATAFORMAS.md#os-1200-textos-da-amostra-no-linux), o Mac, o Linux ARM64 virtualizado com BLAS ordenada e o Linux x86-64 emulado produziram os mesmos seis arquivos Parquet dos 1.200 textos. Foram 356.400 posições e 3.600 campos de diagnóstico conferidos por ambiente Linux. O desempenho em x86-64 nativo e em placas NVIDIA ainda requer medição no hardware correspondente.

A [validação por plataforma](PLATAFORMAS.md) discrimina CPU nativa, virtualização, emulação de instruções e compilação CUDA. A compilação e as verificações aritméticas isoladas não medem aceleração em GPU. O [protocolo pareado](../../docs/BENCHMARK_CORRECOES.md) permite repetir as medições em hardware compatível.

## Reprodução

O [roteiro do estudo](../../docs/CAROLINA.md) descreve o sorteio, as execuções e os recibos. O [guia de controles](../../docs/CONTROLES.md) descreve as regressões dirigidas, a reexportação de modelos e os casos decimais. Para conferir os principais resultados publicados sem os textos, execute na raiz do repositório com as dependências de validação.

```bash
python3 tools/validation/check_carolina.py --with-reference
python3 tools/validation/check_oblique_bounds.py reports/validation/expletivos.csv
python3 tools/validation/check_supplement.py --published \
  reports/validation/lsa-supplement.json reports/validation/carolina/python/agreement.csv
python3 tools/validation/short_texts.py published reports/validation/short-texts.json --controls reports/validation/short-stable.json reports/validation/short-syntax.json
python3 tools/validation/short_reference.py published reports/validation/short-texts.json reports/validation/short-reference.json
python3 tools/validation/short_stages.py published reports/validation/short-texts.json reports/validation/short-stages.json
python3 tools/validation/short_factors.py published reports/validation/short-texts.json reports/validation/short-stages.json reports/validation/short-factors.json
python3 tools/validation/census_contrasts.py published reports/validation/short-texts.json reports/validation/census-support.json reports/validation/census-contrasts.csv --steps reports/validation/short-stages.json --direct reports/validation
python3 tools/validation/tail_columns.py published reports/validation/tail-columns.json
python3 tools/validation/census_incidence.py reports/validation/short-texts.json reports/validation/census-support.json reports/validation/tail-columns.json reports/validation/census-incidence.csv --check
python3 tools/validation/census_moments.py published reports/validation
python3 tools/validation/prefix_history.py published reports/validation/operator-prefix.json
python3 tools/validation/census_ranks.py published reports/validation
for serie in blocos confirmacao-a confirmacao-b confirmacao-c confirmacao-lx-a confirmacao-lx-b diagnostico leitor pares piloto principal replica revalidacao-principal revalidacao-replica revalidacao-sensibilidade sensibilidade trigramas; do
  python3 tools/validation/check_performance.py "reports/validation/performance/$serie"
done
python3 tools/validation/check_campaigns.py reports/validation/performance
```
