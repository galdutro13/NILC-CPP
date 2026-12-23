# NILC-CPP — relatório de validação

## Resultado e escopo

O perfil full implementa as 152 métricas locais de no_palavras_metrics. O perfil core cobre 145 delas. As 48 métricas que exigem PALAVRAS estão identificadas no [catálogo](catalog.csv) e ficam fora do escopo executável desta campanha. A referência é a revisão 5416e430747530e0054a45259329a306d37c8b69 do NILC-Metrix com os recursos locais da PoC. O processamento de produção é nativo. O conversor e a referência utilizam ferramentas externas.

**A equivalência integral ainda não está demonstrada.** Em reserve, 146 métricas coincidiram em todos os documentos comparáveis. As outras seis dependem do LX-Parser. Em uma máquina, o perfil full levou 134,07 s na mediana de três execuções de 5.000 documentos com 28 threads. A taxa de 37,29 documentos/s projeta cerca de 310 dias por bilhão. A amostra foi usada para diagnóstico e correção, portanto os números de equivalência nessa partição são de regressão.

## Critérios e resultados por métrica

A comparação alinha os IDs, exige o mesmo conjunto de colunas e compara os números após o arredondamento original de cinco casas. Não há margem numérica adicional. Casos em que o código Python usa NumPy exigem arredondamento diferente da conversão decimal de Python. A comparação distingue NaN, zero, erro da referência e nulo. O erro relativo interno da reconstrução PCFG serve para escolher ramos da árvore e não constitui tolerância do teste de saída.

| Conjunto | Documentos | Resultado |
|---|---:|---|
| [Oficiais](release-official.csv) | 12 | 1.824 de 1.824 pares iguais |
| [Unicode e frações](release-unicode.csv) | 12 | 1.824 de 1.824 pares iguais |
| [Casos de borda](release-edge.csv) | 208 | 206 documentos iguais e duas exceções da referência |
| [Reserve full](release-full.csv) | 5.000 | 4.977 iguais, 22 com diferenças e um ValueError da referência |
| [Reserve core](release-core.csv) | 5.000 | 724.979 números iguais, sete NaN coincidentes e 14 ValueError isolados com nulo nativo |

Em full, 759.745 de 759.848 pares comparáveis coincidiram, ou 99,9864%. A concordância integral por documento foi de 99,56% entre os comparáveis. Os 152 campos do documento com exceção não entram nesses denominadores. A chamada isolada de core permitiu identificar 14 falhas de extremo de distribuição vazia em um documento. Esse mapeamento de exceção para nulo é uma convenção de representação.

| Métrica full | Divergências em 4.999 documentos | Maior diferença absoluta |
|---|---:|---:|
| frazier | 22 | 8,42857 |
| yngve | 22 | 3,71305 |
| mean_noun_phrase | 22 | 5,04642 |
| std_noun_phrase | 22 | 55,63093 |
| max_noun_phrase | 14 | 440 |
| min_noun_phrase | 1 | 1 |

## Diagnóstico das diferenças

Nos 22 documentos divergentes houve omissão ou interrupção de árvores na referência. As [repetições da JVM](lx-replay.txt) mostram 17 casos com OutOfMemoryError e cinco com menos árvores mesmo com código de retorno zero. A tabela inclui também um controle sem divergência. Em um caso de 427 sentenças a JVM devolveu 216 e 185 árvores em duas tentativas. O teste de [limites sintéticos](limits.txt) mostrou que o comprimento sozinho não determina a falha.

No [controle suplementar](heap-control.txt), alterando apenas o limite de heap do comando Java de 500 para 2.048 MiB, todas as seis métricas passaram em 20 dos 22 documentos. Nos outros dois a JVM com mais memória entregou mais árvores que o nativo. O controle não altera a referência usada para aprovação. Não se deve atribuir as divergências a ruído de ponto flutuante.

A [auditoria](full5000-audit.csv) registrou 25 sentenças omitidas por excederem a capacidade nativa em 17 documentos. Três dos 17 aparecem também entre os 22 divergentes. Recomenda-se usar --audit 1 e tratar separadamente documentos com omissões. O maior comprimento PTB foi 4.279 tokens. A capacidade atual é de 699 tokens mais o marcador de fronteira. O analisador usa somente a gramática PCFG quando o comprimento com fronteira supera 190. NILC_STRICT_LX=1 falha se a capacidade máxima for ultrapassada. A equivalência fora do domínio testado permanece em aberto.

## Desempenho medido

