# NILC-CPP · fase 2 · perfil core

23 de dezembro de 2026 · versão de produção [7186838](../../src) · [guia de uso](../../docs/CORE.md) · [diário técnico](PROGRESSO.md)

O NILC-CPP processou **20.437 documentos integrais por segundo** na estação com 32 núcleos, 64 threads e quatro RTX 4000 Ada, usando o mesmo léxico da validação com o NILC-Metrix. A mediana para um milhão foi de **48,93 segundos**, incluindo leitura, cálculo e gravação. A meta de 50 mil documentos/s não foi atingida no equipamento disponível. A taxa medida corresponde a 40,9% da meta. Mantida essa vazão, o processamento de um bilhão levaria cerca de **13 h 35 min**. A projeção para DGX no fim deste relatório depende de hipóteses de escala.

A comparação direta com o Python aprovou **145 de 145 métricas** em **60.139 textos reais** e **77 casos sintéticos**. Nos conjuntos de um milhão e 250 mil, o C++ processou todos os documentos. O Python conferiu as linhas alteradas e os painéis indicados abaixo. Com a mesma captura, as 1.097 mudanças nos dois arquivos grandes reproduziram a referência.

Com 20 núcleos e o léxico do Python, a evolução entre as versões do C++ foi de **892 para 9.832 documentos/s**, ou **11,02×**. No teste com três repetições por versão em 32 núcleos, o ganho foi de **13,26×** nos 250 mil textos com o léxico histórico. No milhão com o léxico do Python, a razão de **22,90×** frente ao controle inicial de 20 núcleos inclui o aumento para 64 threads e o uso de quatro GPUs. A referência de aproximadamente 500 documentos/s foi reproduzida separadamente no arquivo curto. Para uso imediato, siga o [guia do perfil core](../../docs/CORE.md) e fixe os [recursos da validação](resources.sha256).

## O que foi entregue

O motor em C++23 e a interface de linha de comando processam o texto integral de cada documento. O perfil `core` contém [145 métricas](../../tools/core) e gera um Parquet com o identificador original e 145 colunas `double` por linha. A lista de nomes está também na primeira coluna da [auditoria individual](extended.csv). O escopo exclui sete métricas que usam os analisadores LX e Malt. Os resultados do perfil `full` e as limitações da [fase 1](../RELATORIO.md) continuam separados.

A unidade de processamento é o documento. O agendador agrupa textos e frases para reduzir chamadas, preserva as fronteiras de cada documento e escreve as linhas na ordem de entrada. O código não corta documentos, não seleciona sentenças por amostragem e não reutiliza pontuações prontas. Os controles congelados são lidos apenas pelo comparador externo. Os limites de lote e dos caches regulam a ocupação de memória. Textos longos ainda exigem recursos proporcionais ao trabalho efetivo.

A máquina local, a compilação e as assinaturas dos binários estão no [manifesto do ambiente](environment.json). A extração foi executada em uma estação com AMD Threadripper PRO 7975WX, 32 núcleos físicos e 64 CPUs lógicas, um nó NUMA, 251 GiB de memória e quatro RTX 4000 Ada de 20.475 MiB cada. O armazenamento de trabalho é local, em ext4. O código host usou GCC 15.2 e OpenMP. O código CUDA usou NVCC 13.1, G++ 13, C++20 e arquitetura SM 89. A compilação de produção desativa a contração automática de produtos e somas. As implementações de BLAS e LAPACK do original foram mantidas como referência.

## Amostras e protocolo

A seleção [estratificada e determinística](../../tools/sample.py) usa semente 42, exclui os IDs e os hashes dos textos da PoC e preserva os conjuntos de referência anteriores. Os comprimentos variam fortemente. Os números por segundo se aplicam à distribuição ensaiada. A [auditoria dos conjuntos](fold-audit.csv) releu os arquivos, verificou os hashes, a unicidade dos IDs e dos textos nas seis amostras principais e a origem dos recortes. Foram 1.330.000 textos distintos. Cada repetição processou o arquivo completo desde a primeira linha.

| Conjunto | Documentos | Finalidade |
|---|---:|---|
| `p2tune` | 20.000 | Ajustes de implementação e instrumentação |
| `p2oracle` | 5.000 | Diagnóstico e comparação de desempenho com o original |
| `p2blind` | 5.000 | Conferência reservada com o original |
| `p2test` | 50.000 | Diagnóstico de erros, testes de regressão e comparação com o original |
| `p2scale` | 250.000 | Escalabilidade e entrada de sete casos extremos |
| `p2million` | 1.000.000 | Vazão sustentada, consumo de recursos e auditoria das mudanças |

