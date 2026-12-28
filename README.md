# NILC-CPP

**Esta revisão altera resultados linguísticos.** O [relatório de validação](reports/validation/README.md) reúne as [33 issues e seus testes](reports/validation/REVISAO.md), o [impacto no Corpus Carolina](reports/validation/CENSO.md), a [comparação com o NILC-Metrix](reports/validation/PYTHON.md) e as [medições de desempenho](reports/validation/DESEMPENHO.md). Para comparar textos, recalcule os escores com uma mesma versão do motor e dos recursos. Consulte os [controles e as instruções de exportação](docs/CONTROLES.md) e gere um índice novo.

Biblioteca C++23 e CLI para extrair métricas linguísticas do português de documentos Parquet. O NILC-CPP reimplementa métricas do NILC-Metrix, sistema descrito por [Leal et al. (2024)](https://doi.org/10.1007/s10579-023-09693-w) e adotado como referência para a validação dos resultados. O perfil padrão `full` calcula as 152 métricas locais de `no_palavras_metrics`. O perfil `core` calcula 145, omitindo as sete que dependem do LX-Parser e do MaltParser. As listas estão em [tools/profile](tools/profile) e [tools/core](tools/core). O [catálogo](reports/catalog.csv) também identifica as 48 métricas externas dependentes de PALAVRAS.

Para grandes volumes, consulte o [guia do perfil core](docs/CORE.md), o relatório da fase 2 em [PDF](reports/phase2/RELATORIO.pdf), [HTML](reports/phase2/RELATORIO.html) ou [Markdown](reports/phase2/RELATORIO.md) e o [diário de validação e desempenho](reports/phase2/PROGRESSO.md). Modelos, textos e saídas individuais ficam no diretório privado de trabalho.

## macOS em Apple Silicon

A [compilação nativa ARM64](docs/MACOS.md) usa Apple Clang, OpenMP e Netlib. Com modelos já exportados, a biblioteca e a CLI executam os perfis `core` e `full` sem Docker. Para analisar um texto diretamente pelo terminal, consulte o [exemplo da API](examples/text.cpp). As instruções de preparação e medição abaixo descrevem o ambiente Linux.

Para comparar esta revisão e a anterior no Linux ou no Mac, use o [protocolo de medições pareadas](docs/BENCHMARK_CORRECOES.md). Ele verifica o resultado esperado de cada versão antes de aceitar os tempos. O [protocolo do porte](docs/BENCHMARK_LINUX.md) pressupõe saídas iguais. Os resultados históricos a seguir antecedem o porte.

## Resultado da fase 2

Esses resultados antecedem a revisão das métricas. As ferramentas, os modelos e as escolhas de lemas, frequências e demonstrativos da comparação atual são descritos no [protocolo do Carolina](docs/CAROLINA.md).

Na captura do léxico posterior à manutenção, as 145 métricas coincidiram com o NILC-Metrix em [60.139 textos reais](reports/phase2/extended.json) e [77 casos sintéticos](reports/phase2/synthetic-final.json). A correspondência é empírica e exige os mesmos recursos em ambas as implementações. Consulte as [contagens por métrica](reports/phase2/extended.csv) e os [tempos de ponta a ponta](reports/phase2/benchmarks.csv).

Para conferir as tabelas e os vínculos do relatório sem o corpus, execute `python3 tests/release_report.py`. A validação linguística e as medições na própria máquina estão documentadas no [guia de reprodução](docs/CORE.md).

## Início rápido para core

No Linux, faça a [preparação local](#preparação-local) e execute na raiz do repositório. Use `D` apontando para a pasta privada da revisão corrigida. O exemplo cria um índice novo e guarda o Parquet na mesma pasta de execução. No Mac, siga o [roteiro nativo](docs/MACOS.md#processar-parquet).

```bash
source tools/env.sh
run=$(mktemp -d "$D/build/core-XXXXXXXX")
"$D/build/nilc-cpp" index --models "$D/models" --output "$run/core.idx"
"$D/build/nilc-cpp" extract --profile core --threads 8 \
  --input "$D/data/official.parquet" --output "$run/exemplo-core.parquet" \
  --models "$D/models" --index "$run/core.idx"
```

Para CUDA, compile com `-DNILC_CUDA=ON -DNILC_GPU_ARCHS=89` no hardware local, ajustando a arquitetura para o destino. Acrescente, por exemplo, `--devices 0,1` à extração. O perfil core ativa os caminhos otimizados sem exigir variáveis experimentais. O parâmetro `--span-solver reference` força a resolução direta de todos os prefixos LSA para auditoria.

## Extração

Executar da raiz. Cada entrada contém duas colunas UTF-8 não nulas, `document_id` e `text`. O programa preserva os identificadores e a ordem de entrada. Escolher um novo destino por partição. O sistema de arquivos precisa permitir links físicos. A CLI publica o resultado após fechar o Parquet inteiro e recusa sobrescrita.

```bash
source tools/env.sh
"$D/build/nilc-cpp" extract --input "$D/data/official.parquet" \
  --output "$D/data/example.parquet" --models "$D/models" \
  --threads 8 --profile full --batch-size 2048 --prefetch 0
```

Em `full`, os padrões são 2.048 documentos por lote e `--prefetch 0`. Em `core`, são 8.192 e `--prefetch 1`, com leitura e escrita sobrepostas à computação. A saída padrão informa total de documentos, segundos internos e documentos por segundo. Defina `NILC_TIMING=1` para registrar tempos por componente e progresso em stderr. Os tempos de trabalhadores somam intervalos simultâneos. Os diagnósticos NILC_TRACE, NILC_LX e NILC_MALT podem conter texto. Só os ative com uma thread e redirecionamento privado.

A API pública é [nilc/engine.hpp](include/nilc/engine.hpp). Crie uma instância por processo e reutilize-a entre lotes. A configuração de threads da biblioteca segue o OpenMP. As colunas de métricas são double. Quando a referência isolada falha em extremos de distribuições vazias, a CLI grava nulo. A API usa NaN para esses campos.

As proporções por sentença de verbos, substantivos, adjetivos, advérbios, pronomes e palavras de conteúdo usam como divisor o número de palavras, excluindo a pontuação. Uma sentença com palavras sem ocorrências da classe contribui com zero. Sentenças sem palavras só ficam fora dessas seis séries. Se não restar sentença elegível, os 18 mínimos, máximos e desvios populacionais recebem nulo no Parquet e `missing` no exemplo `nilc-text`. Na API, `nilc::is_missing` distingue esse valor de uma falha de consulta ou de análise sintática. O NILC-Metrix corrigido atribui zero nesse caso.

O padrão de `oblique_pronouns_ratio` segue o NILC-Metrix corrigido e mantém “se”. Para reproduzir o [experimento com oblíquos](docs/PRONOMES.md), acrescente `--experimental-obliques mesoclisis`, `--experimental-obliques infinitive` ou `--experimental-obliques both` a `extract`. Registre a opção junto com a saída. Ela altera a interpretação de uma coluna sem mudar seu nome. A biblioteca oferece as mesmas variantes por instância no último argumento da sobrecarga de seis parâmetros de `nilc::Engine`, do tipo `nilc::ExperimentalObliques`. O construtor original mantém o experimento desativado.

## Preparação local

O DELAF passou a usar a classe contextual e [uma regra de desempate reproduzível](docs/LEMAS.md). Refaça os três recursos com `bash tools/delaf.sh "$D/models"` no diretório da nova execução e use a mesma política na tabela nominal e na de hiperônimos. Os scripts de preparação já incluem a exportação.

O arquivo `brwac.tsv` deve ser refeito por `tools/lexical.sh` a partir das contagens brutas. O exportador soma as variantes da forma e da classe em minúsculas antes de calcular o logaritmo da frequência por bilhão. A primeira linha identifica a versão e o total de ocorrências. Os logaritmos arredondados da versão antiga são insuficientes para recuperar as somas.

Para esta revisão, gere os recursos em outro diretório e reconstrua o índice opcional. A [consulta de frequência](tools/frequencies.sql) escolhe o maior ID por grafia, preservando o resultado histórico da exportação em ordem crescente de ID. O NILC-Metrix corrigido escolhe o menor ID. Das 724.883 grafias, 36 têm valores conflitantes e a fonte não permite escolher a contagem mais representativa. A biblioteca recusa tabelas `freq.tsv` com duplicatas e índices da versão anterior.

O roteiro de preparação para Linux x86-64 usa GCC com suporte a C++23, CMake, Ninja, OpenMP, ICU, PCRE2, json-c, JDK, Docker, unzip, curl e as bibliotecas nativas Arrow e Parquet 21 do PyArrow. Recompile no destino devido a `-march=native`. O executável utiliza KenLM 0.3.0 e BLAS/LAPACK extraídos da imagem de referência. Não depende de Python, Java nem PostgreSQL em produção. Para a revisão corrigida, use [NILC-Metrix a0d1f26](https://github.com/galdutro13/nilcmetrix/tree/a0d1f264e12a2d1ae668ac39283bf40702597a84) e os recursos correspondentes. O checkout `5416e43` e a [captura de léxico da fase 2](docs/CORE.md#2-escolher-os-recursos-e-preparar-o-índice) pertencem às campanhas históricas. Trate os modelos como entrada de confiança.

Ajustar as variáveis de ambiente de [tools/env.sh](tools/env.sh). D aponta para um diretório privado, S para o diretório que contém nilc e bundle/tools e P para a PoC e seu ambiente virtual. Usar um D separado para uma nova campanha. Evitar iniciar outro banco se nilccppdb já estiver ativo.

```bash
source tools/env.sh
test "$(git -C "$N" rev-parse HEAD)" = a0d1f264e12a2d1ae668ac39283bf40702597a84
bash tools/db.sh
bash tools/resources.sh
bash tools/lexical.sh
bash tools/semantic.sh
bash tools/malt.sh
bash tools/lx.sh
bash tools/kenlm.sh
"$PY" tools/validation/export_check.py "$D/models" "$D/state/export.sha256"
bash tools/lapack.sh
bash tools/build.sh -DNILC_CUDA=OFF
"$PY" tools/sample.py
"$PY" tools/sample.py --holdout
bash tools/oracle.sh official
(cd "$D/models" && sha256sum --check "$D/state/export.sha256")
NILC_CLI="$D/build/nilc-cpp" "$PY" tests/integration.py
```

O [controle da nova exportação](docs/CONTROLES.md#reconstrução-dos-recursos-a-partir-da-referência-corrigida) verifica os 21 arquivos e registra os hashes locais. Guarde esse manifesto com os resultados. Para conferir o pacote B congelado e os nove arquivos de dados de `reports/folds.txt`, execute `bash tools/verify.sh`. O manifesto `reports/models.sha256` pertence à primeira fase.

A amostragem depende do corpus e dos caminhos em `tools/sample.py`. A integração testa os dois perfis, permutação física das colunas, diferentes lotes e threads, prefetch, entradas inválidas e proteção contra sobrescrita. Encerre o banco temporário com `docker stop nilccppdb` depois de terminar todos os oráculos.

## CUDA e ensaios da primeira fase

`bash tools/cuda.sh` compila os kernels com NVCC 13.1, C++20 e alvo sm_89. O script ajusta duas declarações de rsqrt em uma cópia privada dos headers para a glibc local. A parte hospedeira continua em C++23. A CLI só aciona GPU se fornecido `--devices 0` ou uma lista como `--devices 0,1`. Com GPUs disponíveis, `bash tools/gpu-test.sh 0 official full 4` verifica ocupação, executa e compara com a referência. O código de saída 77 sinaliza dispositivo ocupado.

## Campanha e retomada

```bash
source tools/env.sh
bash tools/status.sh
# Iniciar apenas se não houver campanha da mesma partição
bash tools/campaign.sh validation reserve 12
# Apenas em caso de interrupção da referência
"$PY" tools/resume.py reserve validation 12
# Em uma partição com referência completa
file=$(bash tools/bench.sh reserve full 10 --prefetch 1)
"$PY" tools/metrics.py validation.ref "$(basename "$file")" full
```

O perfil completo usa a API original. A comparação por ID verifica cada par documento–métrica e publica apenas contagens e máximos agregados. O cronômetro da campanha é cumulativo. O histórico de retomada está em D/state. As limitações de memória da análise sintática são descritas no relatório.

Para executar a suíte de regressão de caracteres especiais, com o banco ativo, use `"$PY" tools/regression.py`, `bash tools/oracle.sh unicode full 2`, `out=$(bash tools/bench.sh unicode full 2)` e `"$PY" tools/metrics.py unicode.ref "$(basename "$out")" unicode`. Para medir escalabilidade em uma ordem pseudoaleatória fixa, use `"$PY" tools/scale.py escala --size 256 --repeat 3`. A ferramenta verifica conteúdo e ordem das colunas e das linhas entre as configurações, registra um hash do executável e permite retomar ensaios com o mesmo binário. Use uma etiqueta diferente para cada nova configuração de campanha.

## Auditoria de constituintes

No perfil full, `--audit 1` acrescenta três colunas de diagnóstico do tipo uint32 ao final do Parquet. `lx_max_tokens` informa o maior comprimento da entrada do LX, que preserva cada token Penn da sentença e aplica os escapes PTB uma única vez, sem o marcador de fronteira. `lx_omitted` conta sentenças omitidas por exceder a capacidade padrão de 700 posições contando a fronteira e `lx_trees` informa o total de árvores usadas. A API recebe opcionalmente um vetor de `nilc::Diagnostics`, que também informa as quantidades de árvores incompletas (`lx_incomplete`) e falhas de dependência (`dep_incomplete`).

Se uma sentença exceder a capacidade ou a árvore não cobrir todos os tokens em ordem, o documento perde os seis resultados do LX. Falhas locais do Malt ou do OpenNLP invalidam somente `dep_distance`. Os resultados comprometidos recebem nulo no Parquet, `syntax_error` no exemplo `nilc-text` e um valor reconhecido por `nilc::is_syntax_error` na biblioteca. A CLI informa em stderr a linha (contada de 1) e o tipo de falha mesmo sem `--audit`. O texto vazio não representa uma falha de análise.

Defina `NILC_STRICT_LX=1` para recusar o lote em qualquer dessas falhas sintáticas. Arquivos sintáticos truncados, índices inválidos ou pesos incompatíveis com os modelos fixados impedem a inicialização de `full`. O perfil `core` dispensa esses arquivos. A validação estrutural complementa a conferência dos hashes dos recursos.

Defina `NILC_EXTENDED_LX=1` para aumentar a capacidade a 730 posições. A opção pode recuperar sentenças válidas e também incluir árvores que o original omitiu. O limite padrão de 700 foi escolhido nos ensaios históricos, anteriores à validação de cobertura. O comportamento da referência com memória insuficiente varia por documento.

## Resultados e reprodução da primeira fase

O [relatório de full](reports/RELATORIO.md) distingue o primeiro teste independente, reexecuções após correções, controles com configuração alterada e projeções. A primeira fase não obteve equivalência integral. Consulte também as [decisões](docs/DECISOES.md) e o [diário original](reports/progress.tsv). Para uma campanha nova, use diretório privado separado e recrie os recursos e as duas etapas de amostragem indicadas acima. Os tempos dos ensaios históricos foram obtidos com o binário congelado antes dos ajustes da folha vazia e da capacidade do gráfico. O script tools/locked.sh exige esse binário para preservar o protocolo. Para validar o binário atual em outro ambiente, use a mesma partição tanto no extrator quanto na referência.

Os scripts de ensaio usam caminhos locais, afinidade de CPU e um diretório com arquivos temporários. Os dados e modelos de terceiros são necessários e não são distribuídos com o código. Para retomar, consultar o último registro do diário e verificar a existência dos arquivos de saída antes de iniciar novos escritores.
