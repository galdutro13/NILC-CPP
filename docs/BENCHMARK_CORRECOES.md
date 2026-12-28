# Comparar desempenho entre duas versões com resultados distintos

Este ensaio compara a versão anterior [9982d77](https://github.com/galdutro13/NILC-CPP/tree/9982d77) com duas revisões corrigidas. A primeira campanha usou [6aff89b](https://github.com/galdutro13/NILC-CPP/tree/6aff89b1a5511c6986b7dd728c353f0b1b250914). O [primeiro plano de revalidação](../reports/validation/performance/revalidacao.json) previa medir [ccebc8b](https://github.com/galdutro13/NILC-CPP/commit/ccebc8bde6175b71f1147f861be804eab9db1765) após a mudança de U+180E. Antes de iniciar essas medições, a correção da entrada do LX motivou a [atualização do plano](../reports/validation/performance/revalidacao-lx.json) para [6a15be2](https://github.com/galdutro13/NILC-CPP/commit/6a15be29ca78c7ed45408cf3d10ab47f9cb7164a). As 55 condições, os 550 pares, a ordem das configurações e os critérios foram preservados. Os valores esperados de B foram congelados em [22a1704](https://github.com/galdutro13/NILC-CPP/tree/22a1704), antes dos dois ajustes de arredondamento. O painel principal foi [revalidado](CAROLINA.md) e cada aquecimento e repetição da CLI e da biblioteca precisa ainda reproduzir as saídas correspondentes nos painéis de desempenho. O [ensaio Linux para programas equivalentes](BENCHMARK_LINUX.md) continua disponível. Aqui os dois lados têm controles independentes e uma máscara verificada das diferenças entre eles.

A [análise das medições](../reports/validation/DESEMPENHO.md) separa os resultados da versão final dos ensaios de diagnóstico. Os registros de desenvolvimento estão identificados pelo código exato de cada candidata. Para reproduzir a calibração inicial, use [96b2be6](https://github.com/galdutro13/NILC-CPP/tree/96b2be6) em B e o coletor de [ecd31b5](https://github.com/galdutro13/NILC-CPP/commit/ecd31b5). A campanha final conserva o número de pares pré-fixado.

## Preparar o material privado

Use Bash. Parta das dependências de [macOS](MACOS.md) ou [Linux](BENCHMARK_LINUX.md) e dos [painéis e binários congelados](CAROLINA.md). `W` contém `data` e `bin`. Defina `P` como diretório privado novo. Use dois pacotes de modelos, `AM` e `BM`. Não publique os textos, arquivos intermediários ou logs privados. Use a mesma versão do compilador, bibliotecas, opções, estado de energia e política de afinidade nos dois lados. Os comandos abaixo usam Release sem PGO e sem LTO. Se houver PGO, regenere os perfis separadamente com o mesmo treino fora dos painéis de avaliação.

```bash
set -euo pipefail
umask 077
V="$PWD/tools/validation/perf"
mkdir -p "$P"/{runs,seals}
python tests/paired_study.py
python "$V/controls.py" "$P" "$W/bin" "$AM" "$BM" \
  "$W/data/bench-long.parquet" "$W/data/bench.parquet" | tee "$P/controls.log"
for panel in bench bench-long; do
  awk -v tag="$panel" '$1==tag {print $2}' "$P/controls.log" > "$P/seals/$panel.sha"
done
python "$V/subset.py" "$W/data" "$P" --seal "$(cat "$P/seals/bench.sha")" \
  | tee "$P/subsets.log"
for panel in bench-ordinary bench-tail; do
  awk -v tag="$panel" '$1==tag {print $2}' "$P/subsets.log" > "$P/seals/$panel.sha"
done
```

`bench` preserva os 320 documentos da reserva proporcional. `bench-long` contém 40 documentos longos distintos. Os subpainéis de `bench` usam o corte de 90.896 caracteres fixado no inventário. `bench-tail` concentra quatro documentos com 1.976.086 caracteres e 39.018 parágrafos de entrada. `bench-ordinary` contém os 316 restantes. A separação serve para examinar a concentração do custo em poucos documentos. Os subconjuntos não são réplicas independentes. A ordem relativa é a mesma. Seus controles são projeções das linhas do painel pai. O aquecimento de cada versão precisa reproduzir essa seleção independentemente.

Nos dois painéis originais, `controls.py` confere cada programa contra os antecessores na sequência de correções e restringe o conjunto de colunas que cada etapa pode modificar. Verifica ainda a interseção de perfis e a estabilidade das sete colunas adicionais após a última alteração de sintaxe. O controle contém as impressões digitais das saídas, incluindo ID, posição, nome, estado de ausência e valor, além da máscara de diferenças. Um valor finito nunca é arredondado de novo. Zero com sinal é equivalente a zero. Um NaN aritmético não equivale a nulo.

### Controle local em Linux

O [ensaio entre plataformas](../reports/validation/EMULACAO.md) mostrou que a versão anterior pode divergir do próprio controle de macOS nas projeções da #12. Nesse caso, mantenha a tentativa recusada e examine os valores com [platform_compare.py](../tools/validation/perf/platform_compare.py). Ele devolve erro mesmo que a divergência esteja restrita a A. O comando está no ensaio.

Para controles produzidos no Linux de destino, use [linux_stages.py](../tools/validation/perf/linux_stages.py) para exportar e compilar as 30 revisões de CPU em uma pasta separada. Prepare e confira todos os passos com `controls.py` antes de usar os selos locais. Compare também as saídas de B com o controle independente do macOS. Qualquer diferença residual precisa ser investigada. Na validação de GPU, mantenha as saídas da CPU da mesma plataforma como referência. Preserve a versão e as opções das compilações usadas em cada medição.

## Compilar os binários de medição

Mantenha os diretórios originais. Na raiz do repositório, exporte as duas árvores para caminhos novos. Para medições em outra máquina, transfira os controles, selos, modelos e entradas por via privada. Gere os índices na máquina de destino.

```bash
for side in A B; do
  # Para repetir a primeira campanha, use 6aff89b em vez de 6a15be2 em B.
  if [[ $side = A ]]; then rev=9982d77; else rev=6a15be2; fi
  mkdir "$P/src-$side"
  git archive "$rev" | tar xf - -C "$P/src-$side"
  git rev-parse "$rev" > "$P/rev-$side"
done

# macOS Apple Silicon
prefix=$(brew --prefix)
arrow=$(python -c 'import pyarrow as p;print(p.get_library_dirs()[0])')
for side in A B; do
  cmake -S "$P/src-$side" -B "$P/build-$side" -G Ninja \
    -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_ARCHITECTURES=arm64 \
    -DCMAKE_PROJECT_INCLUDE="$V/api.cmake" -DBUILD_TESTING=OFF \
    -DCMAKE_PREFIX_PATH="$prefix/opt/libomp;$prefix/opt/icu4c;$prefix" \
    -DNETLIB="$prefix/opt/lapack/lib" -DKENLM="$KENLM" -DARROW_HOME="$arrow"
  cmake --build "$P/build-$side" --target nilc-cpp bench-api --parallel 4
done
```

Para Linux, use a etapa a seguir em lugar da compilação para Apple Silicon. Defina `D` e `PY` segundo o guia da plataforma. Para CUDA, forneça os compiladores e a arquitetura correspondentes à máquina, inclusive a versão de NVCC. Crie um espaço diferente por combinação de backend e hardware.

```bash
for side in A B; do
  (cd "$P/src-$side" && Q="$P/$side" bash tools/phase2/build.sh \
    -DCMAKE_PROJECT_INCLUDE="$V/api.cmake" -DNILC_CUDA=OFF)
  cmake --build "$P/$side/build" --target bench-api
  ln -s "$P/$side/build" "$P/build-$side"
done
```

**CUDA e os commits históricos.** A e o controle histórico de B usam `std::future` e `std::async` nos envios à GPU, mas não incluem `<future>`. Em GCC 14 o erro ocorre no host, mesmo com os seis arquivos CUDA compilados. O [commit b4952c0](https://github.com/galdutro13/NILC-CPP/commit/b4952c029049814ed69b02ee602b0a96e120001a) inclui o cabeçalho no caminho CUDA de B. Use o [arquivo de compatibilidade](../tools/validation/cuda_reference.cmake) somente para `9982d77` ou para reproduzir separadamente o controle `22a1704`. O arquivo verifica o SHA-256 de `engine.cpp`, injeta `-include future` apenas nessa unidade de tradução e inclui o mesmo alvo de API. Nenhum dos arquivos arquivados é modificado.

Após preparar os diretórios `src-A` e `src-B` em um novo espaço de trabalho para GPU, use a arquitetura da placa em `ARCH` e informe `CUDACXX` e `CUDAHOSTCXX` se os caminhos locais forem diferentes dos padrões de `tools/phase2/build.sh`.

```bash
for side in A B; do
  include="$V/api.cmake"
  if [[ $side = A ]]; then include="$V/../cuda_reference.cmake"; fi
  (cd "$P/src-$side" && Q="$P/$side" bash tools/phase2/build.sh \
    -DCMAKE_PROJECT_INCLUDE="$include" \
    -DNILC_CUDA=ON -DNILC_GPU_ARCHS="$ARCH")
  cmake --build "$P/$side/build" --target bench-api
  ln -s "$P/$side/build" "$P/build-$side"
done
```

O executável avulso `bench-gpu-pairs` de 22a1704 continha uma leitura fora do vetor no acumulador do tempo. Ele não participa das medições pareadas de CLI e API. Use a [versão atualizada](../tests/gpu_pairs.cpp) da branch para testar os dois totais na placa. Com o código atual e sem CUDA, `ctest -R cuda-host-compile` compila o host sem requerer o kit. Esse controle não lança kernels.

No Linux ARM64 virtualizado, a BLAS de distribuição pode executar uma multiplicação e soma fundidas mesmo em uma compilação do C++ com `-ffp-contract=off`. Execute os testes `ordered` com a mesma biblioteca de referência da medição. Onde o contrato de ordem falhar, a compilação portátil usa `-DNILC_ORDERED_BLAS=OFF`. Não transfira conclusões desse ambiente para x86-64. Preserve os caminhos vetorizados de produção ao verificar Linux x86-64 em hardware compatível.

## Execução

```bash
"$P/build-A/nilc-cpp" index --models "$AM" --output "$P/A.idx"
"$P/build-B/nilc-cpp" index --models "$BM" --output "$P/B.idx"
panel=bench
common=(--input "$W/data/$panel.parquet" --controls "$P/$panel"
  --seal "$(cat "$P/seals/$panel.sha")"
  --build-a "$P/build-A" --build-b "$P/build-B" --models-a "$AM" --models-b "$BM")
indices=(--index-a "$P/A.idx" --index-b "$P/B.idx")
python "$V/bench.py" "${common[@]}" "${indices[@]}" --output "$P/runs/functional" \
  --host native --mode check --kind api --profile core --threads 2 --calls 2 --pairs 1
python "$V/bench.py" "${common[@]}" "${indices[@]}" --output "$P/runs/pilot" \
  --host native --mode pilot --kind cli --profile full --threads 4 --pairs 4
# Exemplo para uma série confirmatória, após fixar o número de pares.
python "$V/bench.py" "${common[@]}" "${indices[@]}" --output "$P/runs/main" \
  --host native --mode confirm --kind cli --profile full --threads 4 --pairs 10 \
  | tee "$P/main.log"
```

Defina `--host virtual` e `--mode check` para o teste de funcionamento sob virtualização. No Linux nativo use `taskset -c "$CPUS" python ...` e preserve os mesmos núcleos entre A e B. Meça uma thread, potências de dois e o total de núcleos físicos disponíveis, isolando SMT. No Mac não há hipótese de fixação de uma thread a um núcleo de desempenho. Registre quantidade de núcleos por classe, energia e condições térmicas. Não dispute recursos com compilações, extrações da referência ou outros ensaios. A estimativa de carga externa em equivalentes de núcleo usa a variação dos contadores do sistema, descontado o tempo de CPU do processo. Tem resolução limitada e pode incluir trabalho do sistema em nome do processo.

- `--kind cli` inclui inicialização, leitura, cálculo, escrita, encerramento e espera do processo. A vazão após a carga usa o tempo informado pelo programa menos a inicialização. Os lotes máximos são 8.192 com leitura antecipada em `core` e 2.048 com leitura síncrona em `full`. Ambos os perfis preservam todos os documentos.
- `--kind api` constrói o motor por processo, processa um texto curto de aquecimento e mede a chamada a `process_dense` com os dados já na memória. `--calls` repete a chamada no mesmo motor. O tempo medido exclui leitura, serialização e verificação. A medição também registra tempo de CPU das chamadas e o pico de memória do processo inteiro. Não compare o tempo total do programa auxiliar com o da CLI como se fossem o mesmo trabalho.
- `--kind index --threads 1` mede a construção de cada índice em arquivo novo, sem as opções `--index-a` e `--index-b`. Cada versão deve produzir os mesmos bytes entre repetições. A carga do índice é medida separadamente pela inicialização da CLI e da API. Omita as duas opções de índice para medir a leitura dos TSV.
- CUDA requer GPU alocada, enumeração por ordem PCI confirmada e sem remapeamento por `CUDA_VISIBLE_DEVICES`. Use `--devices 0` ou, por exemplo, `--devices 0,1` conforme a alocação. Execute `--mode check --verify-gpu` isoladamente antes de medir. Confira também os verificadores nativos dos [controles](CONTROLES.md) com os modos de trigramas, NLPNet, pares, projeção ou agrupamento efetivamente habilitados. A amostragem por `nvidia-smi` registra por dispositivo o consumo anterior, o máximo observado e o PID do processo. Exige pelo menos uma leitura com utilização positiva e memória alocada ao PID em cada placa. Isso não prova execução de todo kernel opcional. A janela de amostragem pode perder picos curtos. Não atribua à GPU uma medição sem atividade confirmada.

## Isolar o custo dos recursos

A validação primária intercala os produtos completos. Um ensaio separado reutiliza o mesmo inventário lexical de B nos dois motores. Como o esquema binário e os TSV mudaram, a [conversão de formato](../tools/validation/perf/resources.py) remove os cabeçalhos incompatíveis, apresenta primeiro a linha escolhida em cada classe e reescreve o sufixo do curinga para a sintaxe compreendida por A. São preservadas as 876.558 linhas do DELAF e 874.558 escolhas por forma e classe. Em 21 formas, a busca geral por primeira ocorrência de A pode discordar do mínimo binário de B. Esse efeito do algoritmo permanece na comparação, assim como a normalização das chaves. Não altere os diretórios de produção.

```bash
python "$V/resources.py" "$AM" "$BM" "$P/A-shared" "$P/seals/A-shared.json"
python "$V/shared.py" "$W/data/$panel.parquet" "$P/$panel" "$P/A-shared" \
  "$W/bin" "$P/shared/$panel" --seal "$(cat "$P/seals/$panel.sha")"
```

A segunda linha imprime o selo do controle suplementar. Para medir, use `--shared` com `--controls "$P/shared/$panel"`, esse novo selo e `--models-a "$P/A-shared"`. O lado B é o mesmo. Use TSV nos dois lados ou gere novo índice A com o modelo convertido. A conferência exige que, dentro de A, somente as colunas dependentes dos registros alterados variem e que os diagnósticos de sintaxe permaneçam iguais.

## Critérios de aceitação

Há um aquecimento não medido por lado e configuração. O primeiro par medido segue A/B, o segundo B/A e assim sucessivamente. Fixe antes da rodada o total par de pelo menos dez pares a partir do piloto. Verifique o manifesto e os arquivos antes e depois de cada série, além dos metadados de identidade, tamanho e alteração em cada passagem. O carregamento dos controles, os hashes e a comparação acontecem fora dos tempos medidos. A conclusão exige o mesmo resultado funcional do controle específico, inclusive nos aquecimentos e nos aceleradores.

Mudança de alimentação entre lados, troca de páginas do processo informada por `wait4` ou limitação explícita de CPU invalidam o par inteiro. O motivo fica registrado. Três tentativas inválidas consecutivas interrompem a série. Mudança de artefato ou resultado encerra a rodada. Guarde os arquivos parciais e inicie outra em diretório novo. O arquivo `complete.json` sela a rodada concluída. Guarde o SHA-256 impresso ao final fora do diretório da rodada. A comparação verifica os recibos contra esse hash. O selo detecta mudanças acidentais e não autentica o autor.

```bash
python - "$P" <<'PY'
from pathlib import Path
import json, sys
p = Path(sys.argv[1])
last = (p / "main.log").read_text().splitlines()[-1]
assert last.startswith("verified ")
(p / "seals/main.json").write_text(json.dumps({"main": last.split()[-1]}))
PY
python "$V/report.py" "$P/runs" "$P/seals/main.json" "$P/report"
```

Inclua os demais diretórios e selos no mesmo mapa para calcular as curvas. O relatório usa 10.000 reamostragens de pares completos, semente 2026 e percentis de 2,5% e 97,5% da mediana das razões B/A. Razão das medianas e mediana das razões são estimativas diferentes. Para a vazão, limite inferior ≥ 1 comprova preservação ou melhora e limite superior < 1 caracteriza regressão. Para memória ou tempo, limite superior ≤ 1 indica preservação ou redução e limite inferior > 1 caracteriza aumento. Os demais resultados são inconclusivos. Uma série operacional ou piloto nunca produz veredito. A leitura de cada configuração é pontual, sem ajuste para comparações múltiplas. Verifique as ordens AB e BA e a primeira e a segunda metades antes de interpretar o resultado.

O pico de RSS usa bytes no macOS e KiB no Linux, convertidos para MiB. Guarde a mediana, o máximo e a razão pareada. Mostre a vazão de documentos completos se houver perda sintática. A aceleração de p threads divide a mediana da vazão pela de uma thread da mesma configuração e versão. A eficiência divide esse ganho por p.

## Calibração da campanha no Mac

A calibração usa `bench-long` com índice, quatro threads, quatro pares válidos e uma chamada por passagem. Executar as quatro combinações de CLI ou API com `core` ou `full` em diretórios novos. Salvar o mapa com os quatro nomes e selos. Para a API há sempre uma chamada de preparação no mesmo motor antes da chamada medida. Uma rodada adicional com `--calls 2` permite verificar a repetição do painel completo dentro do mesmo processo.

```bash
python "$V/calibrate.py" "$P/runs" "$P/seals/pilots.json" "$P/seals/counts.json"
```

A regra fixa o número de pares de cada combinação antes das séries confirmatórias. Usa o logaritmo natural da razão B/A, com a vazão total para CLI e a da chamada para API. Se o desvio absoluto mediano em relação à mediana superar 0,03 ou o módulo da diferença entre as medianas AB e BA superar 0,06, usar 12 pares. Nos demais casos, usar 10. Inverter a orientação de todas as razões não muda a decisão. São critérios de dimensionamento de um ensaio com orçamento limitado. Não garantem poder para detectar determinada diferença. Os quatro pilotos ficam fora do resultado confirmatório. A construção de índice usa o maior número de pares entre as duas configurações de CLI.

No Mac, sinalizamos interferência excessiva se a mediana de carga externa estimada atingir 20% da máquina ou se pelo menos um quarto das passagens atingir 30%. Na máquina de dez núcleos, correspondem a dois e três núcleos em média durante a passagem. A regra é verificada sem consultar qual versão foi mais rápida. Preservar os pares e a classificação estatística bruta (`statistical_verdict`). Sinalizar como inconclusivo o resultado final (`verdict`) com pressão alta ou sem leitura. No Linux o contador global pode incluir processos fora da afinidade do ensaio. A interpretação requer a conferência da alocação.

Na campanha com o motor otimizado para a #10, a carga do Mac é calculada pela soma dos contadores de cada processador lógico (`host_processor_info`, quatro campos por processador, o terceiro registra o tempo ocioso). O contador agregado consultado por `host_statistics` repetiu a leitura em 81 de 120 intervalos de pelo menos 50 ms no M5. No mesmo ensaio, a soma por processador avançou nos 120 intervalos. A coleta ocorre fora da janela cronometrada. Mantemos a fórmula, os limiares, o número de pares já calibrado e os vereditos inconclusivos das séries anteriores quando faltou leitura. Não misturar as séries de versões diferentes.

As verificações operacionais devem ser feitas antes da sessão exclusiva de medição. Em Linux virtualizado, arquivos montados do host podem ter metadados instáveis. Se houver mudança, preservar os registros da falha. Para repetir, copiar os artefatos para o sistema de arquivos local do contêiner, conferir todos os hashes e usar uma nova rodada. Não desabilitar a verificação. Nenhum tempo de teste virtualizado fundamenta conclusões sobre o desempenho nativo.

## Recalcular uma tabela pública

O [verificador independente](../tools/validation/check_performance.py) usa Python e NumPy. Informe a pasta de uma campanha por vez, com um único conjunto de binários por configuração. A conferência no Mac pressupõe dez CPUs lógicas, ajustáveis com `--cpus`.

```bash
python tools/validation/check_performance.py "$P/report"
```

O verificador compara os hashes com o manifesto, recompõe a ordem dos pares pelo relógio, confronta as taxas com o volume e os tempos e recalcula a carga externa, as medianas e os intervalos a partir das repetições. Também confere os vereditos, os maiores picos e cada ponto de aceleração e eficiência com base em uma thread. A tolerância relativa de 10⁻¹² cobre apenas as operações de ponto flutuante nas estatísticas de desempenho. As saídas linguísticas usam igualdade estrita.

A conferência dos CSV pode detectar incoerências aritméticas mesmo quando seus hashes são atualizados. Ela não autentica a coleta, os descartes, as saídas dos programas nem a identidade da máquina. Essa verificação depende dos recibos privados e do procedimento completo acima. Para exercitar falhas de integridade e de cálculo com dados sintéticos, execute `python tests/paired_study.py`.

## Conferir o trabalho processado

O [inventário dos painéis](../reports/validation/performance/workload.csv) distingue os parágrafos de entrada (`paragraphs`) dos contados por cada implementação (`A_paragraphs`, `B_paragraphs`). Registra também caracteres, bytes UTF-8, palavras, sentenças, árvores concluídas ou omitidas, documentos com análise incompleta e diferenças das saídas por perfil. Os totais por versão vêm de `full`. As métricas comuns foram verificadas em `core`.

Para refazer a tabela, salve os selos das duas condições com recursos compartilhados em `$P/seals/shared-bench.sha` e `$P/seals/shared-bench-long.sha` e use o [programa de conferência](../tools/validation/workload.py). Sem `--shared`, são verificados apenas os quatro painéis com os recursos de cada versão.

```bash
python tools/validation/workload.py "$W/data" "$P" "$P/workload.csv" --shared
```

O programa rejeita painéis sobrepostos entre as duas reservas, valida a partição do painel proporcional, confere o trabalho de B ao trocar os recursos de A e exige que os totais dos dois subconjuntos reconstruam os totais do painel pai. Com produtos diferentes, o total de trabalho pode mudar. A aceleração é calculada dentro da mesma versão e a vazão entre versões usa a mesma entrada.

## Localizar custos na CLI

O [extrator dos tempos por componente](../tools/validation/worker_times.py) lê o registro `worker_seconds` que a CLI já produz durante a comparação. Informe o mesmo mapa de selos usado no relatório e um diretório novo. O mapa deve ter ao menos uma série da CLI.

```bash
python tools/validation/worker_times.py "$P/runs" "$P/seals/main.json" "$P/worker-report"
```

`workers.csv` registra cada passagem válida após o aquecimento. `components.csv` traz a mediana de cada lado e a mediana das diferenças B menos A, com o pareamento original. Os campos `text`, `kenlm`, `nlpnet`, `lx`, `malt` e `metrics` acumulam durações de relógio dos trabalhadores. Várias durações podem transcorrer ao mesmo tempo. A soma não estima o tempo decorrido do processo nem seu consumo de CPU. `run_check_wall` é o tempo de parede da verificação adicional. `hits` conta reaproveitamentos de análise LX no cache e `trees` inclui essas árvores. O extrator confere árvores prontas e omitidas com o controle da versão correspondente.

Esses tempos são diagnósticos. Para decidir sobre desempenho use as medições pareadas da aplicação e os intervalos da seção de critérios de aceitação. Para localizar a causa de um efeito observado, rode instrumentação detalhada em separado.