No milhão de documentos, a entrada contém **810.573.722 palavras e 88.218.454 sentenças**. São 5.315.468.176 bytes de texto UTF-8. A [distribuição de tamanhos](workloads.csv) ajuda a interpretar os resultados. O documento mediano tem 380 palavras. A média é 810,57, o percentil 95 é 2.863 e o percentil 99 é 7.222. Os máximos observados por variável são 810.616 palavras, 24.314 sentenças e 8.915.389 bytes. Textos longos afetam especialmente o cálculo dos pares de sentenças, os sistemas de mínimos quadrados e o tempo de espera no fim de cada lote.

Na amostra de 250 mil textos, as médias são 808,78 palavras e 88,25 sentenças. A semelhança entre as médias não elimina os efeitos dos máximos e da distribuição dos textos entre lotes. Na amostra de 50 mil, os máximos são 136.428 palavras e 7.512 sentenças.

O tempo principal é o tempo externo entre o lançamento e o fim do processo extrator, incluindo criação do motor, carregamento de modelos, transferências, leitura, cálculo, construção e fechamento do Parquet e liberação de recursos. O cache de páginas do sistema operacional ficou habilitado. A publicação por ligação física no diretório de destino preserva uma saída já existente. O fechamento do arquivo não mede a persistência física forçada de todos os blocos no dispositivo. A exportação de modelos e a preparação do índice são operações anteriores, feitas uma vez. A geração de hashes e a comparação célula a célula acontecem fora do cronômetro de extração. O monitoramento das placas ocorre durante a medição.

O [histórico de 926 ensaios](experiments.csv) inclui também tentativas anteriores, variantes descartadas e verificadores. A [tabela comparativa](benchmarks.csv) reúne 86 medições em 33 configurações e usa a seleção explícita de [benchmarks.py](../../tools/phase2/benchmarks.py). As taxas são medianas das execuções com a mesma configuração, com mínimo e máximo observados. Uma linha com uma repetição representa uma observação isolada. O campo `loaded_docs_s` exclui a carga inicial e o encerramento externo e serve só para diagnóstico. `cells_checked` soma as comparações com controles C++ nas repetições. Zero sinaliza criação de um controle. O consumo de CPU soma os tempos de usuário e sistema. RSS é o máximo residente do processo extrator. Os valores de GPU vêm de consultas ao `nvidia-smi` aproximadamente a cada 250 ms. Podem perder picos curtos e incluem o consumo de fundo da placa.

## Equivalência com o NILC-Metrix

O [executor de referência](../../tools/oracle.py) usa a revisão `5416e430747530e0054a45259329a306d37c8b69` do NILC-Metrix na imagem congelada. Para cada documento integral, cria `Text` e chama as fórmulas originais das 145 colunas. Segue a publicação de `text_metrics/base.py`, com `round(valor, 5)` e zero para divisão por zero. Registra a classe de outras exceções por métrica para auditar os campos ainda calculáveis. Assim, a validação não depende de uma exceção em uma coluna encerrar a linha inteira.

[signoff.py](../../tools/phase2/signoff.py) exige esquema, tipos, ordem dos IDs do Parquet, cobertura total da referência e ausência de duplicações entre amostras. O [comparador](../../tools/metrics.py) exige igualdade numérica após o arredondamento da referência. Não há tolerância absoluta ou relativa adicional. Dois NaNs coincidem. Os nulos cobrem `ValueError` em mínimos e máximos indefinidos, `LinAlgError` nas duas medidas de `lsa_span` e a rejeição de U+0000 pelo PostgreSQL. Nesse último caso, o [verificador](../../tools/phase2/query_errors.py) exige a mensagem específica do original, o hash dos bytes UTF-8, o ID e a coluna atingida. Na API densa, os casos indefinidos chegam como NaN. O marcador de falha de consulta é reconhecido por `nilc::is_query_error`. As contagens de valores iguais, NaNs e exceções ficam separadas, pois um campo indefinido não constitui uma medida numérica zero.

A [auditoria com Python](extended.json) abrangeu **60.139 documentos reais distintos** e **8.720.155 células**. As 145 colunas passaram individualmente. Foram 8.719.620 números iguais, 49 pares de NaNs e 486 campos nulos compatíveis com exceções do original. O [CSV por métrica](extended.csv) registra zero divergências. Os seis arquivos da [conferência com uma, duas e quatro GPUs](extended-cpu-gpu.csv) têm os mesmos hashes que os respectivos arquivos da CPU, inclusive metadados e ordem. O confronto entre [quatro GPUs e Python](extended-gpu.json) reproduziu o resultado por coluna.

| Conjunto | Documentos | Divergências na fase 1, documentos / células | Divergências finais |
|---|---:|---:|---:|
| `p2oracle` | 5.000 | 1 / 2 | 0 |
| `p2blind` | 5.000 | 0 / 0 | 0 |
| `p2test` | 50.000 | 11 / 143 | 0 |
| Sete textos extremos | 7 | 0 / 0 | 0 |
| Recorte dirigido de `p2scale` | 25 | 25 / 269 | 0 |
| Recorte dirigido de `p2million` | 107 | 107 / 828 | 0 |
| **Total** | **60.139** | **144 / 1.242** | **0** |

