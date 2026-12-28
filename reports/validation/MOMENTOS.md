# Custo do desvio de todos os pares

A [#10](https://github.com/galdutro13/NILC-CPP/issues/10) exige a média e o desvio populacional dos mesmos `n(n−1)/2` cossenos. Eliminar os pares entre parágrafos do cálculo do desvio altera a população. O caso de várias sentenças isoladas em parágrafos diferentes deixa isso claro. A [correção](https://github.com/galdutro13/NILC-CPP/commit/8ee1095b1551d8bb4719804c04772fa0abefd9da) exigiu trabalho adicional sobre os pares com vetores em dupla precisão.

## Localização do custo

Em `core`, com uma thread, índice próprio e 40 documentos do [painel de textos longos](performance/workload.csv), medimos a etapa `pairs` com `NILC_DETAIL=1`. Isolamos primeiro a introdução do novo desvio e depois a otimização, com os mesmos modelos corrigidos nas duas comparações. Houve uma passagem de aquecimento e seis pares alternados por comparação. São medianas em milissegundos de trabalho acumulado, com instrumentação. Os intervalos `extra` incluem `pairs` e `span`. Não somar esses números nem interpretá-los como vazão.

| Motor | Pares | Projeção | Etapa que inclui ambos |
| --- | ---: | ---: | ---: |
| [f9b821e](https://github.com/galdutro13/NILC-CPP/commit/f9b821eb64c200f0b38523ca5bd57b35a06f2e8e) | 161,78 | 133,95 | 297,46 |
| [8ee1095](https://github.com/galdutro13/NILC-CPP/commit/8ee1095b1551d8bb4719804c04772fa0abefd9da) | 351,14 | 134,09 | 486,76 |
| [96b2be6](https://github.com/galdutro13/NILC-CPP/commit/96b2be6bb7e4dba94a945152cf5938bf66cfe719) | 353,69 | 114,12 | 469,48 |
| [30b8a61](https://github.com/galdutro13/NILC-CPP/commit/30b8a61c03600d36e4896a471c4dbb82320751bd) | 131,72 | 114,58 | 248,54 |

Só `lsa_all_std` mudou na primeira comparação, em 40 de 40 documentos. A contagem permaneceu em 37.745 sentenças. A otimização da segunda comparação reduziu a mediana dos pares em 62,8% com os arquivos de saída idênticos byte a byte. Consulte as medições sem instrumentação na [avaliação do produto](DESEMPENHO.md). O [registro de atribuição](performance/causa-pares.csv) inclui aquecimento (`−1`), ordem, hashes dos binários e dos Parquets. Os tempos no CSV estão em segundos.

## Contagem sem alterar o peso de cada sentença

A [implementação](../../src/pairs.hpp) mantém o denominador original, inclusive para vetores nulos. Separa as linhas em precisão simples e dupla, pois a regra para o produto depende da classe das duas linhas. Dentro de uma classe, identifica grupos comparando a norma e as 300 coordenadas por representação binária. Não basta coincidir a direção, o lema, o texto ou a norma.

Se duas linhas de grupos distintos têm multiplicidades `a` e `b`, seu cosseno e seu quadrado entram `ab` vezes nos momentos. Dentro de um grupo de tamanho `a`, cada um entra `a(a−1)/2` vezes. Avaliamos explicitamente o cosseno da linha consigo mesma. Por exemplo, para `(1,1,0,…,0)` em precisão simples, a norma arredondada ao quadrado fica abaixo de 2 e o cosseno computado excede 1 por uma unidade da última casa binária. Forçar o resultado a 1 alteraria a conta.

- Entre vetores em precisão simples preservamos o resultado de cada produto, inclusive a ordem das 300 adições e a precisão da divisão. Reduzimos os resultados em dupla em painéis de até 16 parcelas, com compensação entre painéis. Na CUDA a ordem original das linhas e os limiares de despacho permanecem intactos.
- Para a parcela da média que envolve pelo menos um vetor em dupla, mantemos a soma fatorada anterior sobre as ocorrências. Ela já inclui os pares internos dos grupos em dupla.
- Para o segundo momento escalamos cada vetor normalizado pela raiz quadrada da multiplicidade. O quadrado do produto entre grupos passa a incorporar os dois pesos. Para poucos vetores em dupla, calculamos blocos dos produtos entre essas linhas e as demais, usando somente o triângulo estritamente inferior entre as próprias linhas em dupla. Para muitos, `D` e `S` denotam as matrizes de linhas escaladas em dupla e simples. Com `G = DᵀD` e `H = SᵀS`, a contribuição entre grupos é `(‖G‖²_F − Σᵢ ‖dᵢ‖⁴)/2 + ⟨G,H⟩_F`. O termo subtraído remove a diagonal dos grupos, e as repetições internas entram pela conta explícita acima.

O [cálculo dos momentos](../../src/pair_moments.hpp) continua limitado a painéis e matrizes pequenas, sem reservar uma lista quadrática de cossenos. Os [blocos portáteis](../../src/pair_blocks.hpp) compartilham os operandos entre saídas independentes. Em macOS com SDK e sistema a partir da versão 15, o [caminho Accelerate](../../src/moment_apple.cpp) usa somente `cblas_dsyrk` e `cblas_dgemm` com a interface nova para o segundo momento. A configuração de uma thread fica restrita à chamada e é restaurada. Se o sistema não oferecer o recurso, segue o caminho portátil. A projeção LSA continua vinculada ao Netlib LP64.

## Precisão

O produto em precisão simples segue a ordem original. A redução das parcelas ponderadas e o cálculo dos momentos mistos podem alterar bits intermediários em dupla precisão. Para vetores normalizados, a soma dos módulos dos produtos coordenada a coordenada é limitada pelo produto das normas. A escala por multiplicidade introduz os mesmos pesos no limite e no denominador. Cada produto tem no máximo 300 termos. Cada bloco de Gram reúne no máximo 128 linhas. No produto de matrizes simétricas acumulamos cada linha antes da compensação. A guarda da média fica em `32 ε (300+n)`. Para o desvio, com média `μ`, comparamos a variância à fronteira decimal ao quadrado com margem `10⁻¹² + 16 ε (⌊n/128⌋ + n |μ|)`. A parcela fixa cobre milhares de unidades de arredondamento em dupla. A variável cobre a acumulação dos blocos e a propagação do erro da média. A avaliação no espaço da variância evita dividir pelo desvio perto de zero. São guardas internas conservadoras, sem relaxar a igualdade publicada. Em caso de proximidade da fronteira, o motor volta à enumeração de referência sem agrupamento.

Os [testes C++](../../tests/pairs.cpp) confrontam os dois momentos com enumeração direta, incluindo comprimentos que atravessam as transições de kernel, as quatro combinações de repetição e precisão, fronteiras decimais e vetores nulos. Um dispositivo simulado verifica se o caminho de despacho preserva a quantidade original de vetores simples não nulos. No Mac conferimos o passo das matrizes, o resultado das duas rotinas de multiplicação e a restauração da configuração de threads. As duas variantes de teste passaram com `NILC_VERIFY_PAIRS=1`. A inspeção de símbolos de `nilc-cpp` por `nm -um` confirmou `_dgelsd_` em `liblapack` e `_cblas_dsyrk$NEWLAPACK` e `_cblas_dgemm$NEWLAPACK` no Accelerate.

## Custo de carga do KenLM

Na versão `30b8a61` ainda havia uma perda de vazão da CLI em quatro threads no painel longo e um aumento do pico de memória em uma thread. O motor de trigramas já mapeava suas tabelas. No Mac, sem `MAP_POPULATE`, o leitor de referência do KenLM 0.3.0 com `POPULATE_OR_READ` ainda copiava o modelo inteiro para o heap. Esse custo preexistia à revisão e se somava às variações de carga e memória das novas rotinas.

O [ajuste em fb472b2](https://github.com/galdutro13/NILC-CPP/commit/fb472b27df1e2df1094cbea9b8b3c63b031724ee) escolheu `POPULATE_OR_LAZY` quando o motor usava as tabelas de trigramas. Naquele commit o leitor principal ainda mantinha o comportamento antigo quando o motor otimizado estava desativado. Em Linux com `MAP_POPULATE`, os dois modos do KenLM 0.3.0 usam o mesmo caminho.

A [medição dirigida](performance/carga-kenlm.csv) antes e depois dessa alteração usou os mesmos 40 documentos, em `core` com índice, na CLI do Mac. As saídas dos dois lados em todas as 20 passagens tiveram o mesmo SHA-256. Cada linha da tabela resume quatro pares alternados, após um par de aquecimento. O objetivo é isolar a mudança, mantendo a avaliação confirmatória de dez pares separada.

| Threads | Inicialização em ms antes → depois | Parede em ms antes → depois | Pico em MiB antes → depois |
| ---: | ---: | ---: | ---: |
| 1 | 468,79 → 316,03 | 1.093,38 → 928,45 | 3.883,38 → 2.148,67 |
| 4 | 403,94 → 245,26 | 644,28 → 472,39 | 3.911,25 → 2.174,09 |

Para reproduzir a segunda comparação, use o laço abaixo com quatro pares medidos, cada quantidade de threads e `NILC_TIMING=1` no lugar de `NILC_DETAIL`. Em Bash, preceda a CLI por `/usr/bin/time -l`. No CSV, `left` é `30b8a61` e `right` é `fb472b2`. O tempo de inicialização vem de `startup`, o tempo de parede é medido em torno do processo inteiro incluindo o invólucro `time`, ambos em segundos, e o pico é o maior conjunto residente em MiB reportado pelo sistema.

Na [rodada de nove configurações](performance/trigramas/results.csv), a vazão já tinha melhorado. Em `full` com quatro threads na API e a amostra proporcional, o pico de memória ainda era 0,294% maior que em `9982d77`, com IC de 95% de +0,074% a +0,582%. O [ajuste em a3865ce](https://github.com/galdutro13/NILC-CPP/commit/a3865ce11f92b9c9950e15bd46f1e4e6aee21d89) estendeu o mapeamento sob demanda ao leitor principal. O [teste do índice](../../tests/index.py) verificou os perfis `core` e `full` nos modos `NILC_GRAM=0,1,2` com `NILC_VERIFY_GRAM=1` antes e depois desta mudança. A verificação por sentença confronta os caminhos otimizados com o leitor de referência bit a bit. Cada tabela reproduziu o controle do próprio perfil.

No [ensaio do leitor principal](performance/leitor-kenlm.csv), `left` é `fb472b2` e `right` é `a3865ce`. A CLI processou o mesmo painel de 40 documentos com `--profile full --threads 4 --batch-size 2048 --prefetch 0`. Houve um par de aquecimento e quatro pares medidos, alternando a ordem. As dez saídas tiveram o mesmo SHA-256. A mediana de inicialização foi de 422,15 para 267,01 ms, o tempo de parede foi de 3.063,36 para 2.913,60 ms e o pico de memória foi de 2.767,13 para 2.127,98 MiB. O tempo interno de trabalho do lote (`batch_work` em segundos, coluna `batch`) passou de 2.580,45 para 2.591,46 ms. O mapeamento pode deslocar leituras para o primeiro acesso. A vazão da API depois da carga é uma medida separada.

## Reprodução

Compile as revisões em diretórios distintos, como no [protocolo](../../docs/BENCHMARK_CORRECOES.md), e use os mesmos modelos corrigidos. Com `BIN1` e `BIN2` apontando para as duas CLIs de uma comparação, descarte a primeira passagem para o cálculo da mediana. Preserve os arquivos para conferir seus hashes e as colunas alteradas.

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
for rep in -1 0 1 2 3 4 5; do
  lados="a b"
  if (( rep % 2 )); then lados="b a"; fi
  for lado in $lados; do
    bin="$BIN1"
    if [ "$lado" = b ]; then bin="$BIN2"; fi
    NILC_DETAIL=1 "$bin" extract --profile core --threads 1 --batch-size 8192 \
      --prefetch 1 --audit 0 --models "$MOD" --index "$IDX" --input "$INPUT" \
      --output "$OUT/$lado$rep.parquet" 2>"$OUT/$lado$rep.log"
    awk '/^detail / {for(i=2;i<=NF;i++){split($i,v,"=");t[v[1]]+=v[2]}}
         END {print t["pairs"],t["span"],t["extra"]}' "$OUT/$lado$rep.log"
  done
done
```
