# Guia do perfil core

O perfil `core` calcula as [145 métricas](../tools/core) locais que dispensam LX-Parser e MaltParser. A lista é fixa. Uma linha representa um documento inteiro. O motor não amostra parágrafos, não corta sentenças e não substitui documentos por resultados de uma execução anterior.

Para esta revisão, use os [controles corrigidos](CONTROLES.md), a referência NILC-Metrix `a0d1f26` e o [protocolo com saídas próprias para cada versão](BENCHMARK_CORRECOES.md). Gere outro índice após atualizar os recursos. O modo adaptativo acelera a projeção LSA. Para uma validação conservadora, use `--span-solver reference`.

As campanhas históricas da [fase 2](../reports/phase2/RELATORIO.md) usaram o NILC-Metrix `5416e430747530e0054a45259329a306d37c8b69`, os recursos daquele experimento e o ambiente de [tools/env.sh](../tools/env.sh). As tabelas dessa fase se referem aos executáveis e às definições da época.

## 1. Compilar

Os comandos usam Bash na raiz do repositório e um diretório de trabalho privado. Defina `D` como caminho absoluto para os recursos já preparados, `S` como diretório que contém `nilc` e `bundle/tools` e `PY` como caminho para um Python com NumPy e PyArrow 21. Para recriar os recursos do zero, siga a [preparação local](../README.md#preparação-local). A exportação de modelos e a validação contra o original usam Docker. A extração pela CLI usa as bibliotecas nativas.

```bash
source tools/env.sh
export Q="$D/phase2"
JOBS=4 bash tools/phase2/build.sh -DNILC_GPU_ARCHS=89
"$Q/build/nilc-cpp" --help
```

Para uma máquina sem CUDA, use `bash tools/phase2/build.sh -DNILC_CUDA=OFF`. A compilação de CPU usa C++23, OpenMP, ICU, PCRE2, json-c, KenLM 0.3.0 e as versões LP64 de BLAS e LAPACK do contêiner. Recompile no processador de destino por causa de `-march=native`. O código CUDA usa C++20 e desativa contração implícita de multiplicação e soma. O script aceita os caminhos absolutos `CUDACXX` e `CUDAHOSTCXX`. Os padrões locais são NVCC 13.1 e G++ 13, com o compilador C++ do sistema para o restante do projeto. Escolha a arquitetura apropriada para o dispositivo. Use uma árvore de compilação distinta ao mudar de toolchain.

A compilação gera cópias privadas dos cabeçalhos CUDA que exigem compatibilidade com a glibc local e dos fontes KenLM necessários. O [adaptador de compilação](../cmake/KenLM.cmake) seleciona os carregamentos portáveis de tokens e explicita o alinhamento de quatro bytes na tabela serializada de bigramas. O arquivo do modelo e a árvore original continuam intactos.

## 2. Escolher os recursos e preparar o índice

A ordem das leituras no PostgreSQL importa. Consultas `LIMIT 1` sem ordenação do NILC-Metrix podem mudar de resultado com o plano de execução. Para reproduzir a versão exportada após manutenção, use um banco de referência isolado, restaurado por `tools/db.sh`, sem extrações simultâneas durante a manutenção. Execute este bloco uma vez em uma área nova que já contenha `$D/models`.

```bash
docker exec nilccppdb psql -v ON_ERROR_STOP=1 -U cohmetrix \
  -c 'VACUUM ANALYZE delaf_words, delaf_nouns, delaf_verbs'
bash tools/phase2/snapshot.sh
export MODELS="$Q/models-vacuum"
export INDEX="$MODELS/core.idx"
"$Q/build/nilc-cpp" index --models "$MODELS" --output "$INDEX"
```

**Para reproduzir os números da fase 2, use a captura posterior à manutenção e confira o manifesto [resources.sha256](../reports/phase2/resources.sha256).** Com o mesmo binário e 64 threads, trocar somente os recursos mudou [34 métricas em 931.180 de 1 milhão de textos](../reports/phase2/snapshot-million.json). Registrar apenas a revisão do código não identifica a versão dos resultados.

O script verifica as escolhas de entradas ambíguas e usa links para os recursos inalterados. Mantenha os arquivos de destino disponíveis. Os hashes da captura usada na validação estão em [snapshot.txt](../reports/phase2/snapshot.txt). Em produção sem banco, basta apontar `MODELS` para a cópia congelada. Para o léxico histórico da fase 1, use `MODELS="$D/models"` e um índice separado, como `INDEX="$Q/models/core.idx"`, após criar o diretório `$Q/models`. Um índice novo é opcional. Sem `--index`, a CLI monta as tabelas em memória. Com a opção, a CLI recusa índices incompatíveis ou danificados. Nunca troque o conjunto de modelos entre as duas versões de uma comparação.

Confira os arquivos locais com os manifestos da campanha. O segundo comando inclui o índice gerado nesta máquina. Se o índice regenerado tiver outra assinatura, valide o conjunto de modelos separadamente e compare a saída com e sem o índice antes de utilizá-lo.

```bash
(cd "$D/models" && sha256sum --check -) < reports/models.sha256
(cd "$Q/models-vacuum" && sha256sum --check -) < reports/phase2/resources.sha256
```

## 3. Processar uma partição

A entrada é Parquet com `document_id` e `text` do tipo Arrow `string` UTF-8 sem nulos. A ordem física das duas colunas é livre. As outras colunas de entrada são ignoradas. O programa mantém a ordem das linhas. Use identificadores únicos para a auditoria. Cada saída contém o identificador e as 145 colunas `double` em ordem alfabética. Escolha um destino novo em um sistema de arquivos que suporte links físicos.

```bash
cli="$Q/build/nilc-cpp"
input="$D/data/p2oracle.parquet"
"$cli" extract --profile core --input "$input" --output "$Q/out/parte-cpu.parquet" \
  --models "$MODELS" --index "$INDEX" --threads 8
"$cli" extract --profile core --input "$input" --output "$Q/out/parte-gpu.parquet" \
  --models "$MODELS" --index "$INDEX" --threads 16 --devices 0,1
```

Na ausência de `--devices`, o cálculo ocorre na CPU. Os números das placas seguem a enumeração CUDA visível ao processo. Cada GPU selecionada recebe uma réplica das tabelas. Reserve somente placas disponíveis. A CLI aceita `--threads`, `--batch-size` entre 1 e 8.192 e `--prefetch 0|1`. Os padrões do perfil core são 8 threads, 8.192 documentos e sobreposição de leitura e escrita. Reduzir o lote limita a quantidade de documentos residentes ao mesmo tempo. O lote não estabelece um teto para o tamanho de um texto. Há consumo adicional para vetores, prefixos, contextos CUDA e o arquivo de saída.

Para bilhões de documentos, divida o corpus em arquivos independentes **entre documentos**. Publique um resultado por arquivo. O nome definitivo só aparece após o fechamento do Parquet e da saída. A CLI não substitui um arquivo existente. Na retomada, confira o hash do insumo, a versão do executável, os modelos, a ordem dos IDs e o número de linhas. Uma interrupção forçada pode deixar `.tmp.<pid>`, que não é resultado válido. Reinicie apenas partições sem saída completa. Não misture arquivos de campanhas diferentes. A API [Engine](../include/nilc/engine.hpp) permite manter o modelo vivo entre lotes. `process_dense` devolve a matriz em ordem de linhas, com os nomes das colunas separados.

## 4. Validar

```bash
ctest --test-dir "$Q/build" --output-on-failure
"$PY" tests/phase2_audit.py
"$PY" tests/core_stability.py --emit "$D/data/p2precision.parquet"
"$PY" tools/phase2/reference.py p2precision precision-ref --workers 2 --cpus 2-3
"$PY" tools/phase2/trial.py teste p2precision --against conferencia --freeze \
  --threads 4 --cpus 4-7 --models "$MODELS" --index "$INDEX" --batch 8192 --prefetch 1
"$PY" tools/phase2/signoff.py conferencia-py conferencia p2precision=precision-ref
"$PY" tools/phase2/trial.py direto p2precision --against conferencia \
  --threads 4 --cpus 4-7 --models "$MODELS" --index "$INDEX" \
  --span-solver reference --batch 1 --prefetch 0
```

Use nomes inéditos para os artefatos e afinidades compatíveis com a máquina. O CTest completo usa os dados de integração, os modelos da fase 1 e o diretório `$D/state`. Os testes de unidades sem modelos podem ser executados com `ctest --test-dir "$Q/build" -E 'integration|model-index|core-stability|core-api|language-equivalence'`. O script de referência usa a rede e o PostgreSQL privados de `tools/db.sh`. Ele pode retomar uma execução interrompida com `--resume` se os parâmetros, a entrada e a revisão forem idênticos. Ao terminar as referências, encerre apenas o banco temporário criado para a campanha com `docker stop nilccppdb`.

`--freeze` cria uma saída C++ para comparações posteriores e confere formato e ordem. Esse passo sozinho não certifica equivalência. O script [signoff.py](../tools/phase2/signoff.py) exige todos os IDs e as 145 métricas de cada execução original, recusa duplicação entre conjuntos e publica contagens por coluna em `reports/phase2`. As diferenças individuais permanecem em `$D/data/phase2`. Para usar vários conjuntos, acrescente pares `entrada=referencia`, cada um com um arquivo C++ correspondente em `$Q/out/conferencia-entrada`.

A aceitação exige igualdade dos números publicados pelo original com cinco casas. Não se usa tolerância absoluta ou relativa adicional. Um NaN só coincide com NaN. Um nulo é aceito no lugar de `ValueError` em mínimo ou máximo sem amostras, ou de `LinAlgError` em `lsa_span_mean` e `lsa_span_std`. Na API em memória, esses casos chegam como NaN. O cálculo direto resolve todos os prefixos com DGELSD. No modo adaptativo, QR incremental, testes de posto e reavaliações reduzem o custo. Os testes medem a concordância observada sem garantir que qualquer sistema quase singular de uma entrada futura tenha a mesma decisão de posto.

### Caracteres de controle e exceções do banco

Uma string válida pode conter U+0000. O motor conserva os bytes do texto e usa `nilc::is_query_error(valor)` para distinguir uma consulta que falharia no PostgreSQL de um NaN aritmético. A CLI grava nulo apenas nas colunas que dependem da consulta afetada. Os separadores U+001C a U+001F atuam como espaços na segmentação e na contagem de pontuação. O KenLM recebe os trechos originais.

Para validar as exceções do banco, gere um arquivo privado de evidências com a imagem do original e o mesmo banco. O [capturador](../tools/phase2/query_errors.py) registra o identificador, o hash do texto UTF-8 e a mensagem exata por métrica. O comparador exige também `ValueError` na referência e nulo no Parquet. A falta de comprovação de uma exceção de consulta causa divergência. As regras gerais para extremos indefinidos e sistemas singulares continuam válidas.

```bash
"$PY" tests/controls.py "$D/data/controle42.parquet"
"$PY" tools/phase2/reference.py controle42 controle42-py --workers 2 --cpus 2-3
NILC_REF_CPUS=2-3 bash tools/phase2/queries.sh erros42 controle42
"$PY" tools/phase2/trial.py caracteres controle42 --against caracteres --freeze \
  --threads 4 --cpus 4-7 --models "$MODELS" --index "$INDEX"
"$PY" tools/phase2/signoff.py caracteres-py caracteres controle42=controle42-py \
  --query-errors erros42
```

Para o corpus real, `"$PY" tools/phase2/control_cases.py "$D/data/controles.parquet" p2test p2million p2scale` seleciona os textos completos com esses caracteres. Substitua `controle42` pelos nomes de entrada desejados e use rótulos novos. A chamada `queries.sh` aceita várias entradas com IDs distintos. O [teste isolado da auditoria](../tests/phase2_audit.py) inclui trocas deliberadas de texto, coluna, mensagem e nulo por NaN.

## 5. Reproduzir o benchmark

```bash
bash tools/phase2/baseline.sh
REPEAT=3 bash tools/phase2/benchmark.sh ensaio p2oracle 8 2-9 0,1 p2stable
```

O primeiro comando recompila a árvore `c5ac1684b2584c2fe7d85ee14d5cec5bba1c8f31` numa pasta separada se o binário inicial ainda não existir. O histórico Git precisa conter essa revisão. O segundo executa o inicial, a CPU atual e as placas indicadas no mesmo arquivo usando as variáveis exportadas `MODELS` e `INDEX`. A referência `p2stable.ref` deve ser criada antes por `tools/phase2/reference.py p2oracle p2stable` usando o mesmo estado de banco. Forneça `""` no lugar de `0,1` para CPU apenas. Se o antigo e o novo divergirem, o script exige um resultado do Python para aceitar o novo. Os relatórios contêm somente agregados. A GPU é consultada antes da execução e monitorada durante o ensaio. A variável `GPU_LIMIT` controla o limite de MiB amostrados por dispositivo para ceder a placa. Não use resultados instrumentados por verificadores como medida de vazão.

### Origem dos resultados e retomada

Mantenha o arquivo `.origin.json` ao lado de cada resultado congelado por `trial.py --freeze` e de cada referência. O aceite em `signoff.py` verifica o conteúdo integral do Parquet de entrada, o perfil, a identidade do produtor e o conteúdo das duas saídas antes e depois da comparação. Um Parquet regravado, mesmo com os mesmos IDs, exige nova execução. Os manifestos locais incluem parâmetros, caminhos e hashes dos recursos. Preserve-os em área privada. Eles permitem detectar trocas acidentais, sem comprovar a autenticidade de arquivos recebidos de terceiros.

Para retomar, preserve juntos `.ref.tmp`, `.ref.tmp.origin.json` e `.ref.rows`. Repita a chamada de `reference.py` com `--resume` e os mesmos argumentos. Para campanhas `full`, use `tools/resume.py` com a mesma entrada, rótulo e número de processos. Uma linha final incompleta fica arquivada antes da retomada. Linhas completas sem registro correspondente, fragmentos antigos por rótulo e saídas sem manifesto exigem nova campanha. Mantenha a base restaurada sem alterações durante o ensaio. A identidade do arquivo de restauração não garante a imutabilidade do banco em execução.

Execute `"$PY" tests/artifacts.py -v` para verificar concorrência, interrupções, troca de texto, alteração de recursos e retomada.

O utilitário [trial.py](../tools/phase2/trial.py) também executa ensaios individuais. Ele cronometra o processo inteiro, registra tempos de CPU e pico de RSS e valida todas as colunas, a ordem dos IDs, os NaNs e a máscara de nulos. `rate` inclui a inicialização e a saída. `loaded_rate` usa o relógio interno após a carga. A amostragem das placas ocorre aproximadamente a cada 250 ms e pode perder picos curtos. Os resultados por execução ficam em `$Q/state/trials.csv`. O arquivo público `<etiqueta>-experiments.csv` inclui a configuração, hashes e a quantidade comparada. `compared=0` identifica a criação de um controle. Um mesmo documento processado em várias configurações não acrescenta cobertura independente.

Para refazer as amostras privadas, use a sequência de preparação da fase 1 e `tools/sample.py` com `--phase2`, `--scale` e `--million` nessa ordem, cada uma em seu próprio comando. São necessários o corpus e os caminhos em [tools/sample.py](../tools/sample.py). Consulte os hashes em [folds.txt](../reports/phase2/folds.txt), [scale.txt](../reports/phase2/scale.txt) e [million.txt](../reports/phase2/million.txt). O repositório não redistribui os textos nem os modelos de terceiros.

Para calcular as medianas a partir dos agregados públicos, basta Python 3.10 ou superior. O primeiro comando usa a seleção publicada. O segundo usa os dados locais criados com o prefixo `ensaio` do exemplo anterior.

```bash
python3 tools/phase2/benchmarks.py --output /tmp/nilc-medicoes.csv
cmp reports/phase2/benchmarks.csv /tmp/nilc-medicoes.csv
python3 tools/phase2/benchmarks.py --prefix ensaio \
  --experiments reports/phase2/ensaio-experiments.csv --output "$Q/state/ensaio-medianas.csv"
```

O agrupamento separa os binários, os índices, o conjunto de entrada, as opções, a afinidade e o controle de equivalência. O script recusa amostragem de instruções, verificadores internos ou divergências nas medições selecionadas. O pico de RSS é o maior de todas as repetições. O pico de memória de GPU é o maior valor em uma placa, incluindo o contexto e a memória já ocupada. A utilização é a média entre as amostras de todas as placas selecionadas, seguida da mediana entre as execuções. A potência é somada entre as placas de cada amostra. Os intervalos de trabalhadores incluem espera e podem se sobrepor. `run_check_wall` está dentro de `batch_work`.

O [teste da auditoria](../tests/phase2_audit.py) usa apenas dados sintéticos e um diretório temporário. Ele confere a rejeição de diferenças de um ULP, falhas no esquema, IDs ausentes ou repetidos, sobreposição entre amostras, ordem alterada, NaN trocado por nulo e exceções inesperadas. O [controle dos conjuntos](../tools/phase2/fold_audit.py) relê os bytes UTF-8 dos seis arquivos principais, exige unicidade global dos IDs e dos hashes de texto e verifica a origem dos cinco recortes da campanha. Este último requer as partições privadas já preparadas, incluindo as amostras de diagnóstico.

### Comparação em grande escala

Para um conjunto grande sem uma referência Python integral, congele os dois resultados com o mesmo léxico e envie os documentos alterados ao original. O exemplo usa a exportação após manutenção, outro prefixo de ensaio e a topologia da máquina local. Inicie o banco de referência como na seção 2. Se não houver alterações, `changes.py` informa zero documentos e as duas chamadas seguintes que dependem do recorte são dispensáveis.

```bash
export MODELS="$Q/models-vacuum" INDEX="$Q/models-vacuum/core.idx"
args=(p2million --models "$MODELS" --batch 8192 --prefetch 1)
workers=(--threads 20 --cpus 8-27)
"$PY" tools/phase2/trial.py escala-base "${args[@]}" "${workers[@]}" \
  --exe "$Q/bin/baseline" --against escala-base --freeze
"$PY" tools/phase2/trial.py escala-nova "${args[@]}" "${workers[@]}" \
  --index "$INDEX" --against escala-nova --freeze
"$PY" tools/phase2/changes.py mudancas escala-base escala-nova p2million
"$PY" tools/phase2/reference.py mudancas mudancas-py --workers 6 --cpus 2-7 --long-first
NILC_REF_CPUS=2-7 bash tools/phase2/queries.sh mudancas-sql mudancas
"$PY" tools/phase2/audit_changes.py escala-delta p2million \
  escala-base escala-nova mudancas mudancas-py --query-errors mudancas-sql
```

Para repetir o ensaio de CPU, execute a primeira chamada abaixo. As repetições CUDA utilizam 64 CPUs lógicas e devem ocorrer na ausência de outras cargas relevantes. Em máquinas compartilhadas, restrinja a afinidade e a lista de placas aos recursos disponíveis. Confira o limite de uso por placa. No equipamento de teste, as placas com mais de 512 MiB já alocados são recusadas antes da inicialização.

```bash
"$PY" tools/phase2/trial.py escala-cpu20 "${args[@]}" "${workers[@]}" \
  --index "$INDEX" --against escala-nova --repeat 3
for devices in 0 0,1 0,1,2,3; do
  "$PY" tools/phase2/trial.py escala-gpu "${args[@]}" --threads 64 --cpus 0-63 \
    --index "$INDEX" --against escala-nova --devices "$devices" --gpu-limit 4300 --repeat 3
done
"$PY" tools/phase2/archive.py --prefix escala
"$PY" tools/phase2/benchmarks.py --prefix escala \
  --experiments reports/phase2/escala-experiments.csv --output "$Q/state/escala.csv"
```

Para alternar as configurações entre rodadas, retire `--repeat 3` e execute a sequência três vezes, invertendo a ordem na segunda. O arquivo de cada ensaio recebe uma marca de tempo única. A coincidência entre versões do C++ é um teste de regressão. Erros comuns às duas versões só podem ser identificados com uma referência independente. Por isso, use também a conferência integral do Python da seção 4 em amostras reservadas.

### Repetir a matriz da estação

O [executor da matriz](../tools/phase2/matrix.py) usa os 32 núcleos, seus irmãos SMT e quatro placas. O procedimento pressupõe que os dispositivos e as CPUs 0 a 63 estejam disponíveis. Inspecione os comandos com `--dry-run`. Para máquinas compartilhadas com outras cargas, prefira os ensaios pontuais com afinidade restrita da seção anterior.

Cada painel executa três rodadas com inversão da ordem na segunda. O controle precisa existir em `$Q/out/PREFIXO-CONJUNTO`. Para gerá-lo, use `trial.py` com `--freeze`, o mesmo índice e o mesmo conjunto de modelos do painel. A primeira rodada preserva os arquivos de saída. As outras comparam as 145 colunas e os IDs antes de liberar espaço. O painel `million` usa o índice histórico e 20 ou 64 trabalhadores. O painel `scale` acrescenta 8, 16 e 32 trabalhadores. O painel `vacuum` usa 64 trabalhadores com o índice da captura posterior. O par de 20 trabalhadores dessa captura foi medido separadamente nas CPUs 2 a 21.

```bash
# Os controles da campanha são production para o histórico e release para o posterior.
"$PY" tools/phase2/matrix.py million --prefix replica --against production --dry-run
"$PY" tools/phase2/matrix.py scale --prefix replica --against production --dry-run
"$PY" tools/phase2/matrix.py vacuum --prefix replica --against release --dry-run
```

Retire `--dry-run` para medir. Em seguida use `archive.py --prefix replica` e `benchmarks.py --prefix replica` com as opções de arquivo da seção 5. Para uma auditoria das alterações no arquivo completo, `audit_changes.py --all-replay` compara também os campos inalterados nas linhas selecionadas. O utilitário [replay_reference.py](../tools/phase2/replay_reference.py) reúne registros JSONL originais já existentes quando os IDs e os textos são idênticos. Use somente referências do mesmo ambiente e da mesma captura do banco.

Para conferir o ganho na capacidade máxima de CPU aceita pelo binário antigo, use 32 trabalhadores e os 32 núcleos físicos de `p2scale`. Este exemplo parte de uma cópia nova do controle histórico inicial. Na campanha a primeira medição já havia produzido o controle `init-p2scale`. As três repetições a 32 núcleos usam esse controle para detectar mudanças entre execuções do próprio binário antigo.

```bash
"$PY" tools/phase2/trial.py referencia20 p2scale --exe "$Q/bin/baseline" \
  --threads 20 --cpus 8-27 --models "$D/models" --batch 8192 --prefetch 1 \
  --against referencia20 --freeze
"$PY" tools/phase2/trial.py replica-base32 p2scale --exe "$Q/bin/baseline" \
  --threads 32 --cpus 0-31 --models "$D/models" --batch 8192 --prefetch 1 \
  --against referencia20 --repeat 3
```

Para a matriz atual, use um controle separado, gerado pela versão atual com o mesmo léxico, e faça a auditoria das diferenças com o original. A coluna `reference` identifica o alvo da comparação automática. A concordância de um binário com ele próprio em diferentes números de threads estabelece determinismo nesse teste.

### Conferir as projeções e o gráfico

Com os CSV do repositório, `python3 tests/release_report.py` confere a consistência dos painéis e a reprodução de `benchmarks.csv` e `projections.csv` em uma pasta temporária. A geração direta aceita caminhos novos para a saída. O gráfico usa Matplotlib 3.11.1. As tabelas numéricas usam somente a biblioteca padrão.

```bash
python3 tools/phase2/projections.py --output /tmp/nilc-projecoes.csv
cmp reports/phase2/projections.csv /tmp/nilc-projecoes.csv
"$PY" tools/phase2/plot.py --output /tmp/nilc-vazao.png
```

Por padrão, o cálculo dos cenários DGX usa a melhor mediana de máquina inteira sobre o milhão com o léxico do Python. A opção `--model-set historical` permite refazer a análise usando apenas o léxico anterior como origem das projeções. As linhas locais identificam a captura de cada medição.

A versão em [HTML](../reports/phase2/RELATORIO.html) permite navegar no relatório e imprimir diretamente do navegador. Mantenha `throughput.png` ao lado do HTML. Para regenerar a apresentação a partir do Markdown com Pandoc 3.7, execute na raiz do projeto o comando abaixo.

```bash
pandoc -f gfm -t html5 --section-divs --toc --toc-depth=1 \
  --shift-heading-level-by=-1 --wrap=none --template=tools/phase2/report.template.html \
  -o reports/phase2/RELATORIO.html reports/phase2/RELATORIO.md
```

## 6. Repetir as verificações de memória

Em uma árvore de build distinta, é possível executar as provas de CPU com AddressSanitizer e UBSan. Os dois conjuntos de testes dependem dos mesmos recursos. Para a verificação de CUDA, reserve um dispositivo livre, defina o conjunto de CPUs permitido e prepare primeiro um controle de CPU para `edge`.

```bash
Q="$D/phase2/asan" JOBS=2 bash tools/phase2/build.sh -DNILC_CUDA=OFF \
  '-DCMAKE_CXX_FLAGS_RELEASE=-O1 -g1 -DNDEBUG -fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all'
ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=print_stacktrace=1 \
  ctest --test-dir "$D/phase2/asan/build" --output-on-failure
"$PY" tools/phase2/trial.py controle edge --threads 4 --cpus 2-5 \
  --against checked --freeze --models "$D/models"
export NILC_TEST_CPUS=2-5
for tool in memcheck initcheck synccheck racecheck; do
  bash tools/phase2/sanitize_gpu.sh "$Q/build/nilc-cpp" 0 edge "$tool"
done
"$Q/build/test-api" "$D/models" 0
```

O teste `core-api` compara a representação densa à representação com mapas da biblioteca, exercita vistas de texto sem terminador no fim do intervalo, lotes vazios e permutados, recriação do motor e troca do número de threads. Com um dispositivo informado, o segundo motor usa CUDA. No teste com a GPU, a pontuação do primeiro motor em CPU é o controle interno.