A [versão inicial](extended-previous.json) recebeu exatamente os mesmos textos e o mesmo léxico. Os 132 textos dos dois últimos recortes foram escolhidos por mudanças entre os extratores C++. Os totais medem a cobertura dos testes e não estimam uma taxa populacional de erro. Nos 60 mil documentos dos três primeiros conjuntos, a versão inicial apresentou 145 divergências em 12 documentos. A execução de `p2test` foi retomada com [18.684 resultados preservados](p2first.json) e [31.316 concluídos](p2tail.json). A união conferiu IDs e integridade antes da auditoria integral.

O [primeiro confronto completo](before-ctrl-original.json) apontou 124 células em dois documentos de `p2test`. Em um deles, o separador U+001F alterou a tokenização e reduziu a contagem em três palavras. Em outro, o original rejeitou um byte nulo em consultas por palavra e devolveu 32 exceções. A correção preserva o texto bruto, trata U+001C a U+001F segundo as regras do Python e propaga o erro somente quando uma consulta utiliza o token afetado. Uma [verificação específica](control-criteria.json) passou nas 9.135 células de 21 textos reais e 42 textos sintéticos. Dois dos 21 textos já estavam em `p2test`. Os outros 19 vieram do milhão e dos 250 mil. Sua inclusão ampliou o [painel de 60.120 documentos](original.json) para 60.139. O total final conta cada ID uma única vez. A [suíte sintética](synthetic-final.json) passou nas 11.165 células dos 77 casos, incluindo os mesmos 42 controles, 30 casos especiais e cinco testes de precisão da projeção LSA.

A [comparação com o solucionador direto](solver.csv) confrontou o modo adaptativo com DGELSD em todos os prefixos dos 60.120 textos e nos cinco casos de precisão, antes da correção dos caracteres de controle. As 8.718.125 células coincidiram. Na versão corrigida, DGELSD e a rotina adaptativa também coincidiram nos 63 controles, incluindo os dois documentos afetados. Os identificadores de ensaio `strict-core`, `strict-release` e `strict-controls` distinguem os binários no histórico. Essa verificação empírica cobre as decisões observadas de posto e precisão. A opção `--span-solver reference` permite conferir entradas novas sem o atalho adaptativo.

### Por que congelar o léxico

O PostgreSQL da referência resolve ambiguidades por consultas `LIMIT 1` sem ordenação em determinadas tabelas. A manutenção mudou o plano de acesso durante o primeiro ensaio da fase. Por exemplo, para “defesa” o primeiro lema passou de “defeso” a “defender”. A base histórica e a posterior ao `VACUUM ANALYZE` foram conservadas separadamente. Os manifestos de [recursos históricos](../models.sha256) e [recursos após manutenção](resources.sha256) diferem em `delaf.tsv` e `hyp.tsv`. A captura posterior inclui também o índice compilado. O [controle de ambiguidade](snapshot.txt) verificou quatro tipos de consulta e não encontrou desacordo entre a ordem exportada e o primeiro registro obtido no banco estabilizado.

Uma comparação entre capturas diferentes pode apontar desvios em métricas que dependem dos lemas. Nos 30 controles sintéticos, essa troca produziu [14 divergências](cross-lexicon-special.csv) em seis documentos. A versão validada com sua captura correspondente passa no mesmo teste. No [ensaio controlado sobre 93 textos](snapshot-paired.csv), a troca do léxico com o mesmo binário alterou 2.309 valores de 32 métricas, sem interseção com as [oito métricas que haviam mudado nesse recorte de 93 documentos](million-delta.csv). Esse diagnóstico antecedeu a correção dos caracteres de controle. Para repetir os resultados, fixe os recursos e confira seus hashes antes de iniciar tanto a validação quanto o processamento.

O [teste de troca no milhão](snapshot-million.json) repetiu a extração em 64 threads no mesmo binário e na mesma entrada. A alteração dos recursos mudou **18.903.065 células em 931.180 documentos**. O [detalhamento por coluna](snapshot-million.csv) mostra mudanças em 34 das 145 métricas. Entre os exemplos estão `dalechall_adapted` em 892.841 linhas, `simple_word_ratio` em 877.721 e `idade_aquisicao_mean` em 818.446. Os dois arquivos reproduzem os controles das respectivas capturas. A equivalência com o original depende de identificar a captura usada na comparação.

### Auditoria das mudanças nos arquivos grandes

O [extrator de diferenças](../../tools/phase2/changes.py) identificou os textos com qualquer alteração entre o binário inicial `c5ac168` e o final `7186838`. O [verificador](../../tools/phase2/audit_changes.py) releu os textos integrais, conferiu os IDs, a ordem e as colunas de ambas as saídas e avaliou os valores diretamente nos arquivos grandes. A montagem das referências para esses recortes aproveitou [registros inalterados do original](../../tools/phase2/replay_reference.py) cujos textos foram confirmados byte a byte. Os 132 documentos fazem parte dos 60.139 da auditoria ampliada.

