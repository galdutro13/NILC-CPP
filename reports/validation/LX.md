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
- Na [consulta direta das 152 métricas ao Python](lx-direct-6a15be2.json) nos 30 exemplos com uma das três marcas, os acertos passaram de 4.440 a **4.560 de 4.560**. Todos os 120 valores que mudaram passaram a coincidir com a referência. Os dez exemplos com U+180E estão incluídos nesses 30.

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
python "$V/spacing_effects.py" direct "$OUT/efeito-lx" "$R" "$REDE" --memory 2950m --lx
```

## Hífen opcional em uma linha isolada

O caractere U+00AD revelou outra consequência da [segunda tokenização antiga](https://github.com/galdutro13/NILC-CPP/issues/30). Na extensão dos contrastes a 35.907 documentos, um lote de 4.096 terminou com `LX tree has no leaves` em 9982d77. Uma linha de um texto continha exatamente quatro hifens opcionais. Apagando só esses caracteres, a versão anterior completou a análise. Preservando-os, a falha se repetiu com o documento isolado. Um único U+00AD já basta para reproduzi-la.

O [tokenizador anterior](https://github.com/galdutro13/NILC-CPP/blob/477292980739a5c75d7fb206abb51c4adadf93cf/src/ptb.hpp) retirava o hífen opcional. Um terminal vazio ficava [sem folha](https://github.com/galdutro13/NILC-CPP/blob/477292980739a5c75d7fb206abb51c4adadf93cf/src/search.hpp#L224-L232) e, se não houvesse outras, o cálculo dos escores da árvore [interrompia o processamento](https://github.com/galdutro13/NILC-CPP/blob/477292980739a5c75d7fb206abb51c4adadf93cf/src/lx.hpp#L192-L194). A interrupção ainda ocorreu em 4772929. A [correção da #30](https://github.com/galdutro13/NILC-CPP/commit/3fe19e6d05ce9dbf5018fc74d643c300ce1fdea7) preservou o terminal e já produziu os mesmos resultados do motor final nos cinco casos. A mudança posterior da #31 protege os demais documentos quando há uma falha real de análise.

**A conferência direta reproduziu [45 de 45 valores de R](soft-hyphen.json)**. Foram três exemplos sintéticos, o documento completo e uma cópia de controle sem os quatro caracteres. Consultamos as seis métricas do LX, `dep_distance`, `words` e `sentences`. O documento completo produziu 17 árvores e o controle, 16. Para `Casa.`, uma linha com quatro U+00AD e `A escola.`, as três sentenças têm médias de tamanho dos sintagmas 1, 1 e 2. A média é 4/3 e o desvio padrão populacional é √2/3. Os valores publicados foram 1,33333 e 0,47140.

A entrada com um único U+00AD recebe uma palavra, uma sentença e uma árvore nos dois motores. Essa equivalência tem uma limitação linguística. Uma marca de formatação sem texto visível adquire peso nas contagens e nos agregados por sentença. A regra dos três separadores do LX foi mantida. Remover o hífen opcional na limpeza geral mudaria a definição operacional de outras métricas.

O [teste de regressão](../../tests/syntax_regression.py) inclui controles válidos antes e depois da linha. A [reprodução nos textos](../../tools/validation/soft_hyphen.py) usa o mesmo ambiente e os mesmos modelos do [censo](IMPACTO.md#como-refazer-o-censo), depois de `extend_census.py extract`. O diretório privado em `OUT` guarda as saídas individuais. O teste espera uma pasta `models` dentro de `D`.

```bash
mkdir "$OUT/hifen-teste"
ln -s "$BM" "$OUT/hifen-teste/models"
NILC_CLI="$CLI_LX" D="$OUT/hifen-teste" python tests/syntax_regression.py \
  Syntax.test_lx_soft_hyphen_retains_leaf
args=("$PAINEIS/ptbr.parquet" "$OUT/contrastes" "$R" "$OUT/hifen"
      "$A_BIN" "$AM" "$CLI_LX" "$BM" "$OUT/soft-hyphen.json" "$REDE")
