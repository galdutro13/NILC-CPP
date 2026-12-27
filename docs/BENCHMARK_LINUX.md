# Verificar o desempenho no Linux após o porte

Use o [ensaio pareado](../tools/phase2/paired.py) no servidor x86-64. Ele reutiliza a [medição existente](../tools/phase2/trial.py) e cria um controle por perfil com o binário anterior. O benchmark histórico da fase 2 usa outra revisão e opções de índice diferentes. Mantenha os resultados dele separados desta comparação.

## Preparar o ambiente

Execute em Bash na raiz da versão candidata. Defina `D` como o caminho absoluto da pasta privada de recursos do Linux e `PY` como o caminho absoluto do Python 3.11 ou posterior com NumPy e PyArrow 21. São necessários os modelos exportados, os arquivos Parquet em `$D/data`, as bibliotecas originais em `$D/lapack`, as fontes em `$D/kenlm-0.3.0`, GNU time em `/usr/bin/time` e `taskset`. Consulte o [guia de preparação](CORE.md). Para CUDA, configure `CUDACXX`, `CUDAHOSTCXX` e a arquitetura da GPU.

Use os mesmos compiladores, opções, dependências, afinidade e modelos nas duas versões. Compare builds de produção equivalentes. Se a implantação usa PGO, treine cada binário em seu próprio diretório com a mesma carga, separada das entradas de avaliação. Registre no relatório a revisão, o estado da árvore, as opções CMake e as versões de compilador e driver.

```bash
set -eo pipefail
: "${D:?Defina D}" "${PY:?Defina PY}"
export D PY P="${P:-$PWD}" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
source tools/env.sh
root=$(mktemp -d "$D/port-XXXXXXXX")
base=c5469afd5e0976ef0e6ccc30c2d818cac83088ad
mkdir "$root/base"
git archive "$base" | tar -x -C "$root/base"
printf '%s\n' "$root"
printf '%s\n' "$base" > "$root/base-revision"
git rev-parse HEAD > "$root/candidate-revision"
git status --short > "$root/candidate-status"
lscpu > "$root/cpu.txt"
"${CXX:-c++}" --version > "$root/compiler.txt"

for side in base candidate; do
  src="$PWD"
  if [[ $side == base ]]; then src="$root/base"; fi
  (cd "$src" && Q="$root/$side-cpu" bash tools/phase2/build.sh -DNILC_CUDA=OFF)
done
```

Compile a configuração CUDA no nó com NVIDIA. No exemplo, ajuste `89` à arquitetura física antes das duas compilações. Para reproduzir a medição use a mesma pasta `root` e preserve os registros de compilação ali.

```bash
nvidia-smi -q > "$root/gpu.txt"
for side in base candidate; do
  src="$PWD"
  if [[ $side == base ]]; then src="$root/base"; fi
  (cd "$src" && Q="$root/$side-cuda" bash tools/phase2/build.sh \
     -DNILC_CUDA=ON -DNILC_GPU_ARCHS=89)
done
```

## Executar

Crie o índice no servidor com os modelos escolhidos. Use-o em ambos os binários ou omita `--index` para ambos. Se o índice for incompatível, investigue e repita sem índice. O exemplo supõe CPUs 2 a 29 disponíveis e a GPU física 0 reservada. Ajuste a afinidade e as threads à máquina. Respeite a alocação de GPU do servidor. O coletor exige que os índices físicos de `nvidia-smi` e os ordinais CUDA coincidam, sem remapeamento por `CUDA_VISIBLE_DEVICES`.

```bash
models="${MODELS:-$D/models}"
"$root/base-cpu/build/nilc-cpp" index --models "$models" --output "$root/local.idx"
common=(--cpus 2-29 --threads 28 --models "$models" --index "$root/local.idx" --pairs 10)

# Inspecionar os comandos sem executar extrações
Q="$root/preview" "$PY" tools/phase2/paired.py official --dry-run \
  --base "$root/base-cpu/build/nilc-cpp" --candidate "$root/candidate-cpu/build/nilc-cpp" "${common[@]}"

# Substitua perf pelo nome de uma partição em D/data, sem a extensão.
fold=perf
Q="$root/run-$fold-cpu" "$PY" tools/phase2/paired.py "$fold" \
  --base "$root/base-cpu/build/nilc-cpp" --candidate "$root/candidate-cpu/build/nilc-cpp" "${common[@]}"
Q="$root/run-$fold-cuda" "$PY" tools/phase2/paired.py "$fold" \
  --base "$root/base-cuda/build/nilc-cpp" --candidate "$root/candidate-cuda/build/nilc-cpp" \
  "${common[@]}" --devices 0 --gpu-limit 4300
```

Cada execução requer um `Q` novo. O ensaio alterna A/B e B/A após um aquecimento por binário e perfil. Usa lotes de 8.192 e leitura antecipada em `core`, e lotes de 2.048 e leitura síncrona em `full`. Repita em uma partição com textos longos e em outras cargas representativas. Use `official` somente para checagem funcional. Para amostrar atividade e memória CUDA, a extração deve durar vários segundos. O limite de memória é em MiB por placa e deve respeitar a reserva do servidor.

## Interpretar

- `manifest.json` registra configuração e hashes. `state/trials.csv`, os logs e os JSONs individuais contêm as medições, incluindo o aquecimento com repetição −1. `out` contém os controles privados.
- O comparador rejeita diferenças no esquema, na ordem, nos valores publicados e nas posições de nulos ou NaNs. Uma falha de comparação interrompe o ensaio. A amostragem de GPU pode perder picos rápidos. Uma execução medida sem atividade observada impede o relatório CUDA.
- `summary.json` mostra a razão de vazão candidata/anterior, a mediana e o intervalo de confiança de 95% por 10.000 reamostragens dos pares. `rate` inclui a inicialização. `loaded_rate` mede a vazão após carregar os modelos. Confira também os picos de RSS e memória de GPU.
- Para cada perfil, carga e indicador, `regression` significa intervalo inteiramente abaixo de 1. O resultado `preserved` exige limite inferior de pelo menos 1. Nos demais casos ou com menos de dez pares, o resultado é `inconclusive`. Aumente a amostra e registre interferências, carga concorrente e temperatura. Não use um ganho em uma configuração para compensar uma regressão em outra.

Os testes `python tests/paired_benchmark.py` verificam o agendamento, as duas matrizes de comandos, as estatísticas e a detecção de diferenças sem exigir GPU. O ensaio curto em Linux ARM64 só verificou o funcionamento do procedimento. As medições em Linux x86-64 e CUDA permanecem pendentes.