Com a captura posterior à manutenção em ambos os extratores e no Python, o resultado foi o seguinte.

| Arquivo completo | Documentos alterados | Células alteradas | Alteradas que coincidem com Python na versão inicial → final | Células conferidas nos documentos alterados |
|---|---:|---:|---:|---:|
| [1 milhão](paired-million.json) | 107 | 828 | 0 → 828 | 15.515 / 15.515 |
| [250 mil](paired-scale.json) | 25 | 269 | 0 → 269 | 3.625 / 3.625 |

As tabelas de [um milhão](paired-million.csv) e [250 mil](paired-scale.csv) discriminam os 145 resultados por métrica. Nos dois arquivos, todas as 1.097 alterações coincidiram com o original na captura correspondente.

As correções cobrem a expansão Unicode de U+0130 na silabação, a ordem de operações com vetores de precisões diferentes, a escolha do posto em sistemas de mínimos quadrados, falhas de convergência, a precisão dos coeficientes após a troca da primeira coluna do histórico LSA e os caracteres de controle. No milhão, 114 colunas tiveram pelo menos uma mudança, entre elas 76 correções em `flesch`, 76 em `syllables_per_content_word`, 34 em `gunning_fox` e 22 em `lsa_span_mean`. A propagação de um erro de segmentação explica por que poucas linhas podem alterar tantas colunas.

Para reproduzir as medições históricas de velocidade, também conservamos os controles dos dois executáveis com o léxico anterior. A comparação desses resultados com o Python que usou o léxico posterior mostra o custo de misturar capturas. Entre as células alteradas, [807 de 828](release-million.json) coincidiram no milhão e [255 de 269](release-scale.json) nos 250 mil. Considerando todas as 145 colunas das linhas selecionadas, houve 2.409 e 562 diferenças, respectivamente. Esses dois testes cruzados ficam registrados como divergentes. Os controles de velocidade de cada captura são separados.

O milhão completo e as 250 mil linhas foram processados pelo C++ inicial e final. O ensaio de regressão mede a repetibilidade de todos os números do C++ sob diferentes configurações. A conferência com o Python nesses dois conjuntos se restringe aos recortes indicados. Um erro compartilhado que preserve o valor em ambos os binários pode escapar a essa seleção.

## Desempenho de ponta a ponta

### Comparação com quatro núcleos físicos

Os executáveis inicial e final usaram as CPUs 20 a 23, o léxico posterior à manutenção, lote de 8.192 e sobreposição de entrada e saída. A versão final aproveita o índice pré-construído. A versão inicial teve uma execução por conjunto. A final teve três. Durante a medição inicial, a referência grande e o controle de sistemas lineares rodavam em outras afinidades, com memória e armazenamento compartilhados. A repetição final ocorreu depois da conclusão dessas cargas.

| Conjunto | Inicial, doc/s | Final, doc/s | Mín.–máx. final | Ganho | CPU-s, inicial → final | RSS máx., GiB, inicial → final |
|---|---:|---:|---:|---:|---:|---:|
| `p2blind` | 200,97 | 2.176,34 | 2.150–2.188 | 10,83× | 86,58 → 7,94 | 3,27 → 4,57 |
| `p2oracle` | 210,63 | 2.149,26 | 2.129–2.167 | 10,20× | 82,10 → 8,07 | 3,24 → 4,56 |
| `p2test` | 226,44 | 2.575,10 | 2.533–2.584 | 11,37× | 850,50 → 76,10 | 3,82 → 5,05 |

### Tempos do NILC-Metrix original

Em `p2blind`, o [NILC-Metrix original](p2blindref.json) levou 3.137,04 s para 5.000 documentos, ou 1,594 documento/s com quatro trabalhadores nos mesmos núcleos. O C++ inicial levou 24,88 s e a mediana do C++ atual foi 2,30 s. A razão de vazão entre o C++ atual e o fluxo de referência ficou em aproximadamente 1.365×. Em `p2oracle`, o [Python com seis trabalhadores](p2stable.json) nas CPUs 2 a 7 levou 1.843,73 s, ou 2,712 documentos/s. Com seis trabalhadores na mesma afinidade, o C++ atual levou 1,736 s, com mediana de 2.879,48 documentos/s e razão aproximada de 1.062×.

As implementações usam infraestruturas diferentes. O original executa no contêiner, usa PostgreSQL em dois núcleos adicionais e troca registros em JSON. O C++ usa os recursos exportados e grava Parquet. As razões entre essas vazões caracterizam os fluxos completos. O comparativo entre versões C++ isola melhor a evolução desta fase.

### Referência próxima de 500 documentos por segundo

