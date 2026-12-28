# O que mudou entre plataformas na #12

**O C++ anterior pode publicar valores diferentes para o mesmo texto em CPUs distintas.** Encontramos o efeito na média e no desvio populacional da projeção LSA, dentro do painel de desempenho `bench-long`. A versão corrigida publicou o mesmo valor nas três plataformas testadas. O painel tem 40 documentos longos separados dos 1.200 usados no estudo principal.

## Divergência na versão anterior

Repetimos as condições de [verificação funcional](../../docs/BENCHMARK_CORRECOES.md) em Linux sobre o mesmo Mac, com duas threads, sem GPU e sem o índice pré-construído. Os executáveis foram compilados no ambiente de destino. O controle original provém de execuções separadas em macOS, uma por revisão. A representa [9982d77](https://github.com/galdutro13/NILC-CPP/tree/9982d77), B representa [6aff89b](https://github.com/galdutro13/NILC-CPP/tree/6aff89b), e o controle de B permanece em [22a1704](https://github.com/galdutro13/NILC-CPP/tree/22a1704).

- **Linux ARM64 virtualizado.** As duas interfaces, duas versões, dois perfis e dois ciclos, de aquecimento e de verificação, reproduziram todas as 95.040 posições esperadas, inclusive os estados de ausência.
- **Linux x86-64 emulado.** O primeiro aquecimento de A na CLI em `core` falhou. Preservamos esse ensaio. Repetimos a comparação das duas versões fora do cronômetro, exigindo igualdade em cada posição. As quatro combinações de perfil e interface retornaram erro por diferenças na versão anterior. A [saída do diagnóstico](x86-drift-6aff89b.json) também registra os resultados de B.

| Ambiente x86-64 | Posições por versão | Diferenças de A com A no Mac | Diferenças de B com B no Mac |
| --- | ---: | ---: | ---: |
| CLI `core` | 5.800 | 4 | 0 |
| API `core` | 5.800 | 4 | 0 |
| CLI `full` | 6.080 | 4 | 0 |
| API `full` | 6.080 | 4 | 0 |

São quatro posições distintas em dois documentos. O conjunto de células alteradas de A para B foi idêntico nas duas plataformas. Seria possível deixar passar o desacordo se o ensaio conferisse apenas quais células mudaram. O verificador confere também os valores dos dois lados.

## Consulta direta ao NILC-Metrix

Os índices da tabela começam em zero e se referem à ordem privada do painel. Consultamos a [versão corrigida do Python](https://github.com/galdutro13/nilcmetrix/tree/a0d1f26) em processo novo para cada texto, sem mudar a função de projeção nem o cache. A seleção foi posterior ao diagnóstico, útil para conferir o mecanismo e insuficiente para estimar a taxa de desacordo.

| Linha | Sentenças | Escore de projeção | A no Mac e Linux ARM64 | A em Linux x86-64 | B nos três ambientes | Python |
| ---: | ---: | --- | ---: | ---: | ---: | ---: |
| 9 | 2.256 | Média | 0,97991 | 0,97990 | 0,97997 | 0,97997 |
| 9 | 2.256 | Desvio | 0,12176 | 0,12179 | 0,12170 | 0,12170 |
| 17 | 2.186 | Média | 0,97542 | 0,97541 | 0,97565 | 0,97565 |
| 17 | 2.186 | Desvio | 0,12725 | 0,12740 | 0,12673 | 0,12673 |

A maior distância entre as duas execuções de A foi de 0,00015. A [correção da #12](https://github.com/galdutro13/NILC-CPP/issues/12) alterou o cálculo da projeção e da norma em casos de dependência numérica. A concordância observada em B nesses quatro casos não isola o papel de cada compilador, biblioteca e conjunto de instruções no erro de A. Os [casos construídos](LSA.md) examinam a projeção com entradas conhecidas.

## Em qual revisão a divergência desapareceu

Para separar o efeito da #12 do das correções anteriores, recompilamos [30 revisões em Linux x86-64 emulado](x86-stages-22a1704.json), de 9982d77 a 22a1704. O [diagnóstico por revisão](platform-drift-22a1704.json) compara cada uma com a sua correspondente em macOS ARM64. Entre as duas plataformas, nos mesmos documentos e com os mesmos modelos, observamos o seguinte.

| Painel | Posições verificadas ao longo do histórico | Posições divergentes na versão inicial | Última revisão com divergência | Posições divergentes em 22a1704 |
| --- | ---: | ---: | --- | ---: |
| 320 documentos do painel proporcional | 1.403.200 | 0 | Nenhuma | 0 |
| 40 documentos longos | 175.400 | 4 | [afd60d5](https://github.com/galdutro13/NILC-CPP/commit/afd60d5d93a94cf3fd93d44dbf905e28da638c1e) | 0 |

Nos textos longos, as mesmas quatro posições divergiram em todas as primeiras 29 revisões. A #12 eliminou as quatro diferenças sem introduzir outras. Cada uma das cinco primeiras revisões foi verificada nas 152 colunas de `full` e cada uma das demais nas 145 de `core`. Também comparamos separadamente os dois perfis nas duas extremidades do histórico. Tanto em `core` como em `full`, as versões finais concordaram em valores e estados. Os conjuntos de posições alteradas de A para B coincidiram nos dois ambientes em ambos os painéis.

Esse controle localiza o primeiro resultado coincidente no histórico testado. Não permite projetar a taxa de divergência para outras máquinas ou usar tempos da emulação como medida de desempenho nativo.

## LSA no painel completo de textos longos

Ampliamos a consulta dos dois casos iniciais para **todos os 40 textos**. Para cada documento, pedimos diretamente ao NILC-Metrix as dez métricas de LSA. Comparamos as 400 respostas, a cinco casas e sem tolerância adicional, com os controles obtidos em macOS ARM64 e Linux x86-64 emulado. Nos dois ambientes os acertos passaram de **274 para 400**. Os [resultados por métrica e etapa](lsa-panel40.json) usam a sequência desde 9982d77 até 22a1704. A unidade é o par de documento e métrica. As mesmas respostas do Python são usadas nas duas comparações.

| Etapa que alterou os escores | Posições que mudaram nessa etapa | Ganhos de concordância | Perdas | Total igual ao Python após a etapa |
| --- | ---: | ---: | ---: | ---: |
| Limpeza e segmentação, #25 e #26 | 84 | 82 | 0 | 356 |
| Desvio de todos os pares, #10 | 40 | 40 | 0 | 396 |
| Estabilidade da projeção, #12 | 4 | 4 | 0 | 400 |

Os 128 eventos correspondem a 126 posições distintas. Dois desvios globais mudaram com a segmentação e só passaram a coincidir com o Python após a #10. Nessa métrica, a maior distância entre a versão anterior e o Python foi de 0,23451. Na média e no desvio da projeção, os máximos foram 0,00023 e 0,00052 no Mac e 0,00024 e 0,00067 no Linux emulado. As demais etapas, inclusive a #11, preservaram as dez colunas nesses textos. O [controle específico da #11](LSA.md) e a amostra de 1.200 documentos cobrem outros casos.

No Mac também isolamos cada uma das duas primeiras correções. Executamos A com somente o arquivo de limpeza e, separadamente, com somente o de segmentação. Nas duas ordens a #26 explicou as 84 mudanças. Nenhuma dessas posições teve contribuição da #25. Refizemos as duas compilações a partir do histórico e confirmamos a identidade dos arquivos de resultados. Essa atribuição vale para as dez métricas nesses 40 documentos. A [análise principal](ATRIBUICAO.md) detectou efeitos da limpeza em outros textos.

## Como reproduzir

Siga a [preparação dos controles](../../docs/BENCHMARK_CORRECOES.md) e use os mesmos modelos, executáveis e painéis. `P` aponta para os controles originais, `W` contém `data`, `V` aponta para `tools/validation/perf` e os diretórios de saída devem ser novos. Os resultados dos comandos abaixo são privados. Conserve o código de saída de cada diagnóstico. Retorno 1 acompanhado de `comparison.json` indica divergência entre plataformas. Um processo interrompido ou uma falha de configuração exigem investigação separada.

```bash
for kind in cli api; do
  for profile in core full; do
    status=0
    out="$P/runs/drift-$kind-$profile"
    python "$V/platform_compare.py" --mode check --host virtual \
      --threads 2 --pairs 1 --calls 1 --kind "$kind" --profile "$profile" \
      --input "$W/data/bench-long.parquet" --output "$out" \
      --controls "$P/bench-long" --seal "$(cat "$P/seals/bench-long.sha")" \
      --build-a "$P/build-A" --build-b "$P/build-B" \
      --models-a "$AM" --models-b "$BM" || status=$?
    test -f "$out/comparison.json" || exit 2
    printf '%s %s %s\n' "$kind" "$profile" "$status"
  done
done
```

Consulte os dois textos no host com Docker, a árvore `R` e a rede `REDE` descritas no [estudo principal](../../docs/CAROLINA.md). A chamada valida as saídas contra os controles originais do painel.

```bash
python "$V/span_control.py" "$W/data/bench-long.parquet" "$P/bench-long" \
  "$R" "$P/check-projection" "$(cat "$P/seals/bench-long.sha")" "$REDE"
```

Em outra pasta, exporte o histórico com Git e confira o SHA-256 obtido na origem. Compile no Linux de destino. Use o KenLM 0.3.0 e indique em `NETLIB` a pasta das bibliotecas LP64 de referência. A etapa de exportação funciona em uma máquina separada. Se os dados forem transferidos, guarde o valor de `source_sha` por via independente.

```bash
source_sha=$(python "$V/linux_stages.py" export "$L/sources")
python "$V/linux_stages.py" check "$L/sources" "$source_sha"
python "$V/linux_stages.py" build "$L/sources" "$source_sha" "$L/bin" \
  --kenlm "$KENLM" --netlib "$NETLIB" --jobs 1
mkdir -p "$L/controls"
python "$V/controls.py" "$L/controls" "$L/bin" "$AM" "$BM" \
  "$W/data/bench-long.parquet" "$W/data/bench.parquet" | tee "$L/controls.log"
```

Preserve os controles originais, registre as diferenças identificadas e use os selos da nova execução somente com as suas respectivas entradas. No [protocolo pareado](../../docs/BENCHMARK_CORRECOES.md), a candidata precisa reproduzir o controle de B e a anterior precisa reproduzir o de A **antes** de qualquer medição. Não use os arquivos gerados pelo próprio aquecimento como controles. A virtualização e a emulação permitem esta verificação funcional. Nenhum tempo nessas condições integra a estimativa de desempenho.

### Conferência entre as 30 revisões

O [comparador de controles](../../tools/validation/control_drift.py) relê os dois conjuntos, verifica as transições permitidas e localiza as divergências entre as plataformas a cada revisão. Para o segundo conjunto, use os resumos SHA-256 impressos por `controls.py`. Verifique a origem dos dois conjuntos separadamente. O programa devolve código diferente de zero se detectar uma divergência, mesmo quando a máscara de mudanças entre versões é idêntica. Nesse caso, antes de prosseguir, examine o relatório de contagens e os recibos completos.

```bash
for name in bench-long bench; do
  original=$(cat "$P/seals/$name.sha")
  novo=$(awk -v n="$name" '$1==n {print $2}' "$L/controls.log")
  python "$V/../control_drift.py" "$W/data/$name.parquet" \
    "$P/$name" "$L/controls/$name" "$L/diagnostico-$name.json" "$original" "$novo"
done
```

A unidade é uma posição de saída na mesma versão em dois ambientes. A e as quatro etapas seguintes usam `full`. A partir da formalização da #14, a conferência intermediária usa `core`. A saída também informa divergências finais de B nos dois perfis. Uma coluna que sai do conjunto verificado não conta como uma divergência resolvida.

### Dez métricas de LSA nos 40 textos

O [verificador do painel](../../tools/validation/lsa_panel.py) exige que os 40 identificadores e os textos não coincidam com os da amostra principal. As consultas ao Python são feitas uma vez por documento. A opção `--check` exige recibos de todas as chamadas, autentica os valores de cada etapa e contabiliza a trajetória de cada posição, inclusive se o valor mudar mais de uma vez.

Para o teste fatorial, compile em macOS as duas versões de A que recebem um único arquivo da correção [5d7b0a1](https://github.com/galdutro13/NILC-CPP/commit/5d7b0a188acc3a28c9b60faa755fb08f68ced1cb). O procedimento de [reconstrução](../../docs/CAROLINA.md) já fornece os dois executáveis. A aplicação conjunta usa o controle da revisão completa. O segundo conjunto de controles, produzido em Linux, é avaliado com as mesmas respostas do Python, sem atribuir aos executáveis de Linux os resultados das duas compilações isoladas no Mac.

```bash
python tests/lsa_check.py
python "$V/../snapshots.py" "$W/bin" --kenlm "$KENLM" --only only25 only26
old=$(cat "$P/seals/bench-long.sha")
new=$(awk '$1=="bench-long" {print $2}' "$L/controls.log")
files=("$W/data/bench-long.parquet" "$W/data/main.parquet")
factors=(--isolate "$W/bin" "$AM" "$P/isolate-lsa")
python "$V/../lsa_panel.py" "${files[@]}" "$P/bench-long" "$R" "$P/direct-lsa" \
  "$old" "$REDE" "${factors[@]}"
python "$V/../lsa_panel.py" "${files[@]}" "$P/bench-long" "$R" "$P/direct-lsa" \
  "$old" "$REDE" "${factors[@]}" --check --output "$P/panel-mac.json"
python "$V/../lsa_panel.py" "${files[@]}" "$L/controls/bench-long" "$R" "$P/direct-lsa" \
  "$new" "$REDE" --check --output "$P/panel-linux.json"
```
