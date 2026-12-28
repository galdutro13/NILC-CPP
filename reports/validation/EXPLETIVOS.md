# Quanto a interpretação de “se” altera a avaliação da #17

A [avaliação principal](../../docs/PRONOMES.md) mantém “se” na regra padrão e exclui da pontuação os usos expletivos de classificação incerta. Para testar se uma decisão posterior sobre esses casos alteraria a conclusão, comparamos as quatro modalidades de oblíquos nas mesmas **66.761 sentenças**. Mantivemos as etiquetas automáticas do NILC-CPP. Nenhum rótulo experimental passou para o produto, para a anotação original ou para os resultados do Carolina.

**A mesóclise ainda não tem benefício consistente entre os painéis brasileiros.** No PortJur, a extensão identifica um objeto adicional, mas a direção do efeito depende de 26 expletivos. Em *O Alienista*, recupera um objeto e há ganho em todos os cenários examinados. No PetroGold, a remoção de sujeitos de infinitivo elimina um falso positivo, sem perder positivos conhecidos. Esse único acerto brasileiro não basta para estimar o desempenho do filtro em textos com outras construções.

## Efeito de cada extensão no conjunto principal

Cada célula mostra a variação de **precisão / revocação / F1**, em pontos percentuais, em relação ao padrão da #17. Recalculamos as diferenças a partir das contagens de verdadeiros positivos, falsos positivos e falsos negativos de cada painel antes de arredondar. Mantivemos as etiquetas automáticas do motor. O filtro exclui prováveis sujeitos de infinitivo. As colunas comparam cada extensão isolada e a combinação com o mesmo padrão.

| Painel | Mesóclise | Filtro | Combinação |
| --- | --- | --- | --- |
| Porttinari | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Bosque CF | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Bosque CP | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| PetroGold | 0 / 0 / 0 | +0,5061 / 0 / +0,1834 | +0,5061 / 0 / +0,1834 |
| PortJur | +0,0646 / +0,3623 / +0,2625 | 0 / 0 / 0 | +0,0646 / +0,3623 / +0,2625 |
| Alienista | +0,0192 / +0,2381 / +0,1596 | 0 / 0 / 0 | +0,0192 / +0,2381 / +0,1596 |
| PPrincipe | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| DANTEStocks | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| CINTIL | −0,0317 / +0,7166 / +0,2714 | +0,0478 / 0 / +0,0288 | +0,0157 / +0,7166 / +0,3001 |

No PetroGold, o filtro retirou um falso positivo. No PortJur e em *O Alienista*, a mesóclise recuperou um verdadeiro positivo por painel. No CINTIL, a mesóclise acrescentou 18 verdadeiros positivos e oito falsos positivos, enquanto o filtro retirou dois falsos positivos. A combinação acrescentou 18 verdadeiros positivos e seis falsos positivos. As taxas dependem de denominadores diferentes, portanto a variação de F1 da combinação precisa ser calculada diretamente.

Um zero indica que a taxa coincidiu no conjunto de posições pontuadas. Pode haver mudanças nas posições sem classificação, como os 11 expletivos do Bosque CP e os dois do PPrincipe. Preservamos os painéis separados porque as variedades linguísticas e os critérios de anotação diferem.

## O que varia

Mantivemos os [painéis anotados e os critérios de alinhamento](DOMINIOS.md). Porttinari inclui apenas o teste. As duas fontes de Bosque permanecem separadas. GSD e PUD ficam fora da classificação pela cobertura da anotação de pronomes pessoais. Os resultados de CINTIL continuam separados dos brasileiros. Não se deve interpretar a ausência de “se” com rótulo expletivo em CINTIL como evidência da inexistência dessa função.

Para cada ocorrência alinhada de pronome pessoal “se” com relação `expl`, consideramos as duas classificações possíveis para esta métrica. Cada rótulo é compartilhado pelo padrão e pela variante. Uma ocorrência não pode ser considerada positiva em um sistema e negativa no outro. Os positivos e negativos decidíveis permanecem como no protocolo. As demais posições incertas e as não alinhadas continuam excluídas.

A tabela mostra o F1 da combinação de mesóclise e filtro de sujeito de infinitivo **menos** o F1 do padrão. A coluna principal exclui os expletivos e as duas últimas os classificam todos. Por isso o resultado principal pode ficar fora desses limites. Os extremos são possíveis no conjunto observado e não são intervalos de confiança.

