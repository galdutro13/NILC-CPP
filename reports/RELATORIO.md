# NILC-CPP — relatório de execução parcial

Referência congelada conforme README. A unidade de processamento é o documento completo. As métricas foram implementadas em C++23. Não foram medidas GPUs até este marco. A aprovação final depende da validação em dados independentes.

## Medições

* Os 12 casos oficiais passaram em 152 métricas, ou 1.824 pares. Nos 208 casos de borda, a chamada completa original falhou duas vezes com ValueError, em entradas cujo conteúdo limpo ficou vazio. Os demais 206 documentos passaram no teste inicial das 152 métricas.
* O conjunto reserve tem 5.000 documentos, 455.195 sentenças e 4.138.159 palavras pelas contagens nativas. A mediana é 378,5 palavras. O percentil 99 é 7.486,13 e o máximo é 38.762.
* Perfil core de 145 métricas em reserve. A primeira execução apresentou uma diferença de 0,00001 em personal_pronouns. Após reproduzir o arredondamento NumPy, [a reexecução](reserve-core-v2.csv) passou em todos os pares comparáveis. Em um documento, 14 campos reproduziram o caso excepcional com nulo. Esses campos não contam como igualdades numéricas. Os resultados desta reexecução são de regressão.
* A referência core levou 1.089,87 s com 15 processos, incluindo a preparação do contêiner e a transferência da entrada e da saída pelo adaptador. O nativo corrigido levou 30,67 s com oito threads, incluindo encerramento, ou cerca de 163 documentos/s. Pico de RSS nativo de 3.396.404 KiB. A razão observada de aproximadamente 35,5 vezes envolve diferenças de paralelismo, serialização e carga concorrente. Não é um ensaio controlado do efeito da linguagem.
* No perfil full, [a amostra de diagnóstico](pilot-pcfg.csv) de 64 documentos passou após as correções no analisador. A seleção por ordem de conclusão favorece documentos curtos e é inadequada para extrapolar vazão.

## Projeções

Por simples proporcionalidade, o perfil core a 5.000 documentos por 30,67 s levaria aproximadamente 71 dias para um bilhão, repetindo a mesma carga e os mesmos custos por lote. A estimativa não inclui falhas, capacidade distribuída, transferência remota nem alteração na composição do corpus. Não extrapolar para as 152 métricas.

## Riscos em investigação

A busca por constituintes e a projeção LSA podem crescer acentuadamente em entradas longas. A implementação atual recorre à PCFG para sentenças acima de 190 posições com marcador de fronteira. Acima de 700 posições, o limite do gráfico pode ocasionar omissão da sentença nas seis métricas de constituintes. A CLI avisa ao final. NILC_STRICT_LX=1 interrompe em vez de aceitar essa condição. Esses limites aproximam a pressão de memória do analisador Java e ainda precisam de validação. O custo de transferências CUDA e a escalabilidade com várias GPUs permanecem sem medição.

## Rastreabilidade

Em benchmarks.txt, cada linha traz o identificador, revisão de base, threads, documentos, segundos internos, taxa interna, tempo de parede externo em segundos, RSS máximo em KiB, tempo de usuário e de sistema em segundos, bytes de saída e opções. Em reference.txt o RSS e os tempos de CPU são do adaptador externo. Para o uso do contêiner, consultar D/state/validation.usage. Os primeiros experimentos foram realizados com alterações locais entre commits. Os relatórios por métrica preservam separadamente as tentativas anteriores às correções.

## Marco intermediário da campanha full

A execução 3d1be70 usou 12 threads, lotes de 512 e prefetch. Processou 5.000 documentos em 516,38 segundos externos, com RSS máximo de 6.839.496 KiB. A taxa de 9,68 documentos por segundo inclui leitura e escrita locais. Houve concorrência com a referência e com outra execução nativa. Foram omitidas 25 sentenças pelo limite de memória do gráfico. Os tempos somados, em segundos por componente, foram 8,42 no pré-processamento, 4,13 no modelo de língua, 43,26 no NLPNet, 5.258,55 no LX, 128,81 no Malt e 129,63 nas demais métricas. Essa execução ainda não está homologada.

Na [comparação parcial](interim2.csv), 641 de 644 documentos coincidiram integralmente. Após ajustar o tratamento de símbolos monetários consecutivos, frações e hífen invisível, [dois dos três casos divergentes](corrected2.csv) passaram. O terceiro corresponde a uma interrupção por falta de memória da JVM. O [teste de 12 entradas sintéticas](unicode.csv) passou em todas as 152 métricas.

## Controle de memória do original

Na revisão e93aec0, 2.191 dos primeiros 2.195 documentos comparados passaram nas 152 métricas. Os quatro documentos divergentes tiveram a execução do LX-Parser interrompida com OutOfMemoryError, evento reproduzido duas vezes em cada documento com 500 MiB de heap. [Repetições](lx-replay.txt). No [controle suplementar](heap-control.txt) com 2.048 MiB de heap, o original gerou as 301, 55, 122 e 160 árvores esperadas e as seis métricas de constituintes coincidiram em todos os quatro documentos. Os valores desse controle não substituem as saídas da implementação original congelada. Cada linha do controle mostra etiqueta, índice, número de sentenças, árvores da JVM, árvores do nativo e número de campos divergentes.

Na primeira oportunidade de uso de uma GPU, a compilação CUDA passou nos [12 casos oficiais](official-gpu-0.csv). Os 6,06 segundos externos com quatro threads e uma GPU incluem carregamento, escrita e encerramento. O volume é insuficiente para inferir ganho sustentado ou escalabilidade.
