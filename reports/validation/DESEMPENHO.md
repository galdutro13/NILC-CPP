# Desempenho da revisão

**O motor final aumentou a vazão em 38 das 40 configurações principais no Apple M5.** As duas comparações inicialmente inconclusivas também mostraram ganho na repetição. O pico de memória residente caiu nas 40 séries originais e permaneceu inconclusivo em uma das repetições. Não encontramos uma regressão estatisticamente demonstrada nessas medições. A [análise de sensibilidade](#condições-que-exigiram-repetição) identificou risco de perda na API `full` sem índice com quatro threads. Os resultados são específicos do equipamento e das cargas testadas.

## Motor final

Comparamos [9982d77](https://github.com/galdutro13/NILC-CPP/commit/9982d77cf2c366c6fd95d9073779aee178b00011) e [6a15be2](https://github.com/galdutro13/NILC-CPP/commit/6a15be29ca78c7ed45408cf3d10ab47f9cb7164a) após os ajustes de U+180E e da entrada do LX. O [plano](performance/revalidacao-lx.json) foi publicado em [5ac2825](https://github.com/galdutro13/NILC-CPP/commit/5ac2825) antes da coleta. Ele substituiu o de `ccebc8b` antes que houvesse medições desse motor. Repetimos as 55 condições da [primeira campanha](#primeira-campanha), com os mesmos painéis, modelos de cada lado, critérios e número de pares. Não comparamos tempos absolutos de campanhas distintas para estimar o custo isolado de uma alteração.

As [tabelas detalhadas](performance/REVALIDACAO.md) contêm as medições e os intervalos por configuração. A CLI inclui a inicialização e a escrita do Parquet. A API mede a chamada com o motor já carregado. As taxas das duas interfaces têm denominadores de tempo distintos. Usamos dez pares alternados e um par de aquecimento excluído por configuração. A variação de vazão é a mediana das razões pareadas menos um, expressa em porcentagem. O [protocolo](../../docs/BENCHMARK_CORRECOES.md) fixa 10.000 reamostragens dos pares, semente 2026, intervalos pontuais de 95% e nenhum desconto para perdas pequenas.

### Vazão e memória com índice

Resultados da CLI para os dois [painéis reservados](performance/workload.csv). As colunas de documentos por segundo são medianas de cada versão. A mediana das razões pode diferir da razão dessas medianas. A última coluna é a variação mediana do pico de RSS por processo.

| Textos | Perfil | Threads | Antes, docs/s | Final, docs/s | Variação de vazão [IC 95%] | Pico de RSS |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 320 proporcionais | `core` | 1 | 79,72 | 108,36 | +38,44% [+33,20 a +45,66] | −39,08% |
| 320 proporcionais | `core` | 4 | 107,30 | 161,26 | +52,37% [+50,39 a +63,74] | −37,85% |
| 320 proporcionais | `core` | 10 | 110,57 | 167,99 | +51,56% [+50,42 a +52,32] | −37,58% |
| 320 proporcionais | `full` | 1 | 6,46 | 6,94 | +7,52% [+6,70 a +9,36] | −4,50% |
| 320 proporcionais | `full` | 4 | 13,78 | 15,17 | +8,75% [+5,73 a +12,72] | −3,41% |
| 320 proporcionais | `full` | 10 | 16,45 | 18,98 | +15,34% [+12,01 a +21,73] | −4,42% |
| 40 longos | `core` | 10 | 66,26 | 100,46 | +52,21% [+49,03 a +55,59] | −43,97% |
| 40 longos | `full` | 10 | 15,70 | 19,82 | +26,29% [+23,87 a +27,68] | −22,37% |

Em todas as 40 condições, as reduções medianas de pico por par variaram de 3,41% a 44,79%. Os maiores picos individuais foram 4.651,66 MiB antes e 3.346,03 MiB depois. Esses máximos abrangem condições diferentes. Use os pares de cada linha para comparar memória.

### Escalabilidade do motor final

A [curva completa](performance/revalidacao-principal/scaling.csv) cobre uma, duas, quatro, oito e dez threads. A tabela divide a mediana com dez pela mediana com uma, no mesmo painel, perfil e interface.

| Interface | Perfil | 320 proporcionais | 40 longos |
| --- | --- | ---: | ---: |
| CLI | `core` | 1,55× | 2,35× |
| API | `core` | 1,46× | 4,99× |
| CLI | `full` | 2,73× | 3,61× |
| API | `full` | 2,69× | 4,14× |

Em `core` na CLI, passar de quatro para dez threads elevou a vazão de 161,26 para 167,99 docs/s nos 320 textos. Em `full`, de 15,17 para 18,98. Os 40 textos longos têm outro equilíbrio entre custo fixo e processamento paralelo. A estimativa de escala é interna à série original. Não trocamos sua base de uma thread por uma réplica mais favorável.

### Condições que exigiram repetição

A [série principal](performance/revalidacao-principal/session.json) teve 400 pares sob carga externa classificada como normal. Na API `full`, o ganho em uma thread na reserva proporcional foi de +4,59% [−4,10 a +7,52]. Em dez threads nos longos, foi de +2,86% [−1,08 a +4,16]. Os intervalos abrangem perdas e ganhos. Nas [repetições](performance/revalidacao-replica/results.csv), os ganhos foram de +4,88% [+3,26 a +8,64] e +9,90% [+3,04 a +14,51], respectivamente. As medianas das duas versões caíram na segunda execução com dez threads. Uma razão relativa maior nessa execução não implica maior produção em termos absolutos.

Em uma thread, a variação de RSS passou de −4,37% [−4,41 a −0,68] na série inicial para −4,35% [−4,45 a +2,88] na réplica. Em três de dez pares da réplica o motor anterior consumiu de 2.724,9 a 2.747,1 MiB, abaixo dos 2.826,3 a 2.833,8 MiB do corrigido nesses mesmos pares. Mantivemos os [pares individuais](performance/revalidacao-replica/trials.csv). O intervalo da réplica não permite assegurar preservação do RSS nessa condição.

Das [15 condições de sensibilidade](performance/revalidacao-sensibilidade/results.csv), 11 demonstraram redução de custo ou aumento de vazão de início. O tempo de construção do índice caiu 25,50% [−32,07 a −22,04]. Na CLI `full` sem índice, o ganho foi de 18,09% nos longos com os recursos próprios e de 17,60% com inventário compartilhado. A execução de `full` nos quatro textos mais longos do painel proporcional teve carga externa excessiva. Na repetição, sob carga normal, a variação da vazão foi de +20,68% [+19,81 a +22,19] e o pico caiu 12,24%.

Três condições da API `full` com quatro threads permaneceram inconclusivas quanto à vazão nas duas séries. Em todas, usamos os mesmos 40 textos longos. O sinal da mediana mudou de uma rodada para a outra. A carga excessiva impede uma conclusão mesmo se a estimativa pontual parecer favorável.

| Condição | Primeira medição [IC 95%] | Repetição [IC 95%] |
| --- | ---: | ---: |
| Sem índice | −3,91% [−13,35 a +10,58], carga alta | +4,27% [−0,67 a +11,14], carga alta |
| Sem índice, inventário compartilhado | −0,05% [−3,61 a +1,88] | +10,62% [−5,67 a +19,55], carga alta |
| Com índice, duas chamadas | −0,63% [−4,65 a +7,64] | +6,32% [−4,71 a +18,43] |

Para essas três condições, registramos uma [verificação complementar](performance/confirmacao-lx.json) de duas séries, cada uma com dez pares por condição. A seleção abrange os casos em que a mesma medida ficou inconclusiva tanto na coleta inicial quanto na sua réplica. O protocolo inverte a ordem das três condições na segunda série. Mantivemos os resultados separados dos que motivaram a seleção. As séries A e B abaixo identificam a ordem de execução das condições. Em ambas, a porcentagem compara o motor final com o anterior. Valores positivos de vazão e negativos de RSS favorecem o motor final.

| Série | Condição | Variação de vazão [IC 95%] | Variação de RSS [IC 95%] | Carga |
| --- | --- | ---: | ---: | --- |
| A | Sem índice | −5,94% [−11,63 a +6,78] | −23,55% [−23,59 a −23,41] | Normal |
| A | Sem índice, inventário compartilhado | +1,57% [−8,19 a +14,50] | −23,60% [−23,70 a −23,48] | Normal |
| A | Duas chamadas com índice | +7,05% [−0,01 a +14,87] | −23,57% [−23,60 a −23,48] | Normal |
| B | Sem índice | −3,49% [−9,28 a +6,72] | −23,59% [−23,64 a −23,53] | Normal |
| B | Sem índice, inventário compartilhado | +2,10% [−10,09 a +14,04] | −23,54% [−23,61 a −23,39] | Normal |
| B | Duas chamadas com índice | +0,01% [−5,24 a +22,62] | −23,51% [−23,62 a −23,37] | Normal |

**Nas seis repetições, a vazão continuou inconclusiva e houve redução de RSS.** As medições ocorreram entre 20h00 e 20h14 UTC, sem as consultas simultâneas ao Python e sob carga classificada como normal. Mesmo na condição com duas chamadas e mediana de +7,05%, o limite inferior foi negativo antes do arredondamento.

O maior sinal de risco veio da **API sem índice com os recursos de cada versão**. O motor final teve vazão menor em sete dos dez pares da [série A](performance/confirmacao-lx-a/trials.csv) e em seis dos dez da [série B](performance/confirmacao-lx-b/trials.csv). As medianas foram negativas nas duas ordens dentro de cada série. Quando a versão anterior executou primeiro, as variações foram −7,70% e −4,65%. Na ordem inversa, −4,18% e −2,72%. O tempo de CPU das chamadas variou +5,14% e +2,96%, também sem direção conclusiva pelos intervalos. A inicialização ficou mais rápida nos dez pares de cada série. Ela não entra na taxa da API carregada.

Há risco de perda nessa condição. Os intervalos comportam também ganho. A inversão da ordem de execução não eliminou o sinal, e o ensaio com recursos compartilhados tampouco permite atribuí-lo ao inventário. Mantivemos cada série separada. A recomendação para quem usa essa configuração é repetir o [protocolo](../../docs/BENCHMARK_CORRECOES.md) com a carga habitual antes de dimensionar o serviço.

### Controle de execução

Antes da confirmação adicional, as 55 configurações e seis réplicas totalizaram **610 pares**, 1.220 processos medidos e 122 de aquecimento, sem descarte. Verificamos 26.303.360 valores ao longo das chamadas medidas, contando repetições. Os 2.440 registros de alimentação e estado térmico, tomados antes e depois das passagens, indicaram tomada, modo de economia desligado e nenhum alerta térmico registrado. Isso não comprova frequência de CPU constante.

As duas séries de confirmação somaram 60 pares, 120 processos medidos, 12 de aquecimento e 972.800 verificações de valores. Com elas, a campanha do motor final teve **670 pares**, 1.340 processos medidos, 134 de aquecimento e 27.276.160 verificações, contando todas as chamadas. As contagens de valores incluem os mesmos textos em muitas repetições.

A coleta principal e a sensibilidade decorreram entre 15h48 e 18h26 UTC de 28 de dezembro de 2026. As réplicas decorreram entre 18h26 e 18h58. Suspendemos exclusivamente os dois cálculos longos de referência do estudo durante cada janela e confirmamos a retomada ao fim de cada uma. A carga de outros processos da máquina permaneceu sujeita ao critério de interferência. Sinalizamos duas condições de sensibilidade e duas réplicas. Por exemplo, na API sem índice com recursos próprios, cinco das 20 leituras iniciais e 15 das 20 da réplica atingiram três núcleos de carga externa.

Os [testes em Linux](PLATAFORMAS.md) avaliam compatibilidade. A virtualização ARM64, a emulação x86-64 e a compilação CUDA sem placa não dão uma taxa de processamento comparável à de máquinas Linux nativas. A validação de desempenho em CPU x86-64 física e em GPU NVIDIA continua pendente.

## Primeira campanha

Os resultados abaixo dizem respeito à versão intermediária, antes dos ajustes de U+180E e do LX.

**A campanha principal não detectou regressão no Mac.** A vazão melhorou em 38 das 40 configurações na primeira rodada. A repetição da única configuração com interferência mostrou melhora. Na API `full` dos textos longos com dez threads, a estimativa de +3,14% admite uma perda de 0,29% ou um ganho de 4,09%. Essa comparação permanece inconclusiva. O pico de memória caiu em todas as configurações com leituras de carga adequadas. Os 15 ensaios de sensibilidade demonstraram redução do custo ou ganho de vazão e redução do pico.

As [tabelas completas](performance/MEDICOES.md) separam cada perfil, painel, número de threads e tipo de chamada. A decisão vale para o Apple M5 de 32 GiB testado. Há quatro núcleos de desempenho e seis de eficiência. O macOS escolhe onde executar cada thread. Uma execução de dez threads pode envolver as duas classes. O [relatório das plataformas](PLATAFORMAS.md) distingue os resultados das execuções virtualizadas, da emulação em x86-64 e da compilação com CUDA. Faltam as medições em Linux nativo e em GPU NVIDIA.

### Comparações

Comparamos [9982d77](https://github.com/galdutro13/NILC-CPP/commit/9982d77cf2c366c6fd95d9073779aee178b00011), A, e [6aff89b](https://github.com/galdutro13/NILC-CPP/commit/6aff89b1a5511c6986b7dd728c353f0b1b250914), B. Os [modelos de A](models-A.sha256) e os [modelos de B](models-B.sha256) preservam as escolhas próprias de cada revisão. As versões corretas podem publicar números diferentes e até segmentar de forma diferente o mesmo documento. O custo principal inclui essas diferenças reais.

- A CLI mede o processo completo até a saída Parquet. A taxa primária da API usa o tempo dentro da biblioteca depois de carregar os modelos. A primeira leitura de páginas mapeadas ainda pode ocorrer durante a chamada. Medimos também dois usos do mesmo motor no mesmo processo. O pico residente mede o processo inteiro nos dois casos.
- Os dois painéis independentes são os 320 documentos da reserva proporcional e os 40 da reserva de textos longos. A [descrição das cargas](performance/workload.csv) inclui o volume processado em cada revisão. Em `full` os programas divergem em 10.848 saídas no primeiro painel e 2.482 no segundo. A máscara dessas diferenças e os valores correspondentes foram congelados antes das medições.
- Em `core` usamos lotes de 8.192 e prefetch 1. Em `full` usamos lotes de 2.048 e prefetch 0. Medimos uma, duas, quatro, oito e dez threads em cada painel, com índice, pela CLI e pela API. Limitamos os paralelismos internos adicionais. O multiplicador de velocidade compara cada grau de paralelismo com uma thread da própria versão.
- O [protocolo](../../docs/BENCHMARK_CORRECOES.md) especifica um par de aquecimento excluído, [dez pares válidos por configuração](performance/counts.json) com ordem alternada e 10.000 reamostragens dos pares com semente 2026. A mediana das razões B/A difere da razão das medianas de A e B. Variações de vazão positivas favorecem B. Para tempo de construção do índice e pico de memória, negativas favorecem B.

Se o intervalo de 95% admite piora e preservação, o resultado é inconclusivo. Avaliamos cada condição individualmente. Uma melhora em outra condição não anula uma perda. Os intervalos descrevem a variabilidade de execução nesta máquina e nestes lotes. Não corrigimos os intervalos pontuais para comparações múltiplas. Uma série curta pode ainda ser sensível à ordem, ao escalonamento e à carga externa.

### Vazão e escalabilidade

Na amostra proporcional, os ganhos medianos de vazão foram de 4,85% a 52,59%. Nos textos longos variaram de 2,51% a 46,18%. Esses limites são extremos das medianas por condição. Não representam um único intervalo de confiança. A tabela destaca a CLI com índice nos 320 documentos.

| Perfil | Threads | A em docs/s | B em docs/s | Δ vazão [IC 95%] | Δ RSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| `core` | 4 | 112,794 | 170,170 | +51,15% [+49,76% a +52,15%] | −37,86% |
| `core` | 10 | 115,600 | 176,445 | +52,59% [+51,89% a +53,04%] | −37,65% |
| `full` | 4 | 15,965 | 17,653 | +10,55% [+10,46% a +13,37%] | −3,75% |
| `full` | 10 | 21,499 | 24,553 | +14,43% [+13,98% a +14,98%] | −5,17% |

Em `core` na amostra proporcional, B passou de 166,02 documentos por segundo com duas threads para 176,44 com dez na CLI. Na API carregada, o ganho de uma para dez threads foi de 1,51×. Nos 40 textos longos foi de 5,26×. Na CLI de `full`, os ganhos de uma para dez threads em B foram de 3,38× e 3,80×, respectivamente. A distribuição do trabalho importa ao escolher a configuração de produção. O maior número de threads não assegura um ganho proporcional.

A comparação da API `full` com dez threads no painel longo é sensível a pequenas flutuações. As medianas foram 24,063 e 24,751 documentos por segundo. O ganho mediano por ordem foi de +3,46% em A/B e de +2,04% em B/A. O ganho por metade foi de +3,45% e +2,84%. Mantivemos o intervalo de todos os pares.

Depois da primeira campanha, registramos uma [verificação adicional](performance/confirmacao.json) para cada condição de pressão normal com intervalo inconclusivo na medida primária ou na memória. Somente essa medida de vazão se enquadrou. O protocolo fixa três séries de dez pares, com os mesmos binários e controles, sem substituir a série original.

As três séries acrescentaram 30 pares à primeira campanha, totalizando **590 pares** com `6aff89b`. O primeiro resultado continua no seu painel original.

| Série | Condição | Variação de vazão [IC 95%] | Variação de RSS [IC 95%] | Carga |
| --- | --- | ---: | ---: | --- |
| A | Índice, dez threads | +6,77% [+4,22 a +10,28] | −22,60% [−22,89 a −22,18] | Normal |
| B | Índice, dez threads | +3,52% [−0,48 a +6,17] | −22,60% [−22,80 a −22,36] | Normal |
| C | Índice, dez threads | −2,74% [−9,12 a +9,39] | −22,86% [−23,04 a −22,77] | Normal |

Só a primeira repetição demonstrou ganho de vazão. As duas seguintes admitem perda ou ganho. O pico de memória caiu nas três. A confirmação ocorreu entre 19h56 e 19h59 UTC com o motor intermediário. Ela não altera o resultado da campanha do motor final.

### Memória, custo de carga e concentração

A redução mediana do pico por condição foi de 3,56% a 39,26% na amostra proporcional e de 22,59% a 44,80% nos textos longos. Entre as 40 configurações, o maior pico individual foi de 4.653,84 MiB em A (`core`, CLI, dez threads) e de 3.308,69 MiB em B (`full`, API, dez threads). São máximos de configurações diferentes. Para comparação pareada, use as linhas correspondentes no [detalhamento](performance/MEDICOES.md). O RSS mede páginas residentes e inclui mapeamentos. A economia depende do conjunto de páginas tocadas pelo lote.

- **Construção do índice.** As medianas do tempo de parede foram 725,6 e 571,3 ms. A mediana das razões foi −21,30% [−21,61% a −20,64%]. A do pico foi −0,041% [−0,049% a −0,037%]. Essa diferença de memória é pequena em termos operacionais. O procedimento de [isolamento do custo de leitura](INDICE.md) detalha a origem.
- **Sem índice.** Em quatro threads nos textos longos, a CLI melhorou 32,43% em `core` e 16,46% em `full`. Com o inventário léxico compartilhado na condição de controle, os ganhos foram 34,57% e 16,95%. As saídas esperadas respeitam a política de cada execução. Os recursos compartilhados têm [limitações de compatibilidade](../../docs/BENCHMARK_CORRECOES.md#isolar-o-custo-dos-recursos).
- **Reutilização.** Em duas chamadas por processo com índice no mesmo painel longo e quatro threads, a API apresentou ganhos de 9,40% em `core` e 3,39% em `full`. Para uma chamada foram 8,18% e 2,86% nas configurações principais correspondentes.
- **Concentração.** Nos quatro documentos acima de 90.896 caracteres, a CLI em quatro threads levou 2,80 s em A e 1,84 s em B no perfil `core`. Nos outros 316, os tempos foram 0,66 e 0,49 s. Em `full`, só os quatro textos levaram 11,30 e 9,56 s, ante 10,88 e 10,25 s para os 316 restantes. Cada subpainel teve inicialização própria. Somar suas durações não reconstitui o lote conjunto.

### Controles e interferência

Os [400 pares principais](performance/principal/session.json) e os [150 de sensibilidade](performance/sensibilidade/session.json) correspondem a 1.100 processos medidos e 110 de aquecimento, sem descarte. Nos processos medidos conferimos 24.710.400 resultados de métricas ao longo das chamadas, contando repetições. Não houve documento excluído por falha nessas cargas. As 2.200 leituras de alimentação e estado térmico antes e depois das passagens medidas registraram tomada, modo de economia desligado e nenhum aviso térmico informado. Ausência de aviso não demonstra frequência constante.

A carga externa mediana estimada na CLI `core` com uma thread na amostra proporcional foi de 2,16 núcleos. O limite era dois. Os dez pares permanecem na tabela, com veredito inconclusivo. Isso inclui a escala da CLI `core` que usa essa linha como base. Decidimos repetir uma única vez cada série com interferência excessiva ou sem telemetria, independentemente do sentido do efeito. Foi a única série elegível. Na [réplica](performance/replica/results.csv), a vazão cresceu 38,16% [+37,93% a +38,81%] e o pico caiu 39,09% [−39,10% a −39,08%]. Esta rodada acrescentou dez pares e 928.000 resultados verificados. Mantivemos a primeira série separada.

Nas configurações principais, a maior distância entre as medianas por ordem foi de 2,55 pontos percentuais na API `full` dos textos longos com oito threads. Entre metades, a maior distância foi de 4,04 pontos na API `full` proporcional com duas threads. Esses contrastes têm cinco pares por grupo e servem para examinar a estabilidade da medição.

Os [tempos por componente](performance/etapas/principal/components.csv) da CLI somam o trabalho de threads e tarefas que podem se sobrepor. Servem para localizar custos. A soma não estima tempo de parede. Os [testes de sensibilidade](performance/etapas/sensibilidade/components.csv) ajudam a separar a preparação dos modelos do processamento dos documentos.

### Como os custos foram localizados

Mantivemos os ensaios de desenvolvimento separados. Cada linha se refere à comparação entre A e a candidata indicada. O piloto fixou o tamanho das séries seguintes. Os demais custos foram medidos antes de decidir sobre a otimização subsequente. Nenhum par da tabela entrou no resultado de `6aff89b`.

| Candidata | Configurações × pares | Evidência usada no diagnóstico |
| --- | ---: | --- |
| [96b2be6, piloto](performance/piloto/results.csv) | 4 × 4 | Mensuração da variabilidade e possível perda em `core`. Amostra insuficiente para concluir. |
| [96b2be6](performance/diagnostico/results.csv) | 8 × 10 | Das oito séries de `core`, duas ficaram sem telemetria suficiente e seis indicaram perda, incluindo −21,87% na API com uma thread nos textos longos. |
| [30b8a61](performance/pares/results.csv) | 4 × 10 | Depois da otimização dos pares ainda houve −0,93% na CLI longa com quatro threads e acréscimo de memória com uma thread. |
| [fb472b2](performance/trigramas/results.csv) | 9 × 10 | Melhora de vazão em todas as séries. Em `full` na API proporcional com quatro threads, o pico subiu 0,29%. |
| [a3865ce](performance/leitor/results.csv) | 4 × 10 | Ganho de vazão e queda do pico nos três testes de `full`. A construção do índice levou 2,14% mais tempo. |
| [4e37c9c](performance/blocos/results.csv) | 1 × 10 | Índice 21,41% mais rápido, com 0,026% de aumento do pico de memória. |

No [diagnóstico dos pares e da carga do KenLM](MOMENTOS.md), o primeiro acréscimo substancial de trabalho corresponde ao desvio sobre todos os pares da #10. Preservamos cada par e sua multiplicidade. O mapeamento do KenLM eliminou cópias integrais em sistemas sem `MAP_POPULATE`. O ajuste de telemetria foi validado em [120 leituras](performance/telemetria-mac.csv) e não transformou intervalos antigos sem informação em resultados válidos.

Na [construção do índice](INDICE.md), o primeiro custo consistente apareceu na inclusão das escolhas de lemas da #15. A leitura em blocos e a reserva de espaço para os escores preservaram as verificações e o arquivo completo. Cada ensaio dirigido isolou uma mudança. As comparações de produto também incluem as outras mudanças acumuladas.

## Conferência dos dados

O [reprodutor](../../tools/validation/check_performance.py) recompõe os indicadores a partir das repetições de cada configuração. Os arquivos `session.json` incluem as revisões dos motores, os hashes dos executáveis, o ambiente de execução e a contagem de comparações. Os arquivos `manifest.json` vinculam as tabelas a seus recibos. Os textos, modelos, identificadores de documentos, saídas individuais e logs privados ficam fora da publicação.

O [verificador das duas campanhas](../../tools/validation/check_campaigns.py) refaz a seleção das repetições e compara a ordem de execução com os planos publicados em [e668bb5](https://github.com/galdutro13/NILC-CPP/commit/e668bb5) e [a0a57d2](https://github.com/galdutro13/NILC-CPP/commit/a0a57d2). Confere a mesma base de comparação, o programa de medição, a plataforma, as opções de compilação e as 55 condições comuns às duas revisões. Os 2.520 processos medidos nos 1.260 pares não se sobrepuseram pelos horários e durações registrados. Essa verificação não cobre atividades externas ao estudo. Os aquecimentos e os ensaios de diagnóstico ficam fora dessa soma.

```bash
for lote in piloto diagnostico pares trigramas leitor blocos principal sensibilidade replica revalidacao-principal revalidacao-sensibilidade revalidacao-replica confirmacao-a confirmacao-b confirmacao-c confirmacao-lx-a confirmacao-lx-b; do
  python tools/validation/check_performance.py "reports/validation/performance/$lote"
done
python tools/validation/check_campaigns.py reports/validation/performance
```