Repetimos o ensaio da fase 1 no conjunto `scaleCore`, com 5.000 documentos, as CPUs 2 a 29 e o léxico histórico. Os dois ensaios iniciais marcaram 562,22 e 564,07 documentos/s. A tabela separa o efeito da implementação, do índice e da política de lote. Cada configuração atual teve três execuções.

| Configuração | Lote | Antecipação de leitura | Inicialização, s | Mediana, doc/s | Razão sobre a inicial |
|---|---:|---|---:|---:|---:|
| C++ inicial | 2.048 | Desligada | 2,715 | 563,14 | 1,00× |
| Atual, sem índice | 2.048 | Desligada | 1,490 | 2.504,62 | 4,45× |
| Atual, com índice | 2.048 | Desligada | 0,324 | 6.128,03 | 10,88× |
| Atual, com índice e padrões de lote | 8.192 | Ligada | 0,320 | 6.466,45 | 11,48× |

O custo fixo de abrir os modelos tem peso elevado no arquivo curto. A versão inicial ultrapassa a referência nominal de 500 documentos/s nos lotes grandes. Por isso, a taxa de cada arquivo grande deve ser dividida pela taxa inicial do mesmo arquivo, com identificação da afinidade e dos recursos.

### Um milhão com o léxico da validação

O controle `final-vacbase` e as três repetições `final-vac20` usaram as CPUs 2 a 21, lote de 8.192, sobreposição de entrada e saída e a captura do banco correspondente ao Python. O antigo levou **1.120,67 s** e o atual **101,71 s** de mediana, de 892,32 para 9.832,13 documentos/s, **11,02×**. As repetições atuais variaram de 9.175,01 a 9.902,04 documentos/s. O tempo de CPU por documento caiu de 16,78 para 1,76 ms. O pico de RSS passou de 8,11 para 9,73 GiB. Os dois ensaios tiveram outras cargas concorrentes em afinidades distintas e compartilharam memória e armazenamento. Os três arquivos de CPU coincidiram com as 145 milhões de células do controle com quatro placas.

As doze execuções seguintes usaram a mesma captura e a máquina com 64 trabalhadores, em três rodadas por configuração. A última coluna mostra a média da utilização por placa em cada execução, resumida pela mediana das três execuções.

| Configuração | Doc/s | Mín.–máx., doc/s | Tempo, s | CPU-s | RSS máx., GiB | Pico por GPU, MiB | Uso médio por GPU |
|---|---:|---:|---:|---:|---:|---:|---:|
| CPU | 16.070 | 15.230–16.664 | 62,23 | 3.220 | 11,11 | — | — |
| CPU + 1 GPU | 16.320 | 16.304–16.336 | 61,28 | 3.268 | 11,68 | 2.987 | 65,54% |
| CPU + 2 GPUs | 19.474 | 19.331–19.504 | 51,35 | 2.562 | 11,74 | 2.663 | 54,85% |
| CPU + 4 GPUs | **20.437** | **20.103–20.440** | **48,93** | **2.349** | **12,21** | **2.447** | **40,84%** |

A mediana com quatro placas corresponde a **16,57 milhões de palavras/s**, 1,80 milhão de sentenças/s e 108,63 MB/s de texto UTF-8. O ganho sobre CPU com os mesmos 64 trabalhadores foi de 27,18%. Uma única GPU ficou dentro da faixa de variação das execuções de CPU. Com o léxico histórico houve pequena redução de velocidade em uma placa. Não há ganho robusto demonstrado nessa configuração.

**Recomendação operacional.** Para maximizar vazão dedicada, use quatro GPUs nesta máquina. Em máquina compartilhada, duas placas entregaram 95,3% da vazão das quatro, mantendo duas livres. A mediana da potência média somada das GPUs foi de 102,79 W com duas e 165,18 W com quatro. Os valores excluem CPU, memória e demais componentes. Para cargas curtas, o tempo de criação dos contextos pode anular o benefício das placas.

### Gargalos medidos

Os tempos instrumentados na captura do Python ajudam a localizar os custos. A inicialização, o processamento de lotes e as verificações finais de LSA são medidos no relógio de parede. Os demais valores abaixo somam os intervalos dos trabalhadores, incluindo esperas. Eles podem se sobrepor e não devem ser somados ao tempo de parede.

| Etapa no milhão | CPU, 64 threads | CPU e 4 GPUs | Unidade |
|---|---:|---:|---|
| Inicialização | 0,34 | 1,33 | s de parede |
| Processamento dos lotes | 61,09 | 46,35 | s de parede |
| Verificações finais de LSA, já dentro dos lotes | 10,84 | 11,06 | s de parede |
| Texto | 153 | 152 | s acumulados |
| KenLM | 135 | 124 | s acumulados |
| NLPNet e preparação associada | 1.051 | 339 | s acumulados |
| Métricas | 1.209 | 1.057 | s acumulados |

