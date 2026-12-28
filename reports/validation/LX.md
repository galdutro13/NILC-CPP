# Onde o LX volta a separar uma palavra

**A entrada do analisador de constituintes tem uma regra adicional.** No [NILC-Metrix corrigido](https://github.com/galdutro13/nilcmetrix/blob/a0d1f264e12a2d1ae668ac39283bf40702597a84/text_metrics/resource_pool.py#L662-L679), o adaptador de LX une os tokens de cada sentença com espaços. O leitor de entrada do JAR ainda passa a linha por `WhitespaceTokenizer` mesmo com `-tokenized`. O analisador de dependências recebe a lista original. A diferença dá origem a duas contagens legítimas de posições para a mesma sentença.

Esta é a segunda parte da [#30](https://github.com/galdutro13/NILC-CPP/issues/30). Após a [correção da classe de espaços](SEPARADORES.md), o motor [ccebc8b](https://github.com/galdutro13/NILC-CPP/commit/ccebc8bde6175b71f1147f861be804eab9db1765) já preservava as fronteiras gerais do Python nos exemplos. Ao consultar as 152 métricas diretamente nos dez exemplos com U+180E, [40 divergências persistiram](spacing-reference-ccebc8b.json). Todas se concentraram em cinco estatísticas da árvore. Em [6a15be2](https://github.com/galdutro13/NILC-CPP/commit/6a15be29ca78c7ed45408cf3d10ab47f9cb7164a), a separação adicional foi aprovada e implementada **exclusivamente na entrada do LX**. O leitor de palavras, a pontuação, os rótulos morfossintáticos e o Malt continuam usando a segmentação geral.

## Exemplo mínimo

Em `Casa\u180eescola.`, `\u180e` representa um único caractere. O Python entrega os tokens `Casa\u180eescola` e `.`. As folhas observadas no LX são `Casa`, `escola` e `.`. A sentença contém uma palavra pela definição do tokenizador compartilhado.

| Medida | ccebc8b | 6a15be2 | NILC-Metrix |
| --- | ---: | ---: | ---: |
| Palavras | 1 | 1 | 1 |
| Razão de pontuação | 0,5 | 0,5 | 0,5 |
| Distância média de dependência | 0 | 0 | 0 |
| Posições no LX | 2 | 3 | 3 |
| Yngve | 0,5 | 1 | 1 |
| Frazier | 3 | 3,5 | 3,5 |
| Mínimo, média e máximo do sintagma nominal | 0 | 2 | 2 |
| Desvio do comprimento do sintagma | 0 | 0 | 0 |

Esse efeito pode alterar comparações de complexidade entre textos de fontes que empregam marcas invisíveis com frequências diferentes. O exemplo ilustra o mecanismo. O sinal e o tamanho do efeito em outros textos dependem da árvore e da posição da marca.

## Verificação

- O [ensaio do JAR](../../tools/validation/LxSpace.java) intercalou cada um dos 1.112.064 valores escalares Unicode entre `a` e `b`. Em 26 casos o leitor emitiu dois tokens. Apenas U+180E, U+200B e U+2060 estão fora dos 29 espaços de `str.isspace()`. Os seis exclusivos do Python pertencem à etapa anterior ao LX. A política acompanha o JAR fixado no estudo. Não é uma proposta de tratar essas três marcas como espaços no português em geral.
- O [adaptador](../../src/ptb.hpp) só refaz a lista se a linha contiver alguma das três marcas. Fragmentos vazios são descartados. A [chave de cache, a conferência de posições e os limites](../../src/engine.cpp) usam a sequência do LX antes dos escapes PTB. Se a sentença perder todas as posições, o motor registra uma árvore incompleta. As seis métricas de constituintes ficam ausentes conforme a [#31](https://github.com/galdutro13/NILC-CPP/issues/31). As demais análises prosseguem. O modo estrito recusa o lote.
- Os [três testes de regressão](../../tests/syntax_regression.py) revelaram 11 falhas em ccebc8b e passaram após a correção. Incluem uma palavra que se desdobra em 699 posições seguidas do ponto final, sentenças sem folhas, análise com cache e sem cache e preservação dos resultados de dependência. Os [testes do adaptador](../../tests/parser.cpp) incluem escapes, caracteres adjacentes, marcas nas bordas, entrada vazia e controles com U+00AD, U+200C, U+200D e U+FEFF.
- Nos dez textos de U+180E, a comparação direta passou de 1.480 para **1.520 acertos em 1.520 resultados**. No painel de 50 entradas sintéticas, o NILC-Metrix publicou 464 escores e reportou 36 exceções em seis textos. O C++ anterior divergiu em 179 valores e publicou números em todos os 36 casos de falha. O novo motor acertou os 464 escores e os 36 estados, com seis diagnósticos de árvore incompleta. Todos os números foram comparados nas cinco casas publicadas. Os estados de erro foram verificados separadamente.
- A conferência entre CLI e API em 365 entradas cobriu 108.405 posições. Ao trocar ccebc8b por 6a15be2, as 52.925 de `core` foram preservadas. Em `full`, 120 de 55.480 mudaram, todas nos 30 exemplos com uma das marcas. Foram 30 mudanças de Yngve, 18 de Frazier e 24 em cada uma das três medidas de posição do comprimento dos sintagmas. O desvio não mudou nesses exemplos. As comparações usam painéis parcialmente sobrepostos e não devem ser somadas para obter um número de textos independentes.

O [registro agregado](lx-6a15be2.json) contém as identificações de binários e recursos, os resultados por métrica e as falhas por exemplo sintético. O [censo da edição brasileira](spacing.json) contém 0, 458 e 13 textos com U+180E, U+200B e U+2060, respectivamente. Contar portadores de uma marca não estima quantos resultados mudam.

## Reprodução

Usar o [ambiente de validação](../../docs/CAROLINA.md) e diretórios novos e privados em `OUT`. `JAR` aponta para `stanford-parser-2010-11-30/stanford-parser.jar` do pacote fixado e `API_LX` para `bench-api` da versão 6a15be2. Em `lx_spacing.py` a execução do motor anterior gera `summary.json` e termina com erro de comparação. Conferir essa causa antes de repetir com o novo motor. As chamadas seguintes reutilizam o registro da consulta Python somente após conferir identidade, conteúdo e inventário.

```bash
V=tools/validation
shasum -a 256 "$JAR"
java -Xmx180m -classpath "$JAR" "$V/LxSpace.java"
python "$V/lx_spacing.py" "$R" "$REDE" "$OUT/original" \
  --native "$CLI_CCEBC8B" "$BM" "$OUT/antes"
```

```bash
python "$V/lx_spacing.py" "$R" "$REDE" "$OUT/original" \
  --native "$CLI_LX" "$BM" "$OUT/depois"
python "$V/spacing_effects.py" native "$CLI_CCEBC8B" "$CLI_LX" \
  "$API_LX" "$BM" "$INDEX_B" "$OUT/efeito-lx" --lx
python "$V/spacing_effects.py" direct "$OUT/efeito-lx" "$R" "$REDE" --memory 2950m
```

## Avaliação dos documentos expostos no Carolina

A amostra principal contém apenas um texto com U+200B. Por isso fazemos uma segunda análise em todos os corpos elegíveis que contêm uma ou mais marcas. Trata-se de uma enumeração adicional das ocorrências na edição congelada, separada das estimativas ponderadas dos 1.200 documentos. Os 554 arquivos passam pela mesma conferência de hashes, língua, extração de parágrafos e ordem do quadro original. Cada corpo entra uma única vez. Comparamos as duas revisões com os mesmos modelos e exigimos igualdade de todas as posições de `core`, da distância de dependência em `full` e das colunas comuns entre os perfis. Contamos alterações nas seis colunas do LX separadamente de mudanças nos diagnósticos técnicos. Uma árvore pode ter mais posições sem que isso altere um escore publicado.

O [programa de comparação](../../tools/validation/lx_census.py) verifica a integridade de cada lote na retomada. O [controle direto](../../tools/validation/lx_reference.py) usa as seis funções de R com as entradas integrais. Começa pelos textos com alguma mudança na saída, alternando comprimentos curtos e longos dentro de cada grupo. Uma consulta parcial fornece apenas os escores realmente observados. O tempo e a memória de execução podem limitar a cobertura. A frequência das diferenças nesse grupo dirigido não deve ser generalizada aos demais textos. Os [testes de contagem](../../tests/lx_controls.py) distinguem presença de um caractere, mudança de escore, falha local, alteração de diagnóstico e ausência de resposta.

```bash
umask 077
python tests/lx_controls.py
python "$V/lx_census.py" extract "$CAROLINA" "$OUT/censo-lx"
python "$V/lx_census.py" run "$OUT/censo-lx" "$CLI_CCEBC8B" "$CLI_LX" "$BM"
python "$V/lx_reference.py" "$OUT/censo-lx" "$R" "$REDE" "$OUT/referencia-lx"
python "$V/lx_reference.py" "$OUT/censo-lx" "$R" "$REDE" "$OUT/referencia-lx" \
  --check --output "$OUT/referencia-lx.json"
```

Os diretórios intermediários contêm corpos, metadados ou valores individuais. Apenas os resumos agregados podem ser compartilhados. O parâmetro `--budget` limita o início de novas consultas em cada execução. Ao repetir o comando com o mesmo diretório, os registros já completos passam por verificação de integridade. A opção `--check` não inicia consultas. Para refazer uma tentativa interrompida, usar outro destino.
