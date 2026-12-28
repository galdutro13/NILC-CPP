# Verificação independente da LSA no Corpus Carolina

Este controle investiga as [#10](https://github.com/galdutro13/NILC-CPP/issues/10), [#11](https://github.com/galdutro13/NILC-CPP/issues/11) e [#12](https://github.com/galdutro13/NILC-CPP/issues/12). Compara a média e o desvio populacional dos cossenos entre todas as sentenças, entre sentenças adjacentes, entre cada sentença e o histórico acumulado e entre cada sentença e sua projeção no subespaço do histórico. As duas métricas de parágrafos ficam fora desta recontagem. A verificação complementa os [casos analíticos](../../docs/CONTROLES.md) e as chamadas diretas ao NILC-Metrix. Nenhum escore independente é incluído no conjunto de valores observados do Python.

## Resultados

Dos **9.600 valores publicados de B**, 9.568 coincidiram já na conta dos cossenos toda em dupla. Os outros 32, em 28 documentos com duas a 44 sentenças, foram reproduzidos a cinco casas por enumeração com a precisão original. Em todos os 32 casos também obtivemos o valor numérico diretamente do NILC-Metrix corrigido e ele foi idêntico ao de B. A maior diferença interna entre os dois regimes nesses casos foi aproximadamente 7,3512 × 10⁻⁷. Essa diferença não foi usada como margem de aceitação.

Entre os 9.600 resultados deste controle, R devolveu diretamente **9.506**. Todos coincidiram com B a cinco casas. Os outros 94 tiveram verificação independente e permanecem fora da taxa de concordância direta.

| Comprimento | Documentos | Sentenças | Prefixos de controle | Posto pleno certificado antes do fim | Saídas iguais em dupla | Iguais após conferir a precisão original |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Até 50.000 caracteres | 1.134 | 110.628 | 4.695 | 106 | 9.040 | 9.072 |
| 50.001 a 200.000 | 42 | 95.798 | 493 | 41 | 336 | 336 |
| Acima de 200.000 | 24 | 624.167 | 288 | 24 | 192 | 192 |
| Total | 1.200 | 830.593 | 5.476 | 171 | 9.568 | 9.600 |

Cada uma das 830.593 médias de sentença e os 5.476 prefixos amostrados coincidiram bit a bit com os vetores obtidos no contêiner. A conta global resume 16.752.832.683 pares não ordenados, incluindo 9.186.020.196 no maior documento. Para os 12 controles oficiais adicionais foram 165 sentenças e 39 prefixos, com 96 de 96 saídas iguais já em dupla.

A precisão alterou a quinta casa em sete médias globais, nove médias adjacentes, seis médias de histórico acumulado, seis desvios adjacentes e quatro desvios do histórico. Não houve diferença no desvio global nem nas duas medidas de projeção. Em um texto de duas sentenças, o mesmo cosseno entra nas três médias. A operação toda em dupla resultou em 0,6084953906 e a precisão original em 0,6084949374. Arredondar produz, respectivamente, 0,60850 e 0,60849. Essa é uma razão para preservar a precisão de origem nos cossenos e aplicar a mudança de precisão da #12 especificamente à projeção.

A confirmação é condicionada à tokenização e aos recursos do Python. A conferência dos vetores independe das matrizes internas do C++. As identificações de palavras e os vetores de entrada não são uma validação externa do modelo semântico. Uma célula sem resposta do Python permanece sem resposta, inclusive quando o cálculo independente coincide com B.

A [enumeração independente](ENUMERACAO.md) também verificou as 2.400 saídas de todos os pares com a precisão de origem, incluindo os casos sem resposta direta de R.

## Procedimento

1. No checkout corrigido [a0d1f26](https://github.com/galdutro13/nilcmetrix/commit/a0d1f264e12a2d1ae668ac39283bf40702597a84), obter as sentenças do próprio `rp.tokens`. Aplicar a sequência de conversão para minúsculas e filtro por comprimento de [LsaSpace](https://github.com/galdutro13/nilcmetrix/blob/a0d1f264e12a2d1ae668ac39283bf40702597a84/text_metrics/tools/lsa.py#L51-L84). Guardar localmente posições no vocabulário, limites de sentença e resumos SHA-256. Confirmar a identidade da ordem e das 300 coordenadas de cada entrada entre o modelo Python e os recursos de B.
2. Recriar cada vetor de sentença e uma amostra de prefixos com NumPy. Validar byte a byte as coordenadas e a precisão de origem por SHA-256. O filtro pode deixar um vetor nulo. Uma forma desconhecida promove a média completa para precisão dupla. Recalcular o acumulado desde o primeiro token, inclusive a parte anterior à promoção, sem tirar a média de médias.
3. Normalizar as linhas em precisão dupla e preservar os vetores nulos como zeros. Com `n` sentenças e matriz `X`, o denominador ordenado é `n(n−1)`. Para a primeira potência dos cossenos, usar `‖Σᵢ xᵢ‖² − Σᵢ ‖xᵢ‖²`. Para a segunda, usar `‖XᵀX‖²_F − Σᵢ ‖xᵢ‖⁴`. A identidade decorre de somar todas as entradas de `XXᵀ` ou de somar seus quadrados e subtrair a diagonal. Cada par sem ordem aparece duas vezes. O desvio é a raiz do segundo momento menos a média ao quadrado. Para adjacência e histórico acumulado, calcular os produtos diretamente.
4. Para o [span da referência](https://github.com/galdutro13/nilcmetrix/blob/a0d1f264e12a2d1ae668ac39283bf40702597a84/text_metrics/metrics/lsa.py#L348-L397), calcular uma decomposição em valores singulares (SVD) da matriz de vetores passados. Com `i` sentenças passadas, a primeira coluna é preservada até `i = 300`. Só para `i > 300` a substituímos pela média dos tokens elegíveis das primeiras `i − 300` sentenças. As outras colunas continuam presentes. Usar `σ > σ₁ ε max(300,i)` para o posto numérico, com ε de precisão dupla. Para vetores singulares à esquerda retidos `Uᵣ`, a similaridade com a projeção ortogonal é `‖Uᵣᵀv‖/‖v‖`. Uma sentença nula recebe zero. Esse cálculo dispensa resolver coeficientes de mínimos quadrados e reconstruir a projeção como no produto.
5. Se as colunas que permanecem para sempre já têm posto 300, o subespaço cobre todas as direções. O limite superior para a maior singular de qualquer prefixo é a raiz da soma dos quadrados de todas as normas das sentenças mais o quadrado da maior norma de um prefixo agregado. Só usamos o atalho quando a menor singular das colunas permanentes supera 32 vezes esse limite multiplicado por `ε max(300,n)`. Incluir colunas acrescenta uma matriz semidefinida positiva a `AAᵀ`, portanto não reduz sua menor raiz característica. O fator 32 é uma margem conservadora para dispensar novas decomposições. Se o critério falha, continuamos a decompor. O teste ocorre a cada 32 posições a partir de 301. O atalho dá um para um vetor não nulo e zero para o nulo.
6. Confrontar cada saída a cinco casas. Se a conta toda em dupla produzir uma saída diferente, recalcular a estatística afetada por enumeração direta com as precisões originais. Conservar o primeiro resultado e registrar o valor bruto em cada regime. Em pares de vetores simples, usar produtos, somas ordenadas, normas e quociente em `float32`. Em pares mistos, o produto e a divisão usam dupla, mantendo a precisão da norma de cada vetor. A precisão de cada entrada é determinada por suas palavras. A projeção de `span` sempre usa dupla. Os valores publicados precisam coincidir sem tolerância extra.

## Reprodução

Use o [ambiente da campanha](../../docs/CAROLINA.md), com uma matriz de células já verificada e os diretórios de resultados nativos e recibos. O painel dos 12 controles oficiais, quando disponível sob `official`, pode ser incluído à parte. As posições no vocabulário permitem reconstruir parte dos textos e devem ficar em diretório privado.

```bash
set -euo pipefail
umask 077
V=tools/validation
L="$W/analysis/lsa-check"
mkdir -p "$L"
python tests/lsa_check.py
export VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for lote in main-standard main-large main-extreme; do
  python "$V/lsa_export.py" "$R" "$REDE" "$W/data/$lote.parquet" "$L/$lote"
  python "$V/lsa_check.py" "$W" "$BM" "$L/$lote" "$lote" "$L/$lote.jsonl"
done
python "$V/lsa_replay.py" "$W" "$BM" "$L" "$W/analysis/matrix" "$L/precision.jsonl"
```

Os [testes](../../tests/lsa_check.py) comparam os momentos com a enumeração dos pares ordenados por índice e a projeção com a solução de mínimos quadrados. Incluem sentenças nulas, vetores repetidos, subespaços de posto reduzido, perda de precisão na soma de palavras, promoção de precisão por palavra desconhecida e fronteira de substituição da primeira coluna. Os cálculos estão em [lsa_check.py](../../tools/validation/lsa_check.py) e [lsa_replay.py](../../tools/validation/lsa_replay.py).

## Frequência e custo das verificações numéricas

Além do recálculo independente, instrumentamos cópias temporárias das revisões congeladas A (`9982d77`) e B (`22a1704`). A sonda preservou **174.000 de 174.000 células de `core` em cada lado**, incluindo a ordem e a contagem de sentenças. A teve 826.237 sentenças e B, 830.593. As duas séries [A](carolina/rechecks-A.csv) e [B](carolina/rechecks-B.csv) registram contagens brutas e milissegundos de CPU da thread no macOS ARM64. As faixas de 0 a 3 seguem a [estratificação do Carolina](../../docs/CAROLINA.md), com limites em 213, 2.888 e 90.896 caracteres.

| Operação | Documentos de A / chamadas | Documentos de B / chamadas | CPU de B em ms |
| --- | ---: | ---: | ---: |
| Pares globais | 1.200 / 1.200 | 1.200 / 1.200 | 192.472,83 |
| Segunda avaliação da média em sequências com pelo menos 14 sentenças | 0 / 0 | 0 / 0 | 0 |
| Caminho direto do desvio | 0 / 0 | 0 / 0 | 0 |
| Projeção, incluindo verificações internas | 1.200 / 1.200 | 1.200 / 1.200 | 1.923,64 |
| QR de Householder tentado | 461 / 461 | 461 / 461 | 1.793,02 |
| Método incremental estável | 995 / 998 | 538 / 538 | 125,31 |
| Bloco histórico para prefixos em precisão simples | 648 / 1.844 | 0 / 0 | 0 |
| Repetição por proximidade ao arredondamento | 3 / 3 | 3 / 3 | 61,54 |
| Reconstrução completa | 0 / 0 | 0 / 0 | 0 |
| Resolução por DGELSD | 4 / 9 | 1 / 1 | 59,79 |
| Conferência de uma projeção diferida | 1 / 1 | 1 / 1 | 59,84 |

Em ambos os lados, o QR teve êxito em 460 de 461 tentativas e três das 460 foram recalculadas. Em B, os três casos e a única conferência diferida ocorreram na faixa de 2.889 a 90.896 caracteres. Os 54 documentos acima de 90.896 concentraram 98,77% do tempo de CPU medido no bloco de pares em B. É importante medir separadamente o trabalho nos textos longos. Não se pode atribuir todo esse tempo a um recálculo de segurança.

`single` em A conta entradas no bloco, inclusive o primeiro vetor sem histórico. `stable` em A inclui a passagem restrita aos prefixos simples após o caminho rápido. `std_replay` em A conta `Within::stream`, inclusive a rota de comprimentos distintos, e em B conta `referenceDeviation`. O tempo de `quick` exclui a passagem pela condição quando o QR não foi tentado. `deferred` mede o corpo da conferência, que pode ocorrer depois de `span`. `solve` pode estar dentro de `deferred`, assim como `stable` pode estar dentro de `replay`. **Os tempos são inclusivos e não podem ser somados.** A contagem nula de uma rota indica que ela não foi acionada nestes documentos. Os controles sintéticos continuam necessários.

O [construtor](../../tools/validation/recheck_build.py) verifica os pontos de inserção, usa exportações Git temporárias e registra os hashes da [sonda](../../tools/validation/recheck_probe.hpp), do script e dos binários. O [coletor](../../tools/validation/rechecks.py) retira opções de diagnóstico do ambiente, usa uma thread, lote unitário e leitura síncrona. Confere entradas, saídas originais, recursos, número de registros e correspondência com a execução normal. Os tempos vêm de `CLOCK_THREAD_CPUTIME_ID`, incluem a instrumentação e foram obtidos sob carga concorrente. Reservamos a comparação de vazão para [ensaios pareados sem instrumentação](../../docs/BENCHMARK_CORRECOES.md).

```bash
python "$V/recheck_build.py" "$KENLM" "$L/bin"
python "$V/rechecks.py" "$W" "$L/bin" "$L/rechecks" B "$BM"
python "$V/rechecks.py" "$W" "$L/bin" "$L/rechecks" A "$AM"
```

## Projeções no caminho de Cholesky da [#12](https://github.com/galdutro13/NILC-CPP/issues/12)

O teste de equivalência específico de AVX-512 devolve 77 quando o compilador não define `__AVX512F__`. Para verificar a lógica alterada em [22a1704](https://github.com/galdutro13/NILC-CPP/commit/22a170475348d84d36b5819f07a0b7c60b4e4b46), o [controle escalar](../../tools/validation/cholesky_lanes.py) compila uma cópia temporária do bloco ativo. Substitui quatro intrínsecas por operações sobre oito números em paralelo lógico, incluindo `std::fma` para os produtos com soma e subtração. Os cálculos de norma, pivô, dependência linear e projeção permanecem os da versão em estudo. O resultado desta verificação vale para o algoritmo. A [execução em emulador](PLATAFORMAS.md#instruções-avx-512-em-um-segundo-emulador) também reproduziu os resultados com os binários AVX-512. A execução nativa em processador compatível continua pendente.

Considere o primeiro vetor `x = (1, 1, 0, …, 0)` e os alvos de uma palavra `x` e `2x`. Ambos pertencem ao espaço gerado por `x`. O cosseno com a própria projeção deve ser 1. O primeiro aciona a remoção de duplicata e o segundo, a detecção de dependência linear. A dividia uma norma calculada em precisão dupla pela norma do alvo armazenada em precisão simples.

| Controle no Apple M5 | A, 9982d77 | Candidata, 96b2be6 |
| --- | ---: | ---: |
| Vetor repetido | 1,0000000171142713 | 1 |
| Vetor proporcional | 1,0000000171142713 | 1 |
| Desacordos com 1 a cinco casas | 0 | 0 |

Os dois valores de A violam o limite matemático antes da publicação. Estes exemplos isolam a causa e por si sós não demonstram impacto na quinta casa. A [bateria de precisão](../../docs/CONTROLES.md) mede esse impacto em outros exemplos. Os resultados da tabela se repetiram com `NILC_CHOLESKY_REPAIR` ausente e igual a 1. Nos dois modos, a grade de seis famílias e 14 tamanhos de 2 a 300 vetores também satisfez os critérios do [teste original](../../tests/cholesky.cpp), que incluem aceitar ou recusar a fatoração e comparar as soluções aceitas com Gram–Schmidt em duas passagens, com erro absoluto máximo de 10⁻⁹. A candidata passou nos mesmos controles escalares com GCC 14.2 em Linux ARM64 virtualizado e x86-64 emulado. Separadamente, GCC compilou o código com `-march=icelake-server`.

```bash
# A primeira chamada deve detectar os dois cossenos de A acima de 1.
python tools/validation/cholesky_lanes.py /caminho/para/9982d77
python tools/validation/cholesky_lanes.py .
```

## Controles aritméticos dos trechos CUDA das #10 e #11

O [ensaio em CPU](../../tools/validation/device_arithmetic.py) extrai trechos de [similarity.cu](../../src/similarity.cu) e [span.cu](../../src/span.cu) de cada revisão. Usa uma cópia temporária, com as cargas e os produtos das posições da matriz em duas passagens sequenciais. A soma escalar substitui a redução entre threads. O controle de projeção recebe a base já transformada. Isso testa a matemática e os índices dos trechos isolados. Permanecem fora do ensaio a fatoração no dispositivo, as transferências, a sincronização, a redução em warp, o código de máquina NVIDIA e o tempo de GPU.

- **Pares.** Em 23 tamanhos de 2 a 1.025, cada sentença está em seu próprio parágrafo. Cada vetor é um eixo coordenado com sinal e escala em potência de dois. Há 1.729.740 pares, com cossenos exatos −1, 0 ou 1. Em cada eixo, sejam `n` a contagem e `s` a soma dos sinais. A contribuição para a soma é `(s² − n)/2` e para a soma dos quadrados é `n(n − 1)/2`. Os 21 conjuntos que têm pares no mesmo eixo evidenciam a perda da segunda soma em A. Em 15 vetores, por exemplo, as somas esperadas são 6 e 30, e A produz 6 e 0.
- **Histórico.** Em um lote de 301 posições, os 300 alvos são os 300 vetores unitários ortogonais. A primeira coluna do histórico, mantida em separado, assume cada um desses vetores por vez. O cosseno esperado é 1 na posição correspondente e 0 nas demais. Em A, com a primeira coluna igual ao último alvo, a posição de índice 300 produz 0 em vez de 1.

| Revisão | Conjuntos de pares corretos | Projeções corretas |
| --- | ---: | ---: |
| 9982d77 e f9b821e | 2 / 23 | 89.999 / 90.000 |
| [8ee1095](https://github.com/galdutro13/NILC-CPP/commit/8ee1095b1551d8bb4719804c04772fa0abefd9da), #10 | 23 / 23 | 89.999 / 90.000 |
| [afd60d5](https://github.com/galdutro13/NILC-CPP/commit/afd60d5d93a94cf3fd93d44dbf905e28da638c1e), #11 e candidata 96b2be6 | 23 / 23 | 90.000 / 90.000 |

No Mac, os códigos de saída com ASan e UBSan foram 3 nas duas primeiras revisões anteriores à #10, 2 na intermediária e 0 nas duas posteriores à #11. Cada bit assinala uma das duas falhas. Os extremos também foram verificados em compilação sem os sanitizadores.

```bash
# A raiz fornecida precisa conter src/ da revisão avaliada.
python tools/validation/device_arithmetic.py /caminho/para/revisao --sanitize
```

Os [testes de pares](../../tests/gpu_pairs.cpp) e de [projeção no dispositivo](../../tests/gpu_span.cpp) permanecem necessários em uma GPU compatível. Consulte o [protocolo Linux](../../docs/BENCHMARK_CORRECOES.md).

## Limites de memória para consultar a referência

O maior documento da amostra tem 135.544 sentenças e 1.073.825 tokens segundo o próprio NILC-Metrix. Antes de executar operações que poderiam esgotar a máquina, contamos as posições que a implementação precisa manter em memória. Nos 24 documentos acima de 200 mil caracteres contamos 624.167 sentenças e 4.942.190 tokens. Nenhuma sentença desse grupo tinha zero tokens.

| Operação em R | Mínimo no maior documento | Textos com mínimo acima dos 7,748 GiB da máquina virtual | Acima dos 32 GiB do Mac |
| --- | ---: | ---: | ---: |
| Média de todos os pares | 68,44 GiB | 3 | 1 |
| Desvio de todos os pares | 136,88 GiB | 5 | 1 |
| Histórico acumulado, `givenness` | 534,65 GiB | 15 | 5 |
| Projeção sobre o histórico, `span` | 532,25 GiB | 14 | 5 |

São limites inferiores por operação na imagem de referência, em memória de objetos, sem presumir residência integral em RAM. As linhas podem abranger os mesmos textos e não devem ser somadas. Estar abaixo do limite não garante execução. A lista de pares ainda contém objetos numéricos e há outros vetores, índices, modelos e operações temporárias. No ambiente experimental o contêiner também tem limite próprio, sem memória de troca adicional.

Dois exemplos ilustram o efeito do histórico. Na medição de `lsa_givenness_mean` e `lsa_givenness_std` com 13.123 sentenças e 115.011 tokens, a execução completa de R sob um limite de 6.700 MiB levou 516,3 segundos. Os valores de 0,61231 e 0,24532 coincidiram com o motor final. Em outra entrada de 13.267 sentenças e 125.945 tokens, a execução sob um limite de 6.770 MiB terminou após 413,3 segundos. O Docker registrou um evento de falta de memória. A média foi interrompida e o desvio nem chegou a começar naquela tentativa. Nessa mesma entrada, o cálculo de todos os pares completou a média e o desvio em 2.171,9 segundos sob um limite de 6.500 MiB. Os dois motores devolveram 0,40299 e 0,26366. O [registro de cobertura](carolina/python/reference-gaps.csv) considera as retentativas, sem converter uma falha em zero.

Com mais memória disponível na máquina virtual, repetimos a consulta de histórico acumulado das 13.267 sentenças sob um limite de 7.200 MiB. A consulta terminou após 331,9 segundos por falta de memória, confirmada pelo Docker. A média e o desvio permaneceram sem resposta direta.

Nas chamadas isoladas a `lsa_all_mean`, a entrada de 15.833 sentenças levou 1.075,0 segundos sob o limite de 5.250 MiB. A média passou de 0,37345 em A a 0,37284 no motor corrigido e em R. Com 16.318 sentenças, a primeira chamada de R, limitada a 5.350 MiB, terminou por falta de memória após 1.121,2 segundos, com evento registrado pelo Docker. Com 6.000 MiB, a repetição do mesmo cálculo completou em 976,3 segundos. A média passou de 0,45929 em A a 0,45915 no motor corrigido e em R. Contamos cada resultado uma vez. Esses tempos abrangem a inicialização de cada processo e servem para documentar a cobertura.

- A implementação [enumera cada par uma vez](https://github.com/galdutro13/nilcmetrix/blob/a0d1f264e12a2d1ae668ac39283bf40702597a84/text_metrics/utils.py#L41-L50) e [retém os cossenos em uma lista](https://github.com/galdutro13/nilcmetrix/blob/a0d1f264e12a2d1ae668ac39283bf40702597a84/text_metrics/metrics/lsa.py#L42-L53). Só para os endereços, são oito bytes por par. Na [conversão para o cálculo do desvio](https://github.com/galdutro13/nilcmetrix/blob/a0d1f264e12a2d1ae668ac39283bf40702597a84/text_metrics/metrics/lsa.py#L196-L197), o vetor de valores em dupla precisão coexiste com a lista.
- O [cache de vetores](https://github.com/galdutro13/nilcmetrix/blob/a0d1f264e12a2d1ae668ac39283bf40702597a84/text_metrics/tools/lsa.py#L54-L73) guarda uma tupla com **todos** os tokens de cada prefixo, antes da filtragem por comprimento da palavra. Os comprimentos crescem, de modo que essas chaves são distintas. O [histórico acumulado](https://github.com/galdutro13/nilcmetrix/blob/a0d1f264e12a2d1ae668ac39283bf40702597a84/text_metrics/metrics/lsa.py#L251-L260) gera prefixos de uma a `n−1` sentenças. A [projeção](https://github.com/galdutro13/nilcmetrix/blob/a0d1f264e12a2d1ae668ac39283bf40702597a84/text_metrics/metrics/lsa.py#L348-L397) gera os de uma a `n−301` com 300 dimensões. Contamos somente os endereços dessas tuplas, mesmo quando representam muitas ocorrências da mesma palavra.

Para repetir a conta na [imagem e revisão fixadas](../../tools/validation/run_python.py), aplique esta função a cada corpo integral de `main-extreme` em R. Os resultados são bytes por documento na ordem da tabela. A máquina virtual expôs 8.319.504.384 bytes.

```python
from itertools import accumulate
import sys
import text_metrics as tm
from text_metrics.resource_pool import rp

def limites(texto):
    rp._unpinned_cache.clear()
    assert sys.getsizeof([None]) - sys.getsizeof([]) == 8
    assert sys.getsizeof((None,)) - sys.getsizeof(()) == 8
    finais = list(accumulate(map(len, rp.tokens(tm.Text(texto)))))
    n = len(finais)
    pares = n * (n - 1) // 2
    return 8 * pares, 16 * pares, 8 * sum(set(finais[:-1])), 8 * sum(set(finais[:-301]))
```

Verificamos a conta em R com 305 sentenças da forma `A casa tem {i} janelas.`, numeradas de zero a 304. Os 46.360 pares usaram 394.912 bytes nas posições reservadas da lista, acima dos 370.880 necessários. O vetor NumPy ocupou exatamente 370.880 bytes de dados. As 304 chaves de prefixos de `givenness` e as quatro de `span` estavam no cache após cada chamada isolada. Descontando as tuplas vazias, medimos 2.225.280 e 480 bytes, respectivamente, como previsto. A verificação de memória não produz escores para preencher lacunas de R.
