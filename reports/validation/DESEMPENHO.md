# Desempenho da revisão

**A campanha principal não detectou regressão no Mac.** A vazão melhorou em 38 das 40 configurações na primeira rodada. A repetição da única configuração com interferência mostrou melhora. Na API `full` dos textos longos com dez threads, a estimativa de +3,14% admite uma perda de 0,29% ou um ganho de 4,09%. Essa comparação permanece inconclusiva. O pico de memória caiu em todas as configurações com leituras de carga adequadas. Os 15 ensaios de sensibilidade demonstraram redução do custo ou ganho de vazão e redução do pico.

As [tabelas completas](performance/MEDICOES.md) separam cada perfil, painel, número de threads e tipo de chamada. A decisão vale para o Apple M5 de 32 GiB testado. Há quatro núcleos de desempenho e seis de eficiência. O macOS escolhe onde executar cada thread. Uma execução de dez threads pode envolver as duas classes. O [relatório das plataformas](PLATAFORMAS.md) distingue os resultados das execuções virtualizadas, da emulação em x86-64 e da compilação com CUDA. Faltam as medições em Linux nativo e em GPU NVIDIA.

## Comparações

Comparamos [9982d77](https://github.com/galdutro13/NILC-CPP/commit/9982d77cf2c366c6fd95d9073779aee178b00011), A, e [6aff89b](https://github.com/galdutro13/NILC-CPP/commit/6aff89b1a5511c6986b7dd728c353f0b1b250914), B. Os [modelos de A](models-A.sha256) e os [modelos de B](models-B.sha256) preservam as escolhas próprias de cada revisão. As versões corretas podem publicar números diferentes e até segmentar de forma diferente o mesmo documento. O custo principal inclui essas diferenças reais.

- A CLI mede o processo completo até a saída Parquet. A taxa primária da API usa o tempo dentro da biblioteca depois de carregar os modelos. A primeira leitura de páginas mapeadas ainda pode ocorrer durante a chamada. Medimos também dois usos do mesmo motor no mesmo processo. O pico residente mede o processo inteiro nos dois casos.
- Os dois painéis independentes são os 320 documentos da reserva proporcional e os 40 da reserva de textos longos. A [descrição das cargas](performance/workload.csv) inclui o volume processado em cada revisão. Em `full` os programas divergem em 10.848 saídas no primeiro painel e 2.482 no segundo. A máscara dessas diferenças e os valores correspondentes foram congelados antes das medições.
- Em `core` usamos lotes de 8.192 e prefetch 1. Em `full` usamos lotes de 2.048 e prefetch 0. Medimos uma, duas, quatro, oito e dez threads em cada painel, com índice, pela CLI e pela API. Limitamos os paralelismos internos adicionais. O multiplicador de velocidade compara cada grau de paralelismo com uma thread da própria versão.
- O [protocolo](../../docs/BENCHMARK_CORRECOES.md) especifica um par de aquecimento excluído, [dez pares válidos por configuração](performance/counts.json) com ordem alternada e 10.000 reamostragens dos pares com semente 2026. A mediana das razões B/A difere da razão das medianas de A e B. Variações de vazão positivas favorecem B. Para tempo de construção do índice e pico de memória, negativas favorecem B.

Se o intervalo de 95% admite piora e preservação, o resultado é inconclusivo. Avaliamos cada condição individualmente. Uma melhora em outra condição não anula uma perda. Os intervalos descrevem a variabilidade de execução nesta máquina e nestes lotes. Não corrigimos os intervalos pontuais para comparações múltiplas. Uma série curta pode ainda ser sensível à ordem, ao escalonamento e à carga externa.

## Vazão e escalabilidade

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

## Memória, custo de carga e concentração

A redução mediana do pico por condição foi de 3,56% a 39,26% na amostra proporcional e de 22,59% a 44,80% nos textos longos. Entre as 40 configurações, o maior pico individual foi de 4.653,84 MiB em A (`core`, CLI, dez threads) e de 3.308,69 MiB em B (`full`, API, dez threads). São máximos de configurações diferentes. Para comparação pareada, use as linhas correspondentes no [detalhamento](performance/MEDICOES.md). O RSS mede páginas residentes e inclui mapeamentos. A economia depende do conjunto de páginas tocadas pelo lote.

- **Construção do índice.** As medianas do tempo de parede foram 725,6 e 571,3 ms. A mediana das razões foi −21,30% [−21,61% a −20,64%]. A do pico foi −0,041% [−0,049% a −0,037%]. Essa diferença de memória é pequena em termos operacionais. O procedimento de [isolamento do custo de leitura](INDICE.md) detalha a origem.
- **Sem índice.** Em quatro threads nos textos longos, a CLI melhorou 32,43% em `core` e 16,46% em `full`. Com o inventário léxico compartilhado na condição de controle, os ganhos foram 34,57% e 16,95%. As saídas esperadas respeitam a política de cada execução. Os recursos compartilhados têm [limitações de compatibilidade](../../docs/BENCHMARK_CORRECOES.md#isolar-o-custo-dos-recursos).
- **Reutilização.** Em duas chamadas por processo com índice no mesmo painel longo e quatro threads, a API apresentou ganhos de 9,40% em `core` e 3,39% em `full`. Para uma chamada foram 8,18% e 2,86% nas configurações principais correspondentes.
- **Concentração.** Nos quatro documentos acima de 90.896 caracteres, a CLI em quatro threads levou 2,80 s em A e 1,84 s em B no perfil `core`. Nos outros 316, os tempos foram 0,66 e 0,49 s. Em `full`, só os quatro textos levaram 11,30 e 9,56 s, ante 10,88 e 10,25 s para os 316 restantes. Cada subpainel teve inicialização própria. Somar suas durações não reconstitui o lote conjunto.

## Controles e interferência

Os [400 pares principais](performance/principal/session.json) e os [150 de sensibilidade](performance/sensibilidade/session.json) correspondem a 1.100 processos medidos e 110 de aquecimento, sem descarte. Nos processos medidos conferimos 24.710.400 resultados de métricas ao longo das chamadas, contando repetições. Não houve documento excluído por falha nessas cargas. As 2.200 leituras de alimentação e estado térmico antes e depois das passagens medidas registraram tomada, modo de economia desligado e nenhum aviso térmico informado. Ausência de aviso não demonstra frequência constante.

A carga externa mediana estimada na CLI `core` com uma thread na amostra proporcional foi de 2,16 núcleos. O limite era dois. Os dez pares permanecem na tabela, com veredito inconclusivo. Isso inclui a escala da CLI `core` que usa essa linha como base. Decidimos repetir uma única vez cada série com interferência excessiva ou sem telemetria, independentemente do sentido do efeito. Foi a única série elegível. Na [réplica](performance/replica/results.csv), a vazão cresceu 38,16% [+37,93% a +38,81%] e o pico caiu 39,09% [−39,10% a −39,08%]. Esta rodada acrescentou dez pares e 928.000 resultados verificados. Mantivemos a primeira série separada.

Nas configurações principais, a maior distância entre as medianas por ordem foi de 2,55 pontos percentuais na API `full` dos textos longos com oito threads. Entre metades, a maior distância foi de 4,04 pontos na API `full` proporcional com duas threads. Esses contrastes têm cinco pares por grupo e servem para examinar a estabilidade da medição.

Os [tempos por componente](performance/etapas/principal/components.csv) da CLI somam o trabalho de threads e tarefas que podem se sobrepor. Servem para localizar custos. A soma não estima tempo de parede. Os [testes de sensibilidade](performance/etapas/sensibilidade/components.csv) ajudam a separar a preparação dos modelos do processamento dos documentos.

## Como os custos foram localizados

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

```bash
for lote in piloto diagnostico pares trigramas leitor blocos principal sensibilidade replica; do
  python tools/validation/check_performance.py "reports/validation/performance/$lote"
done
```