A maior redução ocorreu na etiquetagem e na preparação associada à NLPNet. As [verificações numéricas finais](../../src/run_checks.hpp) dos sistemas LSA ainda ocuparam aproximadamente 23,9% do tempo dos lotes com quatro GPUs. A espera por documentos longos, o cálculo dos pares de sentenças e a álgebra linear na CPU ainda limitam o ganho adicional. O tempo registrado fora da carga e do trabalho dos lotes foi de 0,44 s no relógio interno da CLI com quatro placas. A leitura e a gravação sobrepostas continuam consumindo recursos dentro desse intervalo de trabalho. O tempo residual não mede isoladamente o custo de entrada e saída.

### Escalabilidade com os recursos históricos

O [executor da matriz](../../tools/phase2/matrix.py) mediu três rodadas por configuração, invertendo a ordem na segunda. As execuções com 64 threads usaram as CPUs lógicas 0 a 63. As de 32 usaram um trabalhador por núcleo físico. As de 20 usaram os mesmos núcleos 8 a 27 dos ensaios históricos. O C++ inicial aceita até 32 trabalhadores. A CLI atual permite aproveitar também os irmãos SMT. Cada execução nova comparou as 145 colunas, os identificadores e a ordem com uma execução de CPU congelada do mesmo léxico.

| Configuração | 250 mil, doc/s | 1 milhão, doc/s |
|---|---:|---:|
| Inicial, 20 núcleos | 1.004 | 934 |
| Inicial, 32 núcleos | 1.245 | — |
| Atual, 8 núcleos | 4.883 | — |
| Atual, 16 núcleos | 9.403 | — |
| Atual, 20 núcleos | 11.537 | 10.787 |
| Atual, 32 núcleos | 16.514 | — |
| Atual, 64 threads | 17.930 | 16.718 |
| Atual, 64 threads + 1 GPU | 16.354 | 16.298 |
| Atual, 64 threads + 2 GPUs | 19.405 | 19.479 |
| Atual, 64 threads + 4 GPUs | 20.070 | 20.503 |

O traço indica uma combinação fora da matriz. Em 250 mil documentos, o aumento de 8 para 32 núcleos físicos multiplicou a taxa por 3,38. Habilitar os irmãos SMT elevou a taxa em mais 8,57%, com o custo de CPU subindo de 430 para 702 CPU-s. A utilização de quatro placas elevou a taxa em 11,94% sobre a CPU com 64 threads.

**Comparação com a mesma CPU e três repetições por versão.** Em 250 mil documentos com 32 núcleos físicos, a capacidade máxima aceita pela CLI inicial, a mediana foi de 1.245,14 para 16.514,19 documentos/s, um ganho de **13,26×**. As faixas foram 1.241,79–1.245,40 e 16.470,52–16.517,66 documentos/s. O tempo de parede passou de 200,78 para 15,14 s. O tempo de CPU passou de 4.078,41 para 429,97 CPU-s e o pico de RSS, de 5,93 para 6,98 GiB. Os dois binários usaram as CPUs 0 a 31, o mesmo arquivo, o mesmo léxico histórico, lote de 8.192 e antecipação ligada. O novo utilizou o índice pré-construído. As versões foram medidas em blocos sucessivos. As três execuções do binário original reproduziram seu controle com 20 núcleos.

No milhão, o ganho pareado com 20 núcleos foi **11,55×**, de 934,18 para 10.787,19 documentos/s. Os tempos foram 1.070,46 s no binário inicial e 92,70 s de mediana no atual. O resultado mais rápido com quatro GPUs chegou a 20.503,21 documentos/s de mediana. A razão de 21,95× frente à versão inicial com 20 núcleos combina o novo código com o aumento dos recursos de execução. Com 64 trabalhadores nas duas configurações atuais, o ganho de quatro placas sobre CPU foi de 22,64%.

O gráfico mostra a vazão de ponta a ponta nas configurações comuns aos dois arquivos. A linha inicial representa os ensaios com 20 núcleos. O arquivo curto da comparação inicial de 5.000 textos fica fora do gráfico.

![Medianas de vazão para 250 mil e um milhão de documentos, com o léxico histórico](throughput.png)

## De onde vieram os ganhos

Os tempos a seguir vêm dos ensaios de desenvolvimento registrados no [diário](PROGRESSO.md). Mudam a carga e, em alguns casos, as condições de concorrência. Servem para atribuir custos locais. Os efeitos não são aditivos.

