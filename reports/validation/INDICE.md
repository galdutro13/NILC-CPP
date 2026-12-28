# Custo de preparação do índice lexical

O índice serve aos dois perfis. Cada pacote de modelos precisa do próprio índice. O [diagnóstico](performance/leitor/results.csv) da revisão [a3865ce](https://github.com/galdutro13/NILC-CPP/commit/a3865ce11f92b9c9950e15bd46f1e4e6aee21d89) mediu a construção em processo novo, com gravação em disco. A versão corrigida demorou mais nos dez pares. A mediana das razões de tempo B/A foi +2,14% (IC de 95% de +1,35% a +3,01%). Nesse ensaio A usa os recursos originais e B os corrigidos. As listas têm conteúdo e tamanho distintos.

## Isolar o custo das tabelas

O [programa de diagnóstico](../../tools/validation/index_cost.py) compila em diretórios próprios as revisões que alteraram o índice. Ele mede a construção de `lexical::Data` e cada uma das nove passagens de leitura com conversão, inserção na tabela e validações feitas dentro do leitor. O tempo total também inclui preparação, leitura dos padrões e validações entre tabelas. Ficam de fora o cálculo dos hashes de entrada e a serialização do índice. Portanto, só a medição pareada da CLI decide sobre o efeito da mudança no uso normal.

Os modelos partem de A. A cada etapa substituímos cumulativamente `freq.tsv` na #14, `brwac.tsv` na #29, `delaf.tsv`, `hyp.tsv` e `nouns.tsv` na #15 e `patterns.json` na penúltima etapa. Os outros arquivos consultados na construção do índice são idênticos. A troca posterior dos padrões permite isolar as mudanças anteriores no leitor. Os estados intermediários são combinações de controle para essa medição.

Cada uma das oito versões passou por um aquecimento e oito medições. Depois do aquecimento, cada uma ocupa uma vez cada posição na sequência e precede cada outra versão uma vez nos blocos. Os [dados individuais](performance/leitura-indice.csv) estão em nanossegundos. A tabela mostra medianas em milissegundos. Os tempos por coluna são medianas separadas.

| Etapa | Total | BRA | Frequência | Hiperônimos | brWaC | TeP | DELAF | Nomes | Psicolinguísticas | LSA |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 9982d77 | 643,50 | 226,84 | 87,69 | 30,15 | 118,71 | 5,40 | 97,68 | 7,15 | 16,93 | 30,67 |
| b40fe79 | 641,95 | 226,05 | 88,95 | 30,38 | 118,30 | 5,33 | 96,71 | 7,14 | 17,13 | 30,84 |
| 9320276 | 641,65 | 226,40 | 88,97 | 29,93 | 118,53 | 5,33 | 97,11 | 7,07 | 17,23 | 30,67 |
| f21826e | 650,53 | 225,75 | 89,39 | 31,43 | 118,34 | 5,32 | 104,99 | 7,08 | 17,03 | 30,39 |
| 738c77c | 654,29 | 226,67 | 89,23 | 31,43 | 119,40 | 5,39 | 105,90 | 7,13 | 16,98 | 30,91 |
| d8523be | 652,30 | 226,92 | 88,94 | 31,21 | 118,29 | 5,35 | 104,92 | 7,14 | 17,01 | 30,69 |
| a3865ce | 654,45 | 227,41 | 89,40 | 31,28 | 118,52 | 5,36 | 105,25 | 7,14 | 17,17 | 30,80 |
| Blocos em 4e37c9c | 493,36 | 182,71 | 51,94 | 20,80 | 96,66 | 3,70 | 79,84 | 4,09 | 17,13 | 14,45 |

A primeira elevação consistente do tempo total entre as etapas isoladas aparece no commit [f21826e da #15](https://github.com/galdutro13/NILC-CPP/commit/f21826ebc486626569504a2c117da802f59c0723). Em todos os oito blocos o tempo total aumentou, assim como o de DELAF e hiperônimos. A mediana das razões do mesmo bloco foi +1,39% no total, +8,31% no DELAF e +5,10% nos hiperônimos. Essa etapa mudou em conjunto os arquivos e o leitor. Cada registro de DELAF passou a informar se o lema foi escolhido. O leitor valida a política comum, as escolhas repetidas e as alternativas sem escolha, mantendo ainda a busca geral. Na #14 observamos uma pequena elevação no componente de frequência, sem a mesma regularidade no tempo total.

O [leitor em blocos de 4e37c9c](https://github.com/galdutro13/NILC-CPP/commit/4e37c9c4c8dfe7bd0800bd2a639e75b1c3144eff) mantém os dados e as verificações de `a3865ce`. Ele reduziu a mediana das razões do tempo total em 24,61% e foi mais rápido nos oito blocos. As diferenças individuais foram de 90,31 a 164,61 ms. Esta atribuição de custo usa uma compilação instrumentada. A comparação com A para decidir sobre o produto aparece no [relatório de desempenho](DESEMPENHO.md).

## Integridade dos resultados

O [leitor em blocos](../../src/lexical_lines.hpp) lê até 32 KiB por vez. Entrega diretamente os registros inteiros como vistas e reúne em uma cadeia temporária as linhas divididas. Não há limite novo para o comprimento de uma linha. O [teste unitário](../../tests/lexical_lines.cpp) compara byte a byte com `std::getline` nos casos de fronteira, incluindo linha final sem quebra, linhas vazias, U+0000, acentos, quebras entre bytes de uma mesma letra e registros com mais de quatro blocos. O teste também exige sinalização de falhas de leitura.

Nas nove construções de cada versão, os hashes internos das cinco seções foram estáveis. Os da candidata foram idênticos aos da versão `a3865ce`. Comparamos também na CLI o arquivo completo de 355.846.057 bytes com o índice corrigido congelado. Ambos tiveram SHA-256 `e9caa389faa5b238b324df8e017b0d409f075cc8b7d2f2b3e6ea0a61728f2a90` e a comparação byte a byte passou. Repetimos as verificações de [lemas](../../tests/lemmas.py), [frequências](../../tests/frequencies.py) e [carga do índice](../../tests/index.py), incluindo os modos de trigramas.

## Memória durante a construção

Na [rodada da CLI com o leitor em blocos](performance/blocos/results.csv), o tempo em relação a A caiu 21,41% (IC de 95% de −22,03% a −19,49%). O pico de memória aumentou 0,026% (IC de 95% de +0,009% a +0,041%). Essa diferença pequena ultrapassou o critério registrado para memória.

O [ajuste em 6aff89b](https://github.com/galdutro13/NILC-CPP/commit/6aff89b1a5511c6986b7dd728c353f0b1b250914) evita realocações sucessivas da tabela de escores, reservando capacidade inicial para 27.000 elementos. O arquivo contém 26.874 linhas e o índice mantém uma posição para ausência. A capacidade pode crescer em modelos maiores. No [ensaio dirigido](performance/reserva.csv) com os mesmos modelos de B, o pico caiu em cada um dos seis pares medidos, com medianas de 418,83 e 418,63 MiB. Todas as 14 construções, incluindo aquecimento, reproduziram o índice congelado byte a byte.

## Reproduzir no Mac

Parta do [ambiente do ensaio](../../docs/BENCHMARK_CORRECOES.md), com o histórico Git acessível. `AM` e `BM` são as pastas privadas de modelos de A e de B. Para reproduzir a tabela use o checkout de `4e37c9c`, um destino novo e o mesmo compilador em todas as etapas.

```bash
python tools/validation/index_cost.py "$AM" "$BM" "$P/index-cost"
ctest --test-dir "$BUILD" -R 'lexical-line-equivalence|model-index' --output-on-failure
"$CLI_ANTERIOR" index --models "$BM" --output "$P/antes.idx"
"$CLI_NOVA" index --models "$BM" --output "$P/depois.idx"
cmp "$P/antes.idx" "$P/depois.idx"
```

Para a comparação binária, `CLI_ANTERIOR` é o executável de `a3865ce` e `CLI_NOVA` o da revisão com o leitor em blocos. Execute ambos na mesma máquina, com a mesma biblioteca padrão. O índice é um cache local que depende da implementação de `std::hash`.

Para medir a reserva, use `4e37c9c` à esquerda e `6aff89b` à direita. Execute os mesmos comandos de construção com `/usr/bin/time -l` em caminhos de saída novos, na ordem direita e esquerda no aquecimento. Nos seis pares seguintes, alterne a ordem começando pela esquerda no primeiro par. Confira a saída de cada execução com `cmp`. No CSV, `wall` mede o processo e seu invólucro em segundos. O campo `rss_mib` expressa o pico residente em MiB.
