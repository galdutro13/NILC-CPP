# Validação funcional por plataforma

Avaliamos [6a15be2](https://github.com/galdutro13/NILC-CPP/tree/6a15be29ca78c7ed45408cf3d10ab47f9cb7164a) em Release após o [ajuste global de U+180E](SEPARADORES.md) e a [separação na entrada do LX](LX.md). Mantivemos [os resultados da primeira campanha](platforms-6aff89b.json), a [comparação da CLI](revalidate-6aff89b.json) e a [conferência da biblioteca](api-sample-6aff89b.json). Os testes de portabilidade comparam os valores finais e os estados de saída com os de [22a1704](https://github.com/galdutro13/NILC-CPP/tree/22a170475348d84d36b5819f07a0b7c60b4e4b46), congelados antes dos últimos ajustes. Cada ambiente recebeu os [mesmos 21 arquivos](models-B.sha256). A [comparação científica com o Python](../../docs/CONTROLES.md) e as [medições de desempenho](../../docs/BENCHMARK_CORRECOES.md) têm finalidades distintas.

O [registro das execuções](platforms-6a15be2.json) identifica os testes, as dispensas e as somas de verificação.

## macOS em Apple Silicon

Usamos um Apple M5 com 32 GB, quatro núcleos de desempenho e seis de eficiência, macOS 27.3 ARM64, Apple Clang 21.0.0, CMake 3.31.10, Netlib LP64, KenLM 0.3.0, Python 3.13.13, PyArrow 21.0.0 e NumPy 2.5.5. A biblioteca, a CLI Parquet e o [exemplo de entrada de texto](../../docs/MACOS.md) executaram nativamente.

- Em Release, 34 testes do CTest passaram, incluindo os controles do leitor em blocos e da multiplicação com Accelerate. O mesmo ocorreu em outra árvore de compilação com AddressSanitizer e UndefinedBehaviorSanitizer, sem recuperação após erro. Detecção de vazamentos desativada. Em ambas as compilações, os dois testes de Cholesky que exigem AVX-512 devolveram o código de dispensa 77. A [verificação escalar](LSA.md) testa separadamente a lógica alterada.
- No [teste de texto](../../tests/text_cli.py), a API acionada por documento reproduziu 10.184 estados e valores da CLI Parquet em 67 entradas. Foram 9.357 números, 781 casos de erro de consulta, 36 ausências, dois NaN, dois nulos derivados de NaN e seis erros sintáticos. São casos dirigidos, inclusive entradas degeneradas, e não estimativas de prevalência no corpus.
- Na [reexecução integral](revalidate-6a15be2.json) dos 1.200 documentos do Carolina nos dois perfis, os seis arquivos de B permaneceram idênticos. O [teste de reexportação](reexport-6a15be2.json) repetiu 38.610 comparações com o segundo pacote de modelos e verificou a rejeição dos dois cruzamentos de índices incompatíveis.

A [comparação das três compilações](build-paths-6a15be2.json) detectou hashes diferentes para a CLI do estudo (`20f347e9…`), a instalação local (`60dcd58d…`) e a campanha de desempenho (`5c1cf06d…`). Em cada comparação, 25 dos 45 arquivos objeto já eram idênticos. Recompilamos os 20 restantes em pasta separada com `-fmacro-prefix-map` para uniformizar o caminho do KenLM embutido por `__FILE__`. Os 45 arquivos coincidiram e a nova ligação reproduziu cada byte da CLI do estudo. Os executáveis dos ensaios permaneceram intactos.

### Conferência da API em um único lote

Reunimos os três painéis de comprimento do Carolina em uma só chamada por perfil, com os 1.200 documentos na ordem inversa do sorteio. A biblioteca de `6a15be2` usou o índice da candidata. O [controle da API densa](api-sample-6a15be2.json) comparou as posições da matriz com as respostas da CLI, sem arredondamento adicional.

| Comparação | Threads da API | Posições iguais | Divergências |
| --- | ---: | ---: | ---: |
| `core` e CLI | 1 | 174.000 | 0 |
| `full` e CLI | 2 | 182.400 | 0 |
| Colunas comuns aos perfis na API | 1 e 2 | 174.000 | 0 |

Em `full`, a API identificou exatamente as 12 posições com falha de sintaxe nos dois documentos afetados. Os [testes negativos](../../tests/study.py) preservam o mapa de nulos e trocam o motivo da ausência para verificar se o comparador detecta a mudança. O [roteiro de reprodução](../../docs/CAROLINA.md#conferência-pela-api-em-ordem-inversa) descreve a reordenação e os controles. A prova é funcional e não integra as medições de desempenho.

### Reprodução dos testes com sanitizadores

Siga a [preparação para macOS](../../docs/MACOS.md) para definir `D`, o diretório do KenLM, os dados oficiais e as dependências. Mantenha os binários instrumentados fora do diretório de medições.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export BUILD_DIR="$D/asan-ubsan"
bash tools/build_macos.sh -DNILC_CUDA=OFF -DBUILD_TESTING=ON \
  '-DCMAKE_CXX_FLAGS_RELEASE=-O1 -g1 -DNDEBUG -fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all'
ASAN_OPTIONS=halt_on_error=1:detect_leaks=0 \
UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=1 \
  ctest --test-dir "$BUILD_DIR" -j1 --output-on-failure
```

## Linux em máquina virtual e com emulação

Usamos Linux em Docker Desktop no mesmo Mac, GCC 14.2, CMake 3.31.6, KenLM 0.3.0, PyArrow 21.0.0 e NumPy 2.5.5. A arquitetura ARM64 foi virtualizada. Na emulação x86-64 o compilador habilitou AVX2 e desabilitou AVX-512 com `-march=native`. A compilação adicional com `-march=icelake-server` abrangeu o motor, as operações ordenadas e os testes de Cholesky, Householder, pares e arredondamento, sem executar as instruções AVX-512.

As verificações com modelos usaram diretórios privados no sistema de arquivos do contêiner, com hashes conferidos antes e depois. O [teste de portabilidade](../../tests/portability.py) abrange 12 textos oficiais e 53 sintéticos, 145 métricas em `core` e 152 em `full`, sem índice com duas threads e com índice local com quatro. As duas execuções somam 38.610 comparações por configuração.

| Arquitetura e configuração | CTest sem modelos, aprovados / dispensados | Grupos com dados, aprovados / executados | Diferenças de portabilidade |
| --- | ---: | ---: | ---: |
| x86-64, CPU, BLAS ordenada | 13 / 2 | 18 / 18 | 0 / 38.610 |
| x86-64 com CUDA compilada, execução em CPU | 13 / 2 | 18 / 18 | 0 / 38.610 |
| ARM64, BLAS ordenada com referência Netlib sem contração | 13 / 2 | 18 / 18 | 0 / 38.610 |
| ARM64, `NILC_ORDERED_BLAS=OFF` | 11 / 2 | 18 / 18 | 0 / 38.610 |

As contagens por plataforma repetem os mesmos casos. Os dois testes dispensados em cada uma exigem AVX-512. Na configuração ordenada ARM64, executamos os onze testes aplicáveis sem a comparação com a BLAS e depois os dois testes de equivalência com a biblioteca de referência descrita abaixo.

Cada linha abrange a portabilidade, a integração, a estabilidade de `core`, a API em dois perfis, o modelo de língua, o tratamento da árvore ausente, oito grupos dirigidos e três ensaios numéricos. Estes últimos conferiram 392 valores nas fronteiras das #5 e #6, 5.544 nas da #7 e 384 nas projeções da #12 por plataforma. Não houve divergência nesses três ensaios. Os quatro registros do controlador de memória indicaram zero processos finalizados por falta de memória.

Na primeira execução de `6aff89b` na configuração ARM64 portátil, um indicador de progresso da saída de erros apareceu na mesma linha que um dos 18 marcadores de aprovação. O contador de linhas do controlador leu 17. Repetimos a bateria completa com os dois fluxos unificados antes da captura. Os 18 marcadores foram reconhecidos e o controlador terminou com sucesso.

### Conferência dos textos longos

Em [40 textos longos](EMULACAO.md), a versão anterior apresentou quatro discrepâncias de LSA entre CPUs. A candidata reproduziu os valores de macOS no Linux ARM64 e no Linux x86-64 testados. O NILC-Metrix corrigido confirmou os quatro escores de B em consultas diretas. O ensaio confere os resultados antes das medições de tempo.

Repetimos o [ensaio das duas interfaces](virtual-6a15be2.json) com o [motor final](https://github.com/galdutro13/NILC-CPP/commit/6a15be29ca78c7ed45408cf3d10ab47f9cb7164a). Tanto no Linux ARM64 virtualizado quanto no x86-64 emulado as **95.040 posições por ambiente** coincidiram com os controles da respectiva arquitetura. Cada total inclui dois ciclos, duas versões, duas interfaces e os dois perfis nos mesmos 40 documentos. Há sobreposição entre os perfis e entre os ciclos. Nos dois ambientes os 40 textos mudaram em relação a A. Houve 2.316 alterações em `core` e 2.482 em `full`.

Usamos dois processos de controle distintos. No ARM64 o padrão para as duas versões foi o controle do Mac. Em x86-64 o padrão veio das [30 compilações independentes em Linux](EMULACAO.md#em-qual-revisão-a-divergência-desapareceu). Assim preservamos o diagnóstico das quatro diferenças de A, inclusive quando seus próprios resultados de Linux se reproduzem. Em ambos os casos executamos `bench.py` com `--host virtual --mode check --threads 2 --pairs 1 --calls 1`, sem índice nem GPU. O aquecimento e o par de verificação só têm finalidade funcional.

### Os 1.200 textos da amostra no Linux

A CLI do motor final reproduziu os seis arquivos Parquet do [macOS ARM64](revalidate-6a15be2.json) byte a byte nas duas reexecuções em Linux, uma em [x86-64 emulado](revalidate-x86-6a15be2.json) e outra em [ARM64 virtualizado](revalidate-arm-6a15be2.json). As contagens da tabela são por ambiente. O verificador comparou também esquema, ordem, identificadores, valores e estados, além dos registros de falha sintática. Cada perfil inclui os mesmos 1.200 textos. Os arquivos correspondem aos três lotes de 1.134, 42 e 24 documentos.

| Perfil | Valores e estados idênticos | Campos técnicos idênticos |
| --- | ---: | ---: |
| `core` | 174.000 / 174.000 | Não se aplica |
| `full` | 182.400 / 182.400 | 3.600 / 3.600 |

Nos dois ensaios usamos uma thread por extração, somente CPU e limite de 1,5 CPU por contêiner. Em x86-64, durante `full` no segundo lote, depois de liberar outra execução, elevamos o limite de memória de 3.150 para 5.800 MiB. O controlador registrou pico de 4.886.892.544 bytes. No ARM64 o limite de 5.900 MiB permaneceu fixo. O pico foi de 6.186.598.400 bytes. Não houve interrupção por falta de memória. Os picos incluem o ambiente de validação e as páginas de arquivos dos contêineres. Os tempos e o consumo do contêiner ficam fora da [avaliação de desempenho](DESEMPENHO.md).

No ARM64, antes da extração, carregamos por `LD_PRELOAD` as [três rotinas Netlib sem contração](#ordem-das-operações-em-arm64) da biblioteca `libordered_ref.so`, com SHA-256 `fd83a7c64f7b099c3c913f31bf014c13ec862d1271883791ae0cf1c1a3527fe1`. Não extrapolamos esta igualdade para a BLAS do sistema compilada com contração.

Para reproduzir, transfira privadamente o [painel, os arquivos originais e seus recibos](../../docs/CAROLINA.md#extração-controles-e-rastreabilidade) para `W`. Use os 21 modelos B, um novo destino em `OUT` e o executável Linux de `6a15be2` em `CLI_LINUX`. A segunda leitura em macOS conferiu os hashes dos binários, fontes, arquivos e logs dos seis lotes e repetiu as comparações com os resultados de B e de 6a15be2.

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python tools/validation/revalidate.py "$W" "$CLI_LINUX" "$BM" \
  "$OUT/cli" 6a15be29ca78c7ed45408cf3d10ab47f9cb7164a
```

### Reprodução da bateria Linux

Prepare uma pasta `D` com `state`, `models`, `data/official.parquet` e `data/official.ref`. Use o mesmo conjunto de modelos nos dois lados deste teste de portabilidade. Na máquina de referência gere `REF` com o executável `CLI_BASE` de 22a1704. Transfira essa pasta por via privada. Compile a candidata com `-DBUILD_TESTING=ON`, `-DNILC_TEST_ROOT="$D"` e a configuração desejada. `BUILD` aponta para a pasta dos binários. Use o [protocolo de casos dirigidos](../../docs/CONTROLES.md) para gerar `limites.json` e `valores.jsonl` com R. Execute o trecho seguinte a partir de uma árvore que contenha os testes atuais, inclusive [score_limits.py](../../tools/validation/score_limits.py), acrescentado em [49fb385](https://github.com/galdutro13/NILC-CPP/commit/49fb385cc7154c97dd7cf733e199ac31f2a34f11). Use um destino novo para `precision.json`.

```bash
set -euo pipefail
export D OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
# Uma única vez, na máquina de referência
NILC_CLI="$CLI_BASE" python tests/portability.py "$REF" --freeze
# Em cada ambiente de teste
export NILC_CLI="$BUILD/nilc-cpp"
(cd "$D/models" && sha256sum -c -) < reports/validation/models-B.sha256
python tests/portability.py "$REF"
python tests/integration.py
python tests/core_stability.py
"$BUILD/test-api" "$D/models"
"$BUILD/test-api" "$D/models" --full
"$BUILD/test-gram" "$D/models/lm.bin"
"$BUILD/parser" --missing-tree "$D/models"
for t in frequencies lemmas lexical_regression obliques lsa_regression \
         metrics_regression syntax_regression index; do
  python "tests/$t.py"
done
python tools/validation/decimal_cases.py check limites.json "$NILC_CLI" "$D/models"
python tools/validation/score_limits.py check valores.jsonl "$NILC_CLI" "$D/models"
python tools/validation/precision.py "$NILC_CLI" "$D/models" precision.json
(cd "$D/models" && sha256sum -c -) < reports/validation/models-B.sha256
```

### Ordem das operações em ARM64

A biblioteca `libblas3:arm64 3.12.1-6` do Debian produziu `dgemv mismatch T 6 112 1 -1` em `ordered-blas-equivalence` e `ordered-tile-equivalence`. Isso ocorreu tanto em 9982d77 quanto em 96b2be6. Os binários `test-ordered` compilados dessas duas revisões eram idênticos, com SHA-256 `e90aac9befb8aaab04f39846d5796cb94166e5efee771c5da5867b45e657425e`.

Mantivemos o executável, o código-fonte das três rotinas Fortran, o compilador GNU Fortran 14.2 e `-O3`. Mudamos somente a permissão de contrair a multiplicação com a soma. A biblioteca de referência com `-ffp-contract=off` foi usada para conferir a versão ordenada de Linux ARM64. A variante portátil foi compilada com `-DNILC_ORDERED_BLAS=OFF`.

| Rotinas de referência | Instruções `fmadd` ou `fmla` em `dgemv_`, contagem estática | Teste padrão | `NILC_BLAS=255` |
| --- | ---: | --- | --- |
| Debian | 6 | Diverge | Diverge |
| Netlib recompilada, `fast` | 21 | Diverge | Diverge |
| Netlib recompilada, `off` | 0 | Passa | Passa |

A opção de compilação C++ não controla a aritmética de uma biblioteca Fortran pré-compilada. Para reproduzir o isolamento em um diretório de trabalho descartável de Linux ARM64 com as fontes Debian habilitadas, use o executável de testes da mesma compilação e a fonte abaixo. As substituições valem apenas para o comando controlado. O valor de `NILC_BLAS` também deve estar ausente no teste padrão.

```bash
apt-get source --download-only lapack=3.12.1-6
echo '2ca6407a001a474d4d4d35f3a61550156050c48016d949f0da0529c0aa052422  lapack_3.12.1.orig.tar.gz' | sha256sum -c -
tar xf lapack_3.12.1.orig.tar.gz
s=$(dirname "$(find . -path '*/BLAS/SRC/dgemv.f' | head -1)")
unset NILC_BLAS
for mode in off fast; do
  gfortran -shared -fPIC -O3 -ffp-contract="$mode" -o "$mode.so" \
    "$s/dgemv.f" "$s/dgemm.f" "$s/dger.f" /usr/lib/aarch64-linux-gnu/libblas.so.3
  objdump -d --disassemble=dgemv_ "$mode.so" | grep -Ec 'fmadd|fmla' || true
  LD_PRELOAD="$PWD/$mode.so" "$BUILD/test-ordered"
  NILC_BLAS=255 LD_PRELOAD="$PWD/$mode.so" "$BUILD/test-ordered"
done
```

### Compilação CUDA e limites do ensaio

A recompilação x86-64 usou NVCC 13.1.80 do [manifesto oficial 13.1](https://developer.download.nvidia.com/compute/cuda/redist/redistrib_13.1.0.json), `NILC_CUDA=ON`, `NILC_GPU_ARCHS=89`, C++20 para CUDA e `--fmad=false`. Compilaram e ligaram as seis unidades `.cu`, a biblioteca, a CLI e os executáveis de pares e projeção. O teste de host também verifica a inclusão explícita de `<future>`, [corrigida em b4952c0](https://github.com/galdutro13/NILC-CPP/commit/b4952c029049814ed69b02ee602b0a96e120001a) após falha na versão anterior e na primeira candidata. A [correção de 501229a](https://github.com/galdutro13/NILC-CPP/commit/501229a69013f400d0dcf8cd195cce72c133014b) remove uma leitura além dos dois agregados que a mudança da #10 havia introduzido no medidor avulso `bench-gpu-pairs`.

A execução dessa compilação usou o backend de CPU. Os [controles escalares](LSA.md) examinam a matemática específica dos trechos alterados. Para a validação nativa ainda são necessários CPU x86-64, GPU NVIDIA, driver compatível, testes dos kernels e medições com telemetria conforme o [protocolo reproduzível](../../docs/BENCHMARK_CORRECOES.md). Nenhum tempo da máquina virtual ou da emulação foi usado para concluir sobre desempenho no Linux nativo.

### Instruções AVX-512 em um segundo emulador

O Linux x86-64 usado na bateria acima não expôs AVX-512. Em um ensaio separado executamos binários x86-64 no [Bochs 3.0](https://sourceforge.net/p/bochs/news/2025/02/bochs-30-released/) sobre ARM64 com o modelo de CPU `corei7_icelake_u`. O Linux convidado informou AVX512F, BW, DQ e VL. O GCC 14.2 gerou executáveis estáticos com `-O3 -DNDEBUG -march=icelake-client -ffp-contract=off -fopenmp-simd`. O código do programa usa as intrínsecas originais. A [verificação escalar da #12](LSA.md) permanece independente deste ensaio.

| Ensaio no convidado | Resultado |
| --- | --- |
| Vetor repetido e seu dobro, 9982d77 | Ambos produziram 1,0000000171142713, acima do limite do cosseno |
| Mesma entrada, 6a15be2 | Ambos produziram 1 exato |
| [Cholesky](../../tests/cholesky.cpp), 6a15be2 | Passaram os 84 casos em cada um dos dois modos |
| [Householder](../../tests/householder.cpp), 6a15be2 | Passaram os controles de fronteira, a comparação das transformações e a grade |
| [Pares](../../tests/pairs.cpp), 6a15be2 | Passaram as verificações do cálculo vetorizado, da interface com o dispositivo simulado e dos totais |

Nos três primeiros ensaios, `NILC_CHOLESKY_REPAIR` foi tanto omitida quanto definida como 1. Em A, o programa de controle deliberadamente devolve 4 ao detectar o erro. Em B, exigimos sucesso. O teste de Cholesky aceita o recuo previsto para problemas mal condicionados e compara os casos aceitos com a referência. O teste de Householder inclui os históricos de dimensão 300 da #11. O emulador registrou acessos a registradores de sistema desconhecidos e o convidado informou falhas na inicialização da política de frequência e no acesso aos contadores de desempenho. Usamos apenas os resultados funcionais dos programas. Estes ensaios não executam toda a CLI em AVX-512, tampouco medem desempenho ou validam uma GPU.

Fizemos duas execuções de cada revisão, recompilando os programas do sistema convidado em cada uma. Os seis binários de [6a15be2](avx512-6a15be2.sha256) foram idênticos nas duas execuções e coincidiram com os de [6aff89b](avx512-6aff89b.sha256) e [ccebc8b](avx512-ccebc8b.sha256). Em relação a [96b2be6](avx512.sha256) mudou somente o binário do ensaio de pares. As oito verificações funcionais deram os mesmos resultados nas oito execuções. A [saída dos testes](avx512.txt) omite as mensagens de inicialização do sistema. `status` e `expected` contêm o estado de espera de `waitpid`. O valor 1024 representa o código de saída 4. Usamos o kernel `linux-image-6.12.122+deb13-cloud-amd64` versão `6.12.122-1` no sistema convidado e o pacote `bochs 3.0+dfsg-1` do Debian no emulador. O SHA-256 do pacote do kernel foi `6eb2c0723f3f45efc42ffdc17b030d323927eeead36f9fde107d7b640fa3a27c`. O procedimento escolhe a versão oferecida pelo repositório Debian no momento da reconstrução. Compare também os resultados funcionais se as versões ou os hashes mudarem.

O [reprodutor](../../tools/validation/avx512/run.sh) extrai os arquivos diretamente das duas revisões, sem modificar o diretório de trabalho. Use Python 3 e Docker com suporte a compilação em contêineres Linux AMD64. No Mac, a imagem do emulador é ARM64. Para outro host, compile essa imagem na arquitetura local. O diretório de saída precisa ser novo. Nenhum documento, modelo linguístico ou acesso à rede é necessário durante a execução dos binários.

```bash
p=tools/validation/avx512
export COMPILER=nilc-avx-compiler:study EMULATOR=nilc-avx-guest:study
export NILC_AVX_REVISION=$(git rev-parse 6a15be2)
docker build --platform linux/amd64 --target compiler -t "$COMPILER" "$p"
docker build --target emulator -t "$EMULATOR" "$p"
mkdir -p "$PWD/build"
bash "$p/run.sh" "$PWD/build/avx-study"
```