| Etapa | Alteração consolidada | Evidência intermediária |
|---|---|---|
| Carga do modelo | Índice mapeável, léxicos unificados e representação compacta de vetores quando a reconversão é exata | Inicialização de 2,93 para 0,29 s no ensaio com índice |
| Texto e vocabulário | Vistas do texto, varredura vetorizada AVX-512 com caminho escalar, regras compiladas e atributos reaproveitados por token | Em `p2test`, a soma dos intervalos de tokenização caiu de 8,323 para 3,484 s |
| Conjunções e atributos | Índices de consulta, identificadores locais, contagem por ocorrência, histograma denso e autômato de padrões | Em `scaleCore`, 3,20 para 0,24 s na busca de conjunções |
| Etiquetagem | Contribuições pré-calculadas da rede NLPNet, Viterbi e repetição densa em decisões com margem insuficiente | Em `scaleCore`, 20,86 para 3,57 s de tempo acumulado dos trabalhadores |
| KenLM | Consultas de trigramas com antecipação na CPU ou tabelas residentes nas placas, com redução na ordem da sentença | Em `p2scale`, intervalos de 53,36–62,55 s com a biblioteca e 20,34–20,87 s com CUDA em dois ensaios de desenvolvimento |
| LSA | Reutilização de normas, produtos em blocos e pares vetorizados, QR incremental em painéis, rotinas ordenadas de álgebra linear e recomputação seletiva com DGELSD | A mediana do ensaio de 300 vetores independentes caiu de 1.249 para 863 µs. O efeito isolado no fluxo completo foi menor |
| Lotes e gravação | Escalonamento dinâmico dos maiores textos primeiro, interface densa e sobreposição da leitura e gravação com cálculo | Em `p2tune` com 20 núcleos, 4.375, 5.791 e 7.277 documentos/s ao passar por lotes de 512, 2.048 e 8.192 |

No modo CUDA, o caminho de produção distribui a etiquetagem, o modelo de trigramas e a similaridade de grupos a partir de 64 vetores. A tokenização, as consultas lexicais, as somas de vetores e as decomposições de mínimos quadrados continuam na CPU. Cada placa recebe uma réplica das tabelas necessárias. O limite de 8.192 linhas é por lote, com pequenos grupos internos de documentos e distribuição dinâmica entre trabalhadores. A CLI mantém um escritor Parquet por saída.

A implantação padrão exclui as variantes que não ganharam no fluxo completo ou que não passaram nos testes de equivalência. Em `p2scale`, QR na GPU mediu 12.685–13.322 documentos/s, frente a 13.628–13.930 com QR na CPU na configuração ensaiada. Trazer somas de vetores da GPU exigiu 108,54 GB de retorno e reduziu a vazão de 9.283–9.624 para 8.565–8.725 documentos/s no ensaio correspondente. Os protótipos de Cholesky e a compilação guiada por perfil também ficaram fora da configuração publicada. O [histórico](experiments.csv) mantém os ensaios com divergências para auditoria.

## Estabilidade e reprodução

- Os [17 testes CTest](tests.csv) passaram na compilação de produção com CUDA habilitada e na compilação de CPU com AddressSanitizer e UBSan. As suítes levaram 44,50 e 239,80 s. A partir de `git archive 829d5f0`, duas compilações em árvores limpas passaram nos 17 testes em 45,36 s com CUDA e em 44,33 s sem CUDA. Esses tempos incluem concorrência e não são benchmarks de vazão.
- O [Compute Sanitizer](sanitizers.csv) passou em `memcheck`, `initcheck`, `synccheck` e `racecheck` no caminho de produção e em `memcheck` no caminho CUDA antigo. A conferência abrangeu 208 documentos e 30.160 células por execução. Nenhum erro foi relatado. As duas verificações de vazamentos registraram zero bytes pendentes.
- As correções de estabilidade incluíram a vida útil de buffers CUDA associados ao motor e leituras desalinhadas em cópias privadas do KenLM. A API foi verificada em lotes vazios e permutados, vistas internas de buffers, recriação do motor e troca de paralelismo. O teste [phase2_audit.py](../../tests/phase2_audit.py) também confirma que o comparador rejeita erros deliberados.
- O [guia operacional](../../docs/CORE.md) contém as chamadas de compilação, preparação de recursos, extração, repetição das medições e auditoria. Para recalcular o resumo a partir do CSV agregado, use `python3 tools/phase2/benchmarks.py --output /tmp/nilc-medicoes.csv` na raiz do repositório. A repetição da extração exige os modelos e dados privados. Eles não são redistribuídos.

As duas compilações limpas reproduziram o controle de produção nos 60.139 textos reais, com duas GPUs em uma execução e apenas CPU na outra. Cada execução conferiu 8.720.155 campos. Os registros correspondem aos ensaios `fresh-gpu-full` e `fresh-cpu-full`. O índice recriado foi idêntico byte a byte ao da captura posterior. O teste `fresh-text-load` dispensou o índice, reduziu o lote para 128 e desativou a antecipação de leitura. Confirmou todas as colunas das 5.179 linhas de `p2blind`, `auditScale`, `auditMillion`, `p2char` e `p2precision`.

É possível auditar os agregados sem acesso ao corpus por meio de `python3 tests/release_report.py`. O teste confere a lista de métricas, as assinaturas de entrada, os totais por conjunto, as correções, os testes, os vínculos de arquivos e a reprodução das tabelas de desempenho e de projeção. Para verificar a exatidão linguística em um ambiente novo, é necessário repetir também o confronto com o original.

