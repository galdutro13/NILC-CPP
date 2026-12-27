# Protocolo de comparação de pronomes

O protocolo das [#17](https://github.com/galdutro13/NILC-CPP/issues/17), [#18](https://github.com/galdutro13/NILC-CPP/issues/18) e [#19](https://github.com/galdutro13/NILC-CPP/issues/19) separa a validação linguística da comparação de programas. Os arquivos de texto e as anotações individuais ficam fora do repositório.

## Amostras e controles

Usar a mesma revisão do [Porttinari-base](https://github.com/UniversalDependencies/UD_Portuguese-Porttinari/tree/36e089fdf03ee8c2b4b6f643347b675b5d0f9d3f) e os mesmos filtros de documentos e sentenças da [seleção de lemas](LEMAS.md). O treino serve para conferir o formato e os campos disponíveis. Fixar as regras antes de consultar os acertos no teste. Somente tokens de superfície idênticos alinhados em ordem por `porttinari.align` entram na comparação com o anotador automático. Avaliar a mesma posição com etiquetas derivadas da UD e etiquetas de produção. Não usar o papel sintático da resposta como entrada do classificador. Reportar lacunas de alinhamento.

No Porttinari cada observação de entrada é uma sentença da partição. Agrupar por documento para medir os erros das razões, sem inventar contiguidade entre trechos. Usar os documentos inteiros do piloto Carolina para medir o efeito sobre os escores com a segmentação do programa. Se as construções forem raras, ampliar a contagem de ocorrências com a amostra de desempenho separada. Nenhum desses números estima a população ponderada do estudo principal.

## Oblíquos

**Referência sintática.** Considerar as formas de pronomes pessoais com `PronType=Prs` no inventário de formas pessoais, exceto possessivos. Aceitar como casos positivos os objetos `obj`, `iobj`, os oblíquos `obl` e os `nmod` regidos por preposição (dependente `case` ou forma com preposição incorporada). Tratar sujeitos como negativos. Partículas homógrafas, artigos e conjunções não pessoais são negativos. Classificar `expl` e seus subtipos, outras funções pessoais e agrupamentos de mais de um pessoal como inconclusivos. Separar o caso de `se` e reportar as duas hipóteses extremas para os usos expletivos de `se`. Uma forma pessoal sem função de objeto direto pode ser oblíqua, por exemplo em adjuntos de companhia.

**Unidade.** Atribuir o clítico ao token de superfície multivocabular. No caso de contração com preposição, usar a posição do agrupamento. Para o denominador da referência UD, contar PRON e determinantes pronominais (DET com PronType distinto de Art). Usar o mesmo subconjunto de posições decidíveis no numerador e no divisor. Essa correspondência é aproximada. Para cada documento calcular o erro absoluto na razão, com zero para divisor vazio, reportando também a restrição aos documentos com divisor UD positivo. A razão observada deve estar entre zero e um nas estratégias candidatas. No algoritmo histórico, atribuir ao token precedente os disparos por sufixo ou átono e ao atual os disparos por preposição. Preservar a condição sobre a palavra seguinte e a soma original mesmo em caso de duplicação.

**Estratégias.** Comparar o algoritmo de 9982d77 e o [inventário do NILC-Metrix corrigido](https://github.com/galdutro13/nilcmetrix/blob/83e03e56edc34b32c73edbcf025b0bb8c2044243/text_metrics/metrics/guten.py). Medir as alternativas isoladas e combinadas.

- Excluir do numerador o pessoal entre “de” com PREP e uma forma V terminada em r, res, rmos, rdes ou rem. A regra local pode confundir infinitivos com outras flexões. Serve para estudar o [sujeito de infinitivo](https://www12.senado.leg.br/manualdecomunicacao/estilos/de-o-de-ele-de-este).
- Aceitar mesóclise quando houver radical ou infinitivo com evidência verbal, clítico e desinência do futuro ou condicional, separados por dois hífens. Exigir a mesma evidência do pareamento final, etiqueta V, VAUX ou PCP ou base registrada como V no DELAF. Incluir o clítico também no divisor.
- Comparar a inclusão de “se” conforme a regra local com a exclusão conservadora do numerador, preservando o divisor. A exclusão perde alguns objetos. As [funções de se](https://doi.org/10.1590/1984-6398202549872) não são decidíveis em geral por POS. Não usar dependências de um analisador disponível somente em full.

Medir verdadeiros positivos, falsos positivos e negativos, precisão, revocação e F1, inclusive por construção. Separar erro de reconhecimento de erro de contagem. Os casos sintéticos cobrem fronteiras de sentença, pontuação, posição final, repetição, infinitivo, mesóclise, conjunção e ausência de pronomes. Cronometrar as regras no mesmo conjunto de anotações. O custo da extração completa é avaliado em ensaio próprio.

## Demonstrativos

Fixar a normalização de grau [#20](https://github.com/galdutro13/NILC-CPP/issues/20) nas quatro combinações. Medir à parte sua contribuição com a regra anterior. Cada ocorrência após a primeira sentença contribui com o número de substantivos N ou NPROP compatíveis na sentença imediatamente anterior, inclusive zero. O escore é a média dessas contagens. Preservar o número de “tal” e “tais”, aceitando ambos os gêneros. Cruzar as escolhas abaixo.

- Para “aquilo” e “naquilo”, usar o masculino singular do NILC-Metrix ou ambos os gêneros no singular. Manter as demais entradas do inventário, incluindo “daquilo”.
- Para artigo seguido de “mesmo” ou “próprio” com concordância, aceitar os oito pares contíguos na mesma sentença ou excluir pares imediatamente seguidos de N ou NPROP. A segunda alternativa é um filtro local de uso adnominal. Não atravessar sinais ou fronteiras de sentença.

No Porttinari, usar como negativos adnominais os segundos termos ligados por `amod` ou `det` a um NOUN ou PROPN. Considerar como positivos de uso nominal os segundos termos com UPOS PRON e função de sujeito, objeto ou oblíquo. Classificar os demais como indeterminados. Usar apenas pares alinhados contíguos. Examinar separadamente ênfase, retomada nominal e retomada de evento com casos construídos. O [estudo de Pezatti e Peres](https://doi.org/10.22409/gragoata.v27i58.52121) discute a variedade de usos de “mesmo”.

Contar os pares, ocorrências, candidatos, documentos com alteração e interação entre escolhas. Um candidato morfológico não identifica o referente verdadeiro. A UD não anota o conjunto de todos os candidatos nem resolve por si a escolha de gênero para pronomes invariáveis. Não inferir precisão de correferência a partir da variação dos escores.
## Resultados experimentais antes da decisão

O [protocolo](https://github.com/galdutro13/NILC-CPP/commit/effad286bc27634228f6c423937f2c3390d6d6af) foi fixado antes da avaliação. A execução de [pronouns.py](../tools/validation/pronouns.py) usou as etiquetas congeladas de produção. Em 55 controles sintéticos, as duas recontagens externas de oblíquos e demonstrativos reproduziram os dois programas nas cinco casas, com o NILC-CPP anterior às correções desta família e o NILC-Metrix corrigido. Para reproduzir, gerar `ud.trace` como em [LEMAS.md](LEMAS.md) e indicar diretório de saída novo. O argumento opcional `--panel` aceita outras saídas de `NILC_TRACE=1` com uma thread, uma por painel.

```sh
python tools/validation/pronouns.py --ud "$UD" --models "$D/models" \
  --trace "$PAINEL/ud.trace" --output "$PAINEL/resultados-pronomes" \
  --panel "$PAINEL/pilot.trace"
```

**Porttinari, teste.** Em 1.683 sentenças de 650 documentos, 30.704 dos 31.451 tokens alinharam, incluindo 1.894 dos 1.904 pronomes pelo mapeamento UD. Uma ocorrência positiva não alinhou. Ficaram inconclusivos 162 pronomes alinhados, dos quais 146 eram “se” expletivo. As taxas abaixo usam o subconjunto decidível, com 147 positivos. O erro da razão é a média dos erros absolutos nos 486 documentos com ao menos um pronome UD elegível.

| Etiquetas e estratégia | VP | FP | FN | Precisão | Revocação | F1 | Erro da razão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| UD, anterior | 90 | 8 | 57 | 0,918 | 0,612 | 0,735 | 0,0430 |
| UD, referência | 109 | 1 | 38 | 0,991 | 0,741 | 0,848 | 0,0186 |
| Automáticas, anterior | 87 | 8 | 60 | 0,916 | 0,592 | 0,719 | 0,0412 |
| Automáticas, referência | 93 | 9 | 54 | 0,912 | 0,633 | 0,747 | 0,0347 |
| Automáticas, referência sem “se” no numerador | 86 | 4 | 61 | 0,956 | 0,585 | 0,726 | 0,0360 |

Com as etiquetas automáticas, a referência acertou 80 de 87 livres sem “se”, 7 de 7 objetos “se”, 6 de 20 ligados e 0 de 33 contrações, estas últimas incluindo 27 modificadores nominais com de. A interpretação possessiva desses usos limita a validade da correspondência com a UD. Todos os 14 ligados perdidos eram alomorfes de “o”, “a”, “os” ou “as” com l inicial, em formas sem etiqueta verbal ou base reconhecida. Ao tratar os 146 expletivos como positivos, o F1 da referência sobe a 0,883. Como negativos, desce a 0,471. A classificação sintática de “se” altera substancialmente a interpretação da medida.

A mesóclise e o filtro de sujeito, isolados e combinados, empataram com a referência no teste. No piloto, os totais anteriores de 1.602 disparos e 28.499 pronomes passaram a 3.651 e 29.224 pela referência. Com as duas extensões foram 3.666 e 29.242. No conjunto dos painéis de 36, 320 e 40 documentos, o reconhecimento de mesóclise adicionou 80 posições e o filtro de infinitivo excluiu sete. São incidências do algoritmo. Uma delas tinha dois clíticos e só o último foi contado. Formas irregulares podem ser perdidas por falta de evidência verbal. “Ela contar-lhe-á.” passa de 0 para 1/2, e “É hora de ele sair.” de 1 para 0 com as extensões.

**Demonstrativos.** Entre 12 pares no teste jornalístico, oito eram modificadores nominais, um era uso nominal claro e três eram indeterminados. A regra literal produziu 1 VP e 8 FP. O filtro por substantivo imediatamente seguinte produziu 1 VP e 0 FP com ambas as fontes de etiquetas. A revocação foi 1 nas duas regras para esse único caso. O tamanho da amostra limita a generalização. “O próprio diretor” ilustra ênfase. “A mesma e este” permite retomada nominal e “Choveu. Aquilo foi estranho.” pode retomar um evento, sem candidato nominal. O zero não significa ausência de referência discursiva.

| Piloto, 36 documentos | Ocorrências | Soma de candidatos | Média das razões por documento | Mudanças frente à regra masculina literal |
| --- | ---: | ---: | ---: | ---: |
| Masculino, literal | 4.802 | 2.670 | 1,059505 | 0 |
| Masculino, filtro | 4.687 | 2.614 | 1,023893 | 8 |
| Ambos os gêneros, literal | 4.802 | 2.691 | 1,059982 | 2 |
| Ambos os gêneros, filtro | 4.687 | 2.635 | 1,024378 | 8 |

O filtro suprimiu 115 de 158 pares no piloto. A interação entre as escolhas, medida pela diferença entre os efeitos do filtro sob as duas políticas de gênero, atingiu dois documentos e módulo máximo de 0,0001623. Isoladamente, a normalização de grau mudou a média de candidatos de um documento no piloto, nove no painel de 320 e cinco no de 40. A aplicação das regras em Python ao piloto com etiquetas prontas consumiu entre 0,14 e 0,17 s de CPU para as variantes de oblíquos e entre 0,34 e 0,36 s para as quatro variantes de demonstrativos. Uma passagem por regra, com outras cargas na máquina, serve para dimensionamento. O ensaio pareado do C++ mede o impacto no produto.
