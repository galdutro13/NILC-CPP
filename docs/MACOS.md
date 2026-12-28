# NILC-CPP nativo para macOS em Apple Silicon

Com os modelos exportados, o Mac compila e executa a biblioteca C++23, a indexação e a CLI Parquet em ARM64. O perfil `core` oferece 145 métricas e o `full` inclui as sete métricas sintáticas adicionais. Os modelos são preparados [separadamente](../README.md#preparação-local) e não acompanham o repositório.

Esta revisão mudou sete recursos. Preserve os modelos, os índices e o executável da versão anterior em uma pasta separada. Os exemplos usam `build/corrigido` para a candidata. A [descrição dos controles](CONTROLES.md) identifica as revisões e explica como reproduzir as decisões que diferem do Python.

## Compilar

Abra um terminal ARM64 na raiz do projeto. Use as Command Line Tools do Xcode, Homebrew nativo e Python ARM64. O exemplo usa `uv` para isolar as ferramentas. Se já tiver o ambiente, basta ativá-lo, definir `D` e executar os dois comandos de compilação.

```bash
brew install libomp lapack icu4c json-c pcre2
uv venv --python 3.13 build/venv
source build/venv/bin/activate
uv pip install 'cmake>=3.25,<4' ninja pyarrow==21.0.0 numpy
export D="$PWD/build/corrigido"
bash tools/build_macos.sh
cmake --build "$D/mac" --target nilc-text
```

O [script](../tools/build_macos.sh) usa `D` para a pasta de trabalho (padrão `$PWD/build`), `BUILD_DIR` para os binários (padrão `$D/mac`) e `PY` para o interpretador (padrão `python3`). Se necessário, baixa KenLM 0.3.0 e confere o SHA-256 antes da extração. Para usar fontes já disponíveis, defina `KENLM` com o caminho absoluto da árvore original. O CMake trabalha em uma cópia privada.

A CLI usa as bibliotecas nativas Arrow e Parquet do PyArrow 21. Mantenha a pasta do ambiente Python no lugar, mesmo ao executar a CLI sem ativá-lo. O executável não inicia o interpretador. Após mover a pasta ou trocar de arquitetura, use um novo `BUILD_DIR` e recompile.

## Usar a biblioteca

Coloque os modelos em `$D/models`. O exemplo [nilc-text](../examples/text.cpp) lê todo o texto da entrada padrão como um documento UTF-8 e escreve 152 linhas com o nome e o valor de cada métrica separados por tabulação.

```bash
export D="$PWD/build/corrigido"
printf '%s' 'O gato preto dorme no sofá. A menina lê um livro.' |
  OMP_NUM_THREADS=2 "$D/mac/nilc-text" "$D/models"
```

No teste local, o resultado inclui `words = 11`, `sentences = 2` e `flesch = 104.81614`. Para integrar a [API](../include/nilc/engine.hpp) em outro alvo CMake, vincule-o a `nilc` com `target_link_libraries(meu_programa PRIVATE nilc)`. Reutilize a instância entre lotes.

```cpp
#include <nilc/engine.hpp>

nilc::Engine engine("build/corrigido/models", {}, nilc::Profile::core);
auto rows = engine.process_batch({"O gato dorme.", "A menina lê."});
double words = rows.at(0).at("words");
```

Para distinguir os estados, chame `nilc::is_missing`, `nilc::is_query_error` e `nilc::is_syntax_error` antes de testar `std::isnan`. O exemplo escreve `missing`, `query_error` e `syntax_error`, respectivamente. No Parquet, esses três estados aparecem como nulos. Para investigar uma falha de análise sintática, guarde a saída de diagnóstico da CLI ou passe um vetor de `nilc::Diagnostics` à API. O método `process_dense` recebe vistas dos textos e devolve nomes de colunas e valores contíguos por linha.

## Processar Parquet

A entrada deve conter as colunas UTF-8 não nulas `document_id` e `text`. O exemplo pressupõe os 12 textos oficiais em `$D/data/official.parquet`. Para produzir uma entrada própria, use o mesmo esquema.

```bash
export D="$PWD/build/corrigido"
bin="$D/mac/nilc-cpp"
run=$(mktemp -d "$D/mac/run-XXXXXXXX")
"$bin" index --models "$D/models" --output "$run/local.idx"
"$bin" extract --profile full --threads 4 --models "$D/models" \
  --index "$run/local.idx" --input "$D/data/official.parquet" \
  --output "$run/official-full.parquet"
```

Use um nome novo para cada saída. O índice é opcional e pertence à combinação local de modelos e biblioteca padrão C++. Gere-o no Mac, pois as verificações usam `std::hash`. Para processar sem índice, omita a chamada a `index` e o argumento `--index`. A publicação atômica exige um volume com suporte a links físicos.

## Dependências numéricas e testes

O [CMake para macOS](../cmake/macOS.cmake) usa BLAS e LAPACK LP64 do Netlib via Homebrew para a projeção LSA. Substituir o Netlib pelo Accelerate nessa etapa produziu diferenças em `lsa_span_mean` e `lsa_span_std` nos casos `switch` e `empty-first`, próximos da transição de 300 sentenças. Netlib 3.12.1 reproduziu os resultados do binário Linux ARM64 anterior nos casos testados.

Com SDK e sistema macOS 15 ou posteriores, a [otimização dos pares](../reports/validation/MOMENTOS.md) usa duas rotinas do Accelerate apenas para os produtos em dupla precisão do segundo momento. O restante mantém os caminhos portáteis, com OpenMP e sem CUDA. O alvo CMake `nilc` inclui a dependência do framework do sistema. Na vinculação manual de `libnilc.a`, inclua `-framework Accelerate` depois do Netlib. O CTest exercita os dois caminhos de pares em `pair-equivalence` e `pair-apple-equivalence`.

Nos dois perfis, o leitor do KenLM abre o arquivo por mapeamento no Mac. As páginas são lidas conforme o uso. Quando o motor também mapeia as tabelas de trigramas, essa escolha evita manter outra cópia integral em memória. Preserve os arquivos de modelos sem alterações enquanto estiverem em uso. Para confrontar as pontuações do motor otimizado com o leitor de referência em cada sentença, defina `NILC_VERIFY_GRAM=1`.

Para a suíte completa, além dos modelos, forneça `$D/data/official.parquet` e `$D/data/official.ref` (JSON por linha com `id` e `values`). Os testes de Cholesky específicos de AVX-512 aparecem como ignorados em ARM64.

```bash
source build/venv/bin/activate
export D="$PWD/build/corrigido" NILC_CLI="$PWD/build/corrigido/mac/nilc-cpp"
ctest --test-dir "$D/mac" --output-on-failure
file "$NILC_CLI" "$D/mac/nilc-text"
otool -L "$NILC_CLI"
python tests/text_cli.py "$D/mac/nilc-text"
```

O [teste de texto](../tests/text_cli.py) inicia um motor por documento e compara a saída com a CLI Parquet. Abrange os 12 textos oficiais, 53 sintéticos, uma entrada só de pontuação e uma com falha sintática localizada. Para `sentence_length_min` e `sentence_length_max` sem observações, verifica a conversão histórica do NaN aritmético em nulo no Parquet.

Para testar a equivalência entre sistemas, use o [comparador](../tests/portability.py) e a mesma revisão em ambos. Defina `D` e `NILC_CLI` conforme a instalação de cada sistema. Na origem, crie uma referência em pasta nova. Transfira essa pasta e os mesmos recursos para o Mac. Gere o índice no destino.

```bash
# Origem
python tests/portability.py "$D/controle-b" --freeze

# Mac, após copiar os controles e ajustar as variáveis
python tests/portability.py "$D/controle-b"
```

A comparação confere os hashes das entradas e dos modelos, a ordem dos documentos, o esquema, as máscaras de nulos e os valores publicados, sem arredondamento adicional. Ela cobre os dois perfis com e sem índice. A suíte de integração reconstrói os [valores esperados da candidata](CONTROLES.md) nos 12 textos oficiais.

## Validação histórica do porte anterior às correções

Ambiente verificado em macOS 27.3 ARM64, Apple Clang 21, CMake 3.31.10, Ninja 1.13.2, libomp 23.1.8, ICU 79.1, KenLM 0.3.0 e PyArrow 21.0.0. A referência foi a revisão `c5469af` em Linux ARM64, com BLAS ordenada desativada. Os arquivos locais `hyp.tsv`, `tep.tsv` e `lx.model` diferiam em SHA-256 da captura histórica publicada. Ambas as execuções usaram a mesma captura local.

| Entradas | Valores em core | Valores em full | Diferenças com e sem índice |
| --- | ---: | ---: | ---: |
| 12 oficiais | 1.740 | 1.824 | 0 |
| 53 sintéticas | 7.685 | 8.056 | 0 |

Esses números descrevem os casos avaliados. A comparação de desempenho em Linux x86-64 e CUDA requer o [ensaio no servidor](BENCHMARK_LINUX.md).
