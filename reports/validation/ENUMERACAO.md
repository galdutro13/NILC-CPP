# LSA em todos os pares de sentenças

Enumeramos **16.752.832.683 pares** de sentenças. A média e o desvio populacional publicados pelo C++ coincidiram a cinco casas em todas as 2.400 posições. Obtivemos 2.372 delas também por chamadas diretas ao NILC-Metrix, sem divergências. As 28 restantes têm controle independente e continuam fora da comparação direta.

As estatísticas publicadas pelo NILC-CPP foram avaliadas no [painel principal de 1.200 textos](IMPACTO.md). Mantemos separados os resultados observados em chamadas diretas ao [NILC-Metrix corrigido](https://github.com/galdutro13/nilcmetrix/tree/a0d1f26) (R), o [controle por identidades algébricas e SVD](LSA.md) e os experimentos suplementares deste documento. Os controles partilham textos e insumos. Os seus tamanhos de amostra não se somam.

## Enumeração sem simplificar os pares

O objetivo foi testar se o agrupamento de sentenças repetidas e o cálculo por blocos do [motor otimizado](MOMENTOS.md) preservam a média e o desvio populacional, incluindo as posições com vetor nulo. Uma frase repetida conta novamente a cada ocorrência. O procedimento visita todos os índices `i < j` em cada documento, sem agrupar formas idênticas. Não estima os momentos a partir de uma amostra de pares.

| Comprimento do corpo | Textos | Sentenças | Pares enumerados | Cossenos conferidos na função original | Valores iguais a B | Também observados diretamente em R |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Até 50.000 caracteres | 1.134 | 110.628 | 40.682.748 | 219.094 | 2.268 | 2.268 |
| 50.001 a 200.000 | 42 | 95.798 | 132.229.754 | 25.111 | 84 | 84 |
| Mais de 200.000 | 24 | 624.167 | 16.579.920.181 | 14.096 | 48 | 20 |
| **Total** | 1.200 | 830.593 | 16.752.832.683 | 258.301 | 2.400 | 2.372 |

O [programa de enumeração](../../tools/validation/lsa_enumerate.py) roda na mesma imagem Linux amd64 de R. Para cada sentença, recebe os tokens da referência e calcula o vetor com `LsaSpace.get_vector`. Confere o tipo e o conteúdo de cada vetor contra a extração anterior antes de aceitar a saída. Para a média, a ordem de acumulação é a do [código Python](https://github.com/galdutro13/nilcmetrix/blob/a0d1f26/text_metrics/metrics/lsa.py#L133-L197).

1. Calcular a norma de cada vetor com a precisão de origem. Formar grupos segundo a precisão dos operandos à direita de cada sentença. Usar produtos individuais de dimensão 1 × 300 por 300 × 1 com NumPy. Se ambos os vetores têm precisão simples, realizar a operação nessa precisão. Em pares mistos e em pares de duplos, usar precisão dupla. Restaurar a posição de cada cosseno dentro da linha. O par com vetor nulo contribui com zero.
2. Entregar os cossenos, convertidos em números de ponto flutuante do Python, ao `sum` da versão de CPython da imagem. Para `n` sentenças há `m = n(n−1)/2` pares. Uma lista simultânea de todos os valores é dispensável.
3. Acumular o tamanho `mᵢ`, a média `μᵢ` e a soma de quadrados centrados `Qᵢ` de cada linha. Com média geral `μ`, a variância populacional é `Σᵢ [Qᵢ + mᵢ(μᵢ − μ)²] / m`. Usamos `math.fsum` na soma externa. Tiramos a raiz ao final. Sem pares, a saída da referência é zero nas duas métricas.
4. Comparar os dois resultados a cinco casas decimais, sem tolerância adicional. A decomposição para o desvio tem ordem de operações própria. O critério de equivalência é a igualdade publicada. Nenhum dos valores calculados desta maneira é inserido no arquivo de respostas diretas de R.

Contamos 7.084.288.005 pares em precisão simples, 2.121.772.357 em dupla e 7.546.772.321 mistos, preservando a multiplicidade. Os pares do painel oficial ficaram fora dessas somas.

A cada inicialização, o programa confere todos os 37.311 cossenos de uma bateria fixa com [`LsaSpace.compute_similarity`](https://github.com/galdutro13/nilcmetrix/blob/a0d1f26/text_metrics/tools/lsa.py#L79-L88), incluindo vetores repetidos, opostos e nulos. Também recalcula os dois momentos na forma usual nesses casos. Nos dados reais, confere cada cosseno para documentos com até 32 sentenças. Nos demais, visita linhas em intervalos regulares. Em cada grupo de precisão visitado confere o primeiro e o último par e uma posição interior determinística quando distinta. Exigimos igualdade exata do cosseno nessas conferências. A amostra escalar testa a implementação da operação em lote. Não demonstra identidade bit a bit de cada multiplicação nos textos longos.

## Histórico acumulado e projeção

A referência guarda vetores por tupla de tokens. Para um histórico longo, mesmo o espaço necessário para os ponteiros das chaves pode ultrapassar a memória disponível. O cálculo dos [limites inferiores de memória](LSA.md#limites-de-memória-para-consultar-a-referência) explica por que algumas chamadas diretas ficaram indisponíveis.

O [segundo experimento](../../tools/validation/lsa_cache.py) mantém as funções de cálculo da referência e substitui somente o dicionário de reutilização. Se a chave tem mais de 256 tokens, o vetor é calculado com a sequência completa, usado e descartado. Não truncamos o histórico nem o vetor. O teste restaura o dicionário original ao sair. Essa intervenção no processo exclui os resultados do conjunto de observações diretas.

- Em 12 textos oficiais, comparamos as duas políticas para as quatro métricas. Todos os 48 resultados coincidiram. Nos controles oficiais nenhuma chave de projeção ultrapassou o limite.
- Nos [quatro controles adicionais](../../tools/validation/cache_cases.py), comparamos as duas políticas em 355 sentenças numeradas, 364 sentenças repetidas, um trecho com sentença longa e uma entrada só com pontuação. Os 16 resultados foram iguais. Houve 1.298 inserções evitadas na medida do histórico acumulado e 49 nas projeções. Esses números contam solicitações, inclusive recomputações da mesma chave.
- No Carolina, o controle de histórico acumulado reproduziu os dois valores de B em um texto com 15.833 sentenças. A política de cache evitou 31.546 inserções, cujas chaves somariam 2.237.489.426 posições de tokens.
- No Carolina, o controle de projeção reproduziu os dois valores de B em um texto com 13.123 sentenças. A política de cache evitou 12.646 inserções, cujas chaves somariam 702.828.799 posições de tokens.

A seleção desses casos priorizou o custo das chamadas e a falta de resultados diretos. Não se trata de uma amostra probabilística.

## Reprodução

Os totais por painel, a cobertura das faixas e a contagem de pares com resposta direta podem ser conferidos sem os textos. A verificação usa o [resumo](lsa-supplement.json) e a [tabela de concordância](carolina/python/agreement.csv). Os resumos criptográficos dos arquivos privados permitem identificá-los na repetição do estudo. Não substituem uma nova execução.

```bash
python tools/validation/check_supplement.py --published \
  reports/validation/lsa-supplement.json reports/validation/carolina/python/agreement.csv
```

Use os dados privados, os controles, a rede e a matriz de comparações da [campanha principal](../../docs/CAROLINA.md). O [resumo verificável](lsa-supplement.json) guarda faixas e contagens agregadas. `W`, `R` e `REDE` seguem o roteiro principal. `MATRIX` é o diretório que contém `cells.parquet` e `manifest.json`. `SUP` deve ser uma pasta nova, fora das respostas diretas. A ordenação é estável pelo número de sentenças informado por B. O primeiro índice começa em zero e o limite superior é exclusivo.

```bash
set -euo pipefail
V="$PWD/tools/validation"
python tests/lsa_check.py
python "$V/lsa_supplement.py" "$W" "$R" "$REDE" "$MATRIX" "$SUP" all main-extreme --first 0 --stop 16 --memory 2500m
python "$V/lsa_supplement.py" "$W" "$R" "$REDE" "$MATRIX" "$SUP" all main-extreme --first 16 --stop 23 --memory 2500m
python "$V/lsa_supplement.py" "$W" "$R" "$REDE" "$MATRIX" "$SUP" all main-extreme --first 23 --stop 24 --memory 2500m
python "$V/lsa_supplement.py" "$W" "$R" "$REDE" "$MATRIX" "$SUP" given main-extreme --first 9 --stop 10 --memory 2500m
python "$V/lsa_supplement.py" "$W" "$R" "$REDE" "$MATRIX" "$SUP" span main-extreme --first 7 --stop 8 --memory 2500m
python "$V/lsa_supplement.py" "$W" "$R" "$REDE" "$MATRIX" "$SUP" all main-large --first 0 --stop 42 --memory 2500m
python "$V/lsa_supplement.py" "$W" "$R" "$REDE" "$MATRIX" "$SUP" all main-standard --first 0 --stop 1134 --memory 2500m
python "$V/lsa_supplement.py" "$W" "$R" "$REDE" "$MATRIX" "$SUP" all official --first 0 --stop 12 --memory 2500m
python "$V/lsa_supplement.py" "$W" "$R" "$REDE" "$MATRIX" "$SUP" given official --first 0 --stop 12 --memory 2500m
python "$V/lsa_supplement.py" "$W" "$R" "$REDE" "$MATRIX" "$SUP" span official --first 0 --stop 12 --memory 2500m
python "$V/check_supplement.py" "$W" "$R" "$REDE" "$MATRIX" "$SUP" "$W/resumo-lsa.json"
```

A conferência final relê as fontes e os recibos, recusa faixas sobrepostas e exige cobertura completa dos pares. O [controlador](../../tools/validation/lsa_supplement.py) permite repetir uma conferência individual com `--check`. A opção `--partial` do resumo serve apenas para acompanhamento durante a execução.

Para repetir o experimento com as quatro entradas construídas, use a imagem fixada e as fontes de R somente para leitura.

```bash
set -euo pipefail
image=$(PYTHONPATH="$V" python -c 'import run_python; print(run_python.IMAGE)')
for part in given span; do
  python "$V/cache_cases.py" emit |
    docker run --rm -i --platform linux/amd64 --network "$REDE" \
      -e PYTHONHASHSEED=42 -e OPENBLAS_NUM_THREADS=1 -e OMP_NUM_THREADS=1 \
      -e PYTHONWARNINGS=ignore -e PYTHONDONTWRITEBYTECODE=1 -e PYTHONPATH=/opt/text_metrics \
      -v "$R/text_metrics:/opt/text_metrics/text_metrics:ro" \
      -v "$V/lsa_cache.py:/run_control.py:ro" --entrypoint python3 "$image" \
      /run_control.py "$part" --compare |
    python "$V/cache_cases.py" "$part"
done
```