| Painel | “se” expletivos alinhados | Detectados só pela combinação | ΔF1 principal | Menor ΔF1 | Maior ΔF1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Porttinari | 146 | 0 | 0 | 0 | 0 |
| Bosque CF | 237 | 0 | 0 | 0 | 0 |
| Bosque CP | 745 | 11 | 0 | −0,003223 | +0,007454 |
| PetroGold | 1.884 | 0 | +0,001834 | +0,000055 | +0,000237 |
| PortJur | 674 | 26 | +0,002625 | −0,012961 | +0,039034 |
| Alienista | 152 | 0 | +0,001596 | +0,001094 | +0,001485 |
| PPrincipe | 136 | 2 | 0 | −0,001811 | +0,002979 |
| DANTEStocks | 89 | 0 | 0 | 0 | 0 |
| CINTIL | 0 | 0 | +0,003001 | +0,003001 | +0,003001 |

No [CSV com as 81 comparações](expletivos.csv) estão precisão, revocação e F1 de cada estratégia isolada e conjunta. Os campos `reference_*` referem-se ao padrão da #17. `delta` usa o conjunto decidível. `negative_delta` e `positive_delta` atribuem a todos os expletivos um único rótulo comum, respectivamente negativo ou positivo. Esses dois cenários podem subestimar a amplitude do efeito quando as ocorrências têm funções distintas.

### Quantos acertos mudariam a conclusão sobre a mesóclise

Considerando apenas a extensão da mesóclise, quantos dos “se” detectados exclusivamente pela variante precisariam ser aceitos como oblíquos para haver ganho estrito de F1? O mínimo possível supõe a classificação mais favorável dos demais expletivos. O mínimo garantido exige ganho em todas as classificações restantes.

| Painel com novas detecções | Novos “se” expletivos | Mínimo possível | Mínimo garantido |
| --- | ---: | ---: | ---: |
| Bosque CP | 11 | 3 | 5 |
| PortJur | 26 | 4 | 12 |
| PPrincipe | 2 | 1 | 1 |

Essas quantidades não estimam quantas detecções são corretas. Indicam quais ocorrências merecem adjudicação independente. Em PortJur, por exemplo, três acertos ou menos nunca produzem ganho de F1. De quatro a onze, o resultado também depende das ocorrências que as duas regras detectam em comum ou deixam passar.

## Cálculo e verificações

Fixado o total de expletivos positivos, cada sistema tem denominadores constantes para precisão, revocação e F1. O número de previsões positivas já é conhecido. O total de positivos de referência é o total decidido mais o número fixado. A diferença de cada escore é, então, uma soma de contribuições. Cada contribuição depende apenas de quem detectou a ocorrência. Há quatro grupos, representados no CSV por `neither`, `reference_only`, `variant_only` e `both`. Para cada total possível, escolhemos as menores ou maiores contribuições respeitando os tamanhos dos grupos e guardamos os extremos.

O [segundo cálculo](../../tools/validation/check_oblique_bounds.py) enumera as contagens possíveis de positivos nos grupos não vazios diretamente a partir do CSV. Nenhuma das variantes perdeu uma detecção de “se” expletivo do padrão. As duas implementações concordaram nos 81 intervalos com tolerância aritmética absoluta de 10⁻¹⁴ apenas para os indicadores de avaliação. Os [testes sintéticos](../../tests/study.py) incluem as duas direções de discordância e enumeram os rótulos individualmente.

No controle da CLI, as 267.044 razões de oblíquos reproduziram a recontagem em Python nas cinco casas. Nas outras 144 métricas de `core` não houve divergência entre as modalidades. A mesóclise alterou a razão em 67 sentenças, o filtro em três e ambos em 70. Mudança de uma razão não comprova que o token alterado seja um oblíquo.

## Reprodução

A primeira chamada usa apenas os dados publicados. Para repetir a extração, prepare as [fontes do Porttinari e da UD](../../docs/PRONOMES.md) e as [cinco bases adicionais](DOMINIOS.md#reprodução). Use os modelos de B, a CLI de [96b2be6](https://github.com/galdutro13/NILC-CPP/tree/96b2be6bb7e4dba94a945152cf5938bf66cfe719) e uma nova pasta de trabalho. O [programa](../../tools/validation/oblique_bounds.py) confere hashes dos modelos e dos arquivos de entrada. Os resultados intermediários permanecem privados.

```bash
python tools/validation/check_oblique_bounds.py reports/validation/expletivos.csv
python tools/validation/oblique_bounds.py --porttinari "$PORTTINARI" \
  --ud "$UD19" --extra "$UD_EXTRA" --models "$BM" --exe "$B_CLI" \
  --out "$W/obliquos"
cmp "$W/obliquos/bounds.csv" reports/validation/expletivos.csv
python tests/study.py
```