Máquina com AMD Ryzen Threadripper PRO 7975WX e quatro RTX 4000 Ada. CPU limitada aos processadores lógicos 2–29 nos ensaios e 0–1 para o banco da referência. O processamento cobre leitura, inicialização de modelos, extração, escrita e encerramento do processo. Cada execução nativa lê e grava Parquet local. A referência usa um adaptador para entrada e saída JSON e um contêiner com o ambiente original. Os 5.000 documentos de reserve somam 455.195 sentenças e 4.138.159 palavras segundo o nativo. Mediana de 378,5 palavras, percentil 99 de 7.486,13 e máximo de 38.762. Não houve truncamento dos documentos de entrada.

| Perfil e execução | Documentos | Tempo externo em s | Documentos/s | Pico de memória em GiB |
|---|---:|---:|---:|---:|
| Original full, 12 processos | 5.000 | 12.305 | 0,406 | 14,08 no grupo de controle |
| Full, 12 threads | 5.000 | 204,50 | 24,45 | 6,79 RSS |
| Full, 16 threads | 5.000 | 167,39 | 29,87 | 7,77 RSS |
| Full, 28 threads | 5.000 | 134,07 | 37,29 | 8,93 RSS |
| Core, 28 threads | 5.000 | 10,03 | 498,50 | 3,53 RSS |

As linhas nativas usam a mediana do tempo e o maior RSS entre três execuções. O grupo de controle da [referência](reference-full.json) inclui JVMs e exclui o banco externo. RSS do processo nativo e memória do grupo têm definições distintas. A execução longa do original teve concorrência com a fase de desenvolvimento. As razões observadas de 60,17 vezes com 12 threads e 91,78 vezes com 28 incorporam concorrência, inicialização e serialização. Não representam um ganho isolado da linguagem. O ensaio core original por métricas isoladas levou 1.089,87 s com 15 processos. Seu protocolo difere da chamada integral full.

No [ensaio pareado](reference-paired.json) sem a outra implementação em execução, o mesmo prefixo aleatório fixo de 256 documentos levou 1.270 s em um ensaio com 12 processos originais, contra mediana de 14,49 s em três execuções nativas com 12 threads. A razão de 87,65 vezes é sensível ao documento mais lento. As 256 saídas originais se repetiram integralmente. Na [curva de escala](scaling.csv) o full de 256 documentos atinge a melhor mediana em 16 threads. Para 5.000, o melhor resultado medido foi com 28. Os ensaios não incluem distribuição entre máquinas.

Os [18 ensaios de leitura e lotes](io5k.csv) fundamentaram o padrão de 2.048 documentos e leitura síncrona. As 48 execuções de escala estão em [core](scaleCore.csv), [full curto](scaleFull.csv) e [full longo](longFull.csv). A ordem das configurações foi pseudoaleatória dentro de cada rodada. Os pontos adicionais de 12 threads no teste curto e 16 no longo foram executados depois. O programa verificou igualdade das saídas nativas e ordem dos documentos entre configurações.

## Gargalos e projeção

Na execução mediana de 28 threads, o LX acumulou 2.846 segundos dos trabalhadores, cerca de 94% do total instrumentado. O NLPNet acumulou 29,14 segundos. Esses intervalos simultâneos não são tempo de parede. O gráfico sintático e a fila de busca dominam o custo, principalmente em sentenças longas. Acelerar apenas o NLPNet tem alcance limitado no perfil full.

A projeção divide um bilhão pela taxa observada, repetindo a mesma distribuição de tamanhos, armazenamento local e custo de inicialização a cada 5.000 documentos. O perfil full com 28 threads levaria 310,35 dias, com faixa de 309,70 a 317,29 dias entre a melhor e a pior execução. O core levaria cerca de 23,22 dias e exclui sete métricas. Não houve ensaio de um bilhão. As projeções não incorporam falhas, movimentação remota, variações de corpus, recálculos ou escala distribuída. Corresponder à vazão projetada não elimina a ressalva de equivalência.

## Rastreabilidade

Os [hashes dos conjuntos](folds.txt), [recursos](models.sha256), [decisões](../docs/DECISOES.md), [diário](progress.tsv), [tempos brutos](benchmarks.txt) e [marcos anteriores](HISTORICO.md) permitem refazer os ensaios. O hash do executável consta das tabelas de escala e do protocolo de validação independente. Os conjuntos privados de textos, diferenças individuais e contadores de execução ficam no scratch. O registro de protótipos anteriores não representa desempenho da versão final.