python tools/validation/soft_hyphen.py "${args[@]}"
python tools/validation/soft_hyphen.py "${args[@]}" --check
```

## Avaliação dos documentos expostos no Carolina

A amostra principal contém apenas um texto com U+200B. Por isso fizemos uma segunda análise em todos os corpos elegíveis que contêm uma ou mais marcas. Trata-se de uma enumeração adicional das ocorrências na edição congelada, separada das estimativas ponderadas dos 1.200 documentos. Os 554 arquivos passam pela mesma conferência de hashes, língua, extração de parágrafos e ordem do quadro original. Cada corpo entra uma única vez. Comparamos as duas revisões com os mesmos modelos e exigimos igualdade de todas as posições de `core`, da distância de dependência em `full` e das colunas comuns entre os perfis. Contamos alterações nas seis colunas do LX separadamente de mudanças nos diagnósticos técnicos. Uma árvore pode ter mais posições sem que isso altere um escore publicado.

**A mudança restrita ao LX alterou 289 dos 471 documentos expostos** (61,36%). Na edição avaliada, esses 289 documentos representam 0,0661% dos 436.992 elegíveis. Os textos de U+200B e U+2060 são disjuntos. Mudaram 285 dos 458 primeiros e quatro dos 13 últimos. Nenhum contém U+180E. Este efeito compara ccebc8b com 6a15be2 e isola a separação adicional na entrada do LX. Não é a diferença total em relação ao NILC-CPP anterior à auditoria.

O [censo dos caracteres](spacing.json) examinou o corpo original de cada documento. Só reprocessamos nos dois motores os 471 portadores. Nos demais, a [remoção de marcadores](../../src/markup.hpp) e as substituições do [modelo congelado](models-B.sha256) não inserem os três caracteres. O [adaptador](../../src/ptb.hpp) mantém a sequência original nesse caso.

Nas [139.887 posições comparadas](lx-census.json) nos dois perfis, mudaram 899. Foram 851 diferenças numéricas em 281 textos, com 355 aumentos e 496 quedas. Os outros oito documentos perderam os seis valores de constituintes porque uma sentença inteira ficou sem folhas. Um nono documento, com uma sentença de 710 posições, já excedia a capacidade nas duas revisões. O resultado de dependência e os demais 145 valores de cada texto ficaram preservados. Nos três campos auxiliares, houve 16 alterações no comprimento máximo da entrada do LX e oito na quantidade de árvores válidas.

| Métrica | Aumentos | Quedas | Mediana da mudança absoluta | Maior mudança absoluta |
| --- | ---: | ---: | ---: | ---: |
| Yngve | 74 | 174 | 0,002165 | 3,29366 |
| Frazier | 76 | 82 | 0,017765 | 2,70833 |
| Comprimento mínimo de sintagma nominal | 0 | 0 | — | — |
| Comprimento médio | 76 | 132 | 0,010205 | 9,02742 |
| Comprimento máximo | 13 | 11 | 4 | 40 |
| Desvio do comprimento | 116 | 97 | 0,00793 | 3,60914 |

As medianas usam apenas diferenças numéricas não nulas. A média dos dois valores centrais pode ter uma casa a mais que os escores publicados. Cada linha tem ainda oito mudanças de estado, excluídas dessas estatísticas. As diferenças grandes nos máximos sugerem inspecionar a árvore e a segmentação antes de interpretar o resultado como uso de sintagmas mais extensos.

### Fonte, gênero e comprimento

Os [77 grupos do censo](lx-domains.csv) são as 15 fontes, os 58 gêneros e as quatro faixas do quadro completo. Reconstruímos os denominadores a partir dos metadados dos 436.992 documentos e verificamos os totais contra os grupos publicados do levantamento amostral. Por ser uma contagem completa, a tabela inclui categorias que não tinham observações suficientes para estimativas no levantamento. O numerador é o número de textos com mudança de valor ou de estado. O denominador inclui todos os elegíveis do grupo, mesmo os que não têm as marcas.

- Em legendas, 127 de 30.516 documentos (0,4162%) mudaram, todos da fonte Leg2Kids. Em notícias, foram 149 de 166.803 (0,0893%), dos quais 148 do conjunto Folha/UOL. Entre os expostos, as taxas foram 63,50% e 59,13%, respectivamente. A diferença de incidência na população reflete sobretudo a concentração das marcas. Gênero e fonte têm forte sobreposição.
- Até 213 caracteres, houve uma mudança em 145.690 textos. Nas faixas seguintes foram 71 de 145.677 entre 214 e 2.888 caracteres, 214 de 141.255 entre 2.889 e 90.896 e três de 4.370 acima desse último limite. Na última faixa só cinco textos estavam expostos. Esses números são descritivos desta edição e não identificam um efeito causal do comprimento.

### Fronteiras das palavras e das árvores

As [duas execuções nativas](lx-tokens.json) produziram traços idênticos de tokens e classes gramaticais. A comparação direta com a tokenização do Python confirmou os 2.295.335 tokens em 325.047 sentenças. O [leitor do JAR](../../tools/validation/LxTokens.java) confirmou, sentença por sentença, as 2.295.142 posições previstas para o LX. O [conferidor](../../tools/validation/lx_inputs.py) também verificou, nas duas versões, os máximos de posições, as omissões por limite e os totais de árvores por texto.

Em 751 sentenças o leitor alterou algum token. Retirou apenas marcas nas bordas de 1.417 tokens, descartou outros 224 que continham somente marcas e dividiu 29 em mais de uma posição. Mesmo quando a quantidade de palavras da árvore permanece igual, mudar a forma apresentada ao analisador pode alterar a classe e a estrutura escolhidas.

| Operação presente no documento | Expostos | Com mudança de escore ou estado |
| --- | ---: | ---: |
| Somente retirada nas bordas | 372 | 191 |
| Descarte de token sem divisão | 83 | 83 |
| Divisão sem descarte | 13 | 12 |
| Divisão e descarte | 3 | 3 |

A retirada de marcas nas bordas pode acompanhar os outros três tipos de operação. As categorias da tabela são mutuamente exclusivas.

### Estrutura das 751 árvores

O [teste de estruturas](../../tools/validation/lx_shapes.py) comparou a hierarquia, a ordem dos constituintes e os seus rótulos. O programa de teste do C++ recebeu as linhas de entrada antes e depois da separação pelo leitor Java. O adaptador de R recebeu a linha original em cada caso, como receberia do tokenizador geral. O controle foi feito antes de agregar os escores de cada documento. Esta comparação mantém o analisador C++ fixo para isolar o efeito de suas entradas.

Das 751 sentenças expostas, 743 produziram árvores em R. A estrutura coincidiu em **256 de 743** com a entrada anterior e em **743 de 743** com a nova. Foram 487 ganhos de concordância e nenhuma perda. As oito linhas que ficaram sem tokens, verificadas separadamente, produziram `RuntimeError` em R. O [resumo da comparação](lx-shapes.json) identifica o JAR, a gramática e o binário. A estrutura coincidir com a de R demonstra fidelidade ao analisador de referência. A adequação linguística de uma análise individual ainda depende da comparação com uma árvore anotada.

### Seis métricas do LX em 31 documentos completos

O [painel dirigido](lx-direct-natural.json) inclui os maiores aumentos e quedas, casos de falha e controles sem mudanças. O NILC-Metrix calculou as seis métricas a partir de cada texto integral. Assim, a validação também alcança a agregação das árvores e o tratamento de uma sentença perdida no meio do documento.

| Comparação das duas revisões do C++ | Documentos | Valores numéricos em R | Iguais em ccebc8b | Iguais em 6a15be2 | Erros em R |
| --- | ---: | ---: | ---: | ---: | ---: |
| Algum valor numérico mudou | 11 | 66 | 24 | 66 | 0 |
| Sem mudança | 12 | 72 | 72 | 72 | 0 |
| Seis escores passaram a ausentes | 8 | 0 | — | — | 48 |
| **Total** | **31** | **138** | **96** | **138** | **48** |

Para cada uma das cinco métricas com variação numérica, R confirmou o resultado novo tanto na maior queda quanto no maior aumento. Por exemplo, o comprimento máximo de um sintagma nominal caiu de 86 para 46 em um texto e subiu de 30 para 56 em outro. A seleção depende das saídas do C++ e não estima a frequência de acerto no corpus.

Para os oito documentos com sentença vazia na entrada do LX, R registrou `RuntimeError` nas 48 posições em que 6a15be2 suprimiu o escore. Esses casos são evidência de falha de análise. O total de concordância numérica considera somente as 138 posições com valor em R.

Uma chamada excedeu os 600 segundos depois do terceiro erro. Guardamos o registro parcial, repetimos só essa chamada com limite de 2.250 segundos e verificamos que todos os eventos em comum eram idênticos. A repetição terminou em cerca de 845 segundos, com os outros três erros. O verificador em modo estrito recusou o painel parcial e aceitou o painel completo. Cada par de documento e métrica entra na tabela uma única vez.

### Como reproduzir o censo

Use `PAINEIS` do [sorteio do Carolina](../../docs/CAROLINA.md#reprodução-local) e `PARSER_LX` apontando para o executável de teste `parser` de 6a15be2, compilado com os testes habilitados. O alvo `parser` recebe tokens já preparados. A verificação das contagens na biblioteca integrada é separada da comparação das estruturas nessa ferramenta.

O [programa de comparação](../../tools/validation/lx_census.py) verifica a integridade de cada lote na retomada. O [controle direto](../../tools/validation/lx_reference.py) usa as seis funções de R com as entradas integrais. Por padrão começa pelos textos com alguma mudança na saída, alternando comprimentos curtos e longos dentro de cada grupo. Para esta conferência adicional, `--diagnostic` seleciona tanto as mudanças de estado quanto as duas direções das mudanças numéricas mais extremas em cada coluna. Acrescenta todos os casos de U+2060 e três exemplos curtos de U+200B em cada categoria de resultado numérico, com mudança e sem mudança. Um texto repetido entre critérios entra uma só vez. Os casos longos de mudança de estado ficam para o fim porque R pode reiniciar o analisador a cada métrica que falha. Uma consulta parcial fornece apenas os escores realmente observados. O tempo e a memória de execução podem limitar a cobertura. A frequência das diferenças nesse grupo dirigido não deve ser generalizada aos demais textos. Os [testes de contagem](../../tests/lx_controls.py) distinguem presença de um caractere, mudança de escore, falha local, alteração de diagnóstico e ausência de resposta.

```bash
umask 077
python tests/lx_controls.py
python "$V/lx_census.py" extract "$CAROLINA" "$OUT/censo-lx"
python "$V/lx_census.py" run "$OUT/censo-lx" "$CLI_CCEBC8B" "$CLI_LX" "$BM"
python "$V/lx_domains.py" "$OUT/censo-lx" "$PAINEIS/ptbr.parquet" "$OUT/lx-domains.csv"
python "$V/lx_inputs.py" native "$OUT/censo-lx" "$OUT/entradas" "$CLI_CCEBC8B" "$CLI_LX" "$BM"
python "$V/lx_inputs.py" reference "$OUT/censo-lx" "$OUT/entradas" "$R" "$REDE"
python "$V/lx_inputs.py" java "$OUT/censo-lx" "$OUT/entradas" "$JAR"
python "$V/lx_inputs.py" check "$OUT/censo-lx" "$OUT/entradas" "$R" "$OUT/lx-tokens.json"
python "$V/lx_shapes.py" native "$OUT/entradas" "$OUT/arvores" "$PARSER_LX" "$BM"
python "$V/lx_shapes.py" reference "$OUT/entradas" "$OUT/arvores" "$R" "$REDE"
python "$V/lx_shapes.py" check "$OUT/entradas" "$OUT/arvores" "$R" "$OUT/lx-tokens.json" "$OUT/lx-shapes.json"
python "$V/lx_reference.py" "$OUT/censo-lx" "$R" "$REDE" "$OUT/referencia-lx" --diagnostic
python "$V/lx_reference.py" "$OUT/censo-lx" "$R" "$REDE" "$OUT/referencia-lx" --diagnostic \
  --retry-timeout 2250
python "$V/lx_reference.py" "$OUT/censo-lx" "$R" "$REDE" "$OUT/referencia-lx" --diagnostic \
  --retry-timeout 2250 --require-complete --check --output "$OUT/referencia-lx.json"
```

Os diretórios intermediários contêm corpos, metadados ou valores individuais. Apenas os resumos agregados podem ser compartilhados. O parâmetro `--budget` limita o início de novas consultas em cada execução. Ao repetir o comando com o mesmo diretório, os registros já completos passam por verificação de integridade. A opção `--retry-timeout` grava em uma subpasta apenas as repetições de chamadas com código 124. A opção `--check` não inicia consultas. Com `--require-complete`, a falta de uma resposta ou uma chamada interrompida impedem a publicação, mesmo se já houver valores parciais.
