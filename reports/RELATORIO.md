# NILC-CPP — relatório de validação

## Resultado e escopo

**Resultado consolidado.** A versão final coincidiu integralmente em 9.948 de 9.998 documentos comparáveis nas reexecuções. Duas chamadas originais falharam. Os resultados cegos, medidos antes das correções, estão na seção de validação independente. A aceleração CUDA não aumentou a vazão do perfil completo.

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

## Validação independente e reexecução final

Antes de selecionar holdout, congelamos o binário SHA-256 `90908341c7732bef5512ce9315bf6dcd214f3f787054e22d118ea3615a5b3b9e`. Usamos mais 5.000 documentos da mesma população, com alocação proporcional por estrato. A seleção excluiu os IDs e hashes da PoC e usou textos distintos dos demais conjuntos. Os resultados da [primeira execução](holdout.csv) medem a generalização do binário congelado. A [referência](reference-holdout.json) levou 11.019 s. A extração nativa com 28 threads e auditoria levou 107,28 s em uma execução, com 20 sentenças omitidas em 19 documentos. Não misturamos essa medição com as repetições de reserve.

| Comparação full | Iguais em todas as métricas | Divergentes | Falha da referência | Campos divergentes |
|---|---:|---:|---:|---:|
| Holdout cego | 4.970 | 29 | 1 | 77 |
| [Holdout após correção](final-holdout.csv) | 4.971 | 28 | 1 | 74 |
| [Reserve após correção](final-reserve.csv) | 4.977 | 22 | 1 | 103 |
| Conjunto das duas reexecuções | 9.948 | 50 | 2 | 177 |

Os dois conjuntos de regressão somam 1.519.696 pares comparáveis, com 1.519.518 valores numéricos iguais, um NaN coincidente e 177 diferenças. Total de 145 métricas sem diferenças em nenhum documento comparável. As exceções completas não foram convertidas em igualdades.

* **Hiperonímia verbal.** A consulta original escolhe o primeiro lema, sem ordenação. As 16 divergências se concentraram nos 36 primeiros documentos. Uma repetição em banco recém-restaurado reproduziu os 16 casos. Depois da manutenção automática eles coincidiram com o nativo. Após VACUUM ANALYZE, a execução isolada de hypernyms_verbs nos 5.000 textos coincidiu integralmente. O [controle](lex-control.txt) registra conjunto, tamanho, diferenças do controle para o nativo e diferenças para a primeira execução comparável. A preparação do banco agora antecipa a manutenção. O controle não substitui os valores observados inicialmente nem garante ordenação em outras instalações.
* **Folha vazia.** A remoção de um hífen invisível pode deixar um nó vazio. O NLTK conta o pai quando a subárvore resultante tem altura dois. A correção eliminou três diferenças em um documento e tem um teste de regressão próprio.
* **Constituintes.** O [controle de heap em holdout](heap-holdout.txt) comparou a versão congelada nos 13 casos sintáticos. Dez coincidiram após ampliar a memória da JVM. Restaram o caso da folha vazia e dois em que a referência ampliada gerou mais árvores que o nativo. A [auditoria independente](holdout-audit.csv) mostra os estratos de comprimento. O limite estendido de 730 posições reduziu as omissões de 45 para 38 sentenças no total, mas piorou a concordância integral em um documento no saldo das duas amostras. Mantivemos 700 por padrão. Ver [reserve com extensão](candidate-reserve.csv) e [holdout com extensão](candidate-holdout.csv).

## CUDA e escolha do dispositivo

Os kernels aceleram as camadas densas do NLPNet. O restante, inclusive LX, Malt, Viterbi e E/S, permanece na CPU. Em reserve, cada combinação de perfil e quantidade de placas teve três execuções aprovadas. Todas reproduziram a saída nativa em CPU, inclusive ordem, nulos e NaN. Duas tentativas interrompidas por ocupação externa foram excluídas. Os [tempos de GPU](gpu.csv) e [controles CPU](concurrent.txt) foram coletados durante a campanha da referência em holdout. Os controles vieram depois dos ensaios CUDA. A concorrência e a ordem limitam a interpretação de pequenas diferenças.

| Perfil | Threads | CPU | 1 GPU | 2 GPUs | 4 GPUs |
|---|---:|---:|---:|---:|---:|
| Core | 8 | 16,20 s | 15,72 s | 15,80 s | 16,00 s |
| Full | 12 | 228,91 s | 229,20 s | 231,15 s | 230,97 s |

Medianas de parede para 5.000 documentos. Com uma GPU o core teve ganho observado de 3,1% em vazão. No full não houve ganho mensurável. A mediana de utilização média da placa no full foi de 1,69% com uma GPU e 0,41% por placa com quatro. Os valores refletem amostragem periódica do dispositivo inteiro. O [resumo](gpu-summary.csv) inclui faixa temporal, RSS e memória de dispositivo. A recomendação é usar CPU no full e medir o core no ambiente de destino antes de reservar GPUs.

## Gargalos e projeção

Na execução mediana de 28 threads em reserve, o LX acumulou 2.846 segundos dos trabalhadores, cerca de 94% do total instrumentado. O NLPNet acumulou 29,14 segundos. Esses intervalos simultâneos não são tempo de parede. O gráfico sintático e a fila de busca dominam o custo, principalmente em sentenças longas. Acelerar apenas o NLPNet tem alcance limitado no perfil full.

A projeção divide um bilhão pela taxa observada, repetindo a mesma distribuição de tamanhos, armazenamento local e custo de inicialização a cada 5.000 documentos. O perfil full com 28 threads levaria 310,35 dias, com faixa de 309,70 a 317,29 dias entre a melhor e a pior execução. O core levaria cerca de 23,22 dias e exclui sete métricas. Não houve ensaio de um bilhão. As projeções não incorporam falhas, movimentação remota, variações de corpus, recálculos ou escala distribuída. Corresponder à vazão projetada não elimina a ressalva de equivalência.

## Rastreabilidade

Os [hashes dos conjuntos](folds.txt), [recursos](models.sha256), [decisões](../docs/DECISOES.md), [diário](progress.tsv), [tempos brutos](benchmarks.txt) e [marcos anteriores](HISTORICO.md) permitem refazer os ensaios. O hash do executável consta das tabelas de escala e do protocolo de validação independente. Os conjuntos privados de textos, diferenças individuais e contadores de execução ficam no scratch. O registro de protótipos anteriores não representa desempenho da versão final.

## Conferência da versão final

A revisão e5c7e0c gerou o executável SHA-256 `d55afec5fd3c9a0abb2e0e927ae0126886d4efdf450fe32ea48547c1881de9ce`. Com o limite padrão, os resultados foram novamente conferidos em [reserve](checked-reserve.csv) e [holdout](checked-holdout.csv), inclusive por ID e diferenças individuais no diretório privado. Os testes de integração e de folha vazia passaram. Em uma execução de verificação com auditoria e 28 threads, reserve levou 118,48 s e holdout levou 91,13 s. O mesmo holdout levou 92,11 s com quatro GPUs e preservou os 152 valores por documento, a ordem, os nulos, NaN e os três campos de auditoria. São execuções individuais. Para a projeção principal usamos a mediana da campanha replicada com o binário congelado.

### Pendências

Persistem diferenças na seleção de lemas ambíguos da referência e na disponibilidade de árvores em documentos longos. Para eliminar essa ambiguidade científica será necessário definir um protocolo de referência com seleção determinística de lemas e tratamento explícito de falhas do analisador. O código conserva a comparação com a referência original. As medições não cobrem PALAVRAS, distribuição entre máquinas nem execução real de um bilhão de documentos.