## Um bilhão de documentos e cenários para DGX

A [tabela de cenários](projections.csv) usa `horas = 1.000.000.000 / (documentos por segundo × 3.600)`. A duração para um bilhão é uma **projeção em todos os casos**. As taxas locais vêm de execuções completas de um milhão de textos. O cálculo supõe partições do mesmo tamanho, distribuição de comprimentos semelhante, operação contínua, recursos já exportados e ausência de retransmissões ou reprocessamento.

| Origem da taxa | Documentos/s | Horas projetadas por bilhão |
|---|---:|---:|
| Referência nominal informada | 500 | 555,56 |
| Medida local, C++ inicial, 20 núcleos, captura do Python | 892 | 311,30 |
| Medida local, atual, 20 núcleos, captura do Python | 9.832 | 28,25 |
| Medida local, atual, 64 threads, CPU, captura do Python | 16.070 | 17,29 |
| Medida local, atual, 64 threads e 4 GPUs, captura do Python | 20.437 | 13,59 |
| Cenário DGX H100, 50% de vazão relativa por núcleo | 35.765 | 7,77 |
| Cenário DGX H100, 75% | 53.647 | 5,18 |
| Cenário DGX H100, 100% | 71.530 | 3,88 |
| Meta do projeto | 50.000 | 5,56 |

Para a [DGX H100 descrita pela NVIDIA](https://docs.nvidia.com/dgx/dgxh100-user-guide/introduction-to-dgxh100.html), considerei 112 núcleos físicos em dois processadores e oito H100. O modelo multiplica a melhor mediana local com o léxico do Python por `112 / 32` e por um fator de vazão relativa por núcleo. Esse fator inclui as diferenças de processador, memória, NUMA, transferências, uso das placas e distribuição do trabalho. Os valores de 50%, 75% e 100% são hipóteses para análise de sensibilidade. Não são intervalos de confiança nem garantias de capacidade. O modelo evita aplicar um segundo multiplicador pela contagem de GPUs, pois o processamento nas placas já compõe a taxa medida. Não houve execução em DGX.

Mantida a vazão da estação com a captura do Python, um bilhão de textos levaria cerca de **13 h 35 min**. A meta equivale a **5 h 33 min 20 s**. A DGX precisaria entregar pelo menos **69,9% da vazão local por núcleo** no modelo adotado. O cenário intermediário supera esse limiar por margem pequena, e uma perda de eficiência maior pode colocar a taxa abaixo de 50 mil. O teste decisivo continua sendo uma execução de ponta a ponta no equipamento de destino.

À taxa-alvo de 50 mil documentos/s, a distribuição medida exigiria processar cerca de 40,53 milhões de palavras e 4,41 milhões de sentenças por segundo. Pela razão de tamanhos dos arquivos históricos, seriam 109,53 MB/s de entrada Parquet, 23,99 MB/s de saída e 265,77 MB/s de texto UTF-8 após descompressão. A escala de um bilhão corresponderia a aproximadamente 2,19 TB de entrada e 480 GB de saída, em unidades decimais. Replicação, cópias temporárias, armazenamento remoto e variações de compressão podem alterar esses requisitos.

## Limitações e recomendações

1. **Uso imediato.** Fixe o executável, o conjunto de modelos e o índice. Em partições representativas do destino, valide primeiro a igualdade de resultados com e sem índice e com a quantidade de placas escolhida. Para retomada, mantenha um manifesto de hashes e contagens por partição completa. Evite dividir textos longos entre arquivos.
2. **Limite da equivalência.** A comparação exige a saída original com cinco casas. Permanecem os riscos de entradas nunca observadas, casos próximos de arredondamento e escolhas de posto em matrizes mal condicionadas. Para revisões do compilador, biblioteca numérica, léxico ou arquitetura, repita o painel reservado, os casos de precisão e a verificação com `--span-solver reference`. As sete métricas fora de `core` não foram objeto desta fase.
3. **Tamanho e memória.** As distribuições de tamanho devem acompanhar qualquer taxa publicada. Um único documento extremo pode dominar o lote. O custo de operações entre pares de sentenças cresce quadraticamente em casos gerais. Os limites de memória e representação do Arrow, do ICU e das rotinas de álgebra linear continuam valendo. O motor rejeita UTF-8 inválido e entradas acima do limite interno de comprimento. O processo não corta o texto para contornar esses limites.
4. **Escala sustentada.** Para uma DGX, repetir os ensaios em uma e duas regiões NUMA, com afinidade de CPU e GPU, um fluxo por região e um arquivo de saída por partição. Medir 1, 2, 4 e 8 placas, custo de comunicação, armazenamento persistente e cauda dos lotes. Comparar com CPU isolada antes de reservar todas as placas. A primeira campanha em hardware de destino deve incluir ensaios de várias horas e um novo painel independente com a distribuição efetiva do corpus.
