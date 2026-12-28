# Verificação independente da LSA no Corpus Carolina

Este controle investiga as [#10](https://github.com/galdutro13/NILC-CPP/issues/10), [#11](https://github.com/galdutro13/NILC-CPP/issues/11) e [#12](https://github.com/galdutro13/NILC-CPP/issues/12). Compara a média e o desvio populacional dos cossenos entre todas as sentenças, entre sentenças adjacentes, entre cada sentença e o histórico acumulado e entre cada sentença e sua projeção no subespaço do histórico. As duas métricas de parágrafos ficam fora desta recontagem. A verificação complementa os [casos analíticos](../../docs/CONTROLES.md) e as chamadas diretas ao NILC-Metrix. Nenhum escore independente é incluído no conjunto de valores observados do Python.

## Resultados

Dos **9.600 valores publicados de B**, 9.568 coincidiram já na conta dos cossenos toda em dupla. Os outros 32, em 28 documentos com duas a 44 sentenças, foram reproduzidos a cinco casas por enumeração com a precisão original. Em todos os 32 casos também obtivemos o valor numérico diretamente do NILC-Metrix corrigido e ele foi idêntico ao de B. A maior diferença interna entre os dois regimes nesses casos foi aproximadamente 7,3512 × 10⁻⁷. Essa diferença não foi usada como margem de aceitação.

| Comprimento | Documentos | Sentenças | Prefixos de controle | Posto pleno certificado antes do fim | Saídas iguais em dupla | Iguais após conferir a precisão original |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Até 50.000 caracteres | 1.134 | 110.628 | 4.695 | 106 | 9.040 | 9.072 |
| 50.001 a 200.000 | 42 | 95.798 | 493 | 41 | 336 | 336 |
| Acima de 200.000 | 24 | 624.167 | 288 | 24 | 192 | 192 |
| Total | 1.200 | 830.593 | 5.476 | 171 | 9.568 | 9.600 |

Cada uma das 830.593 médias de sentença e os 5.476 prefixos amostrados coincidiram bit a bit com os vetores obtidos no contêiner. A conta global resume 16.752.832.683 pares não ordenados, incluindo 9.186.020.196 no maior documento. Para os 12 controles oficiais adicionais foram 165 sentenças e 39 prefixos, com 96 de 96 saídas iguais já em dupla.

A precisão alterou a quinta casa em sete médias globais, nove médias adjacentes, seis médias de histórico acumulado, seis desvios adjacentes e quatro desvios do histórico. Não houve diferença no desvio global nem nas duas medidas de projeção. Em um texto de duas sentenças, o mesmo cosseno entra nas três médias. A operação toda em dupla resultou em 0,6084953906 e a precisão original em 0,6084949374. Arredondar produz, respectivamente, 0,60850 e 0,60849. Essa é uma razão para preservar a precisão de origem nos cossenos e aplicar a mudança de precisão da #12 especificamente à projeção.

A confirmação é condicionada à tokenização e aos recursos do Python. A conferência dos vetores independe das matrizes internas do C++. As identificações de palavras e os vetores de entrada não são uma validação externa do modelo semântico. Uma célula sem resposta do Python permanece sem resposta, inclusive quando o cálculo independente coincide com B.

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
