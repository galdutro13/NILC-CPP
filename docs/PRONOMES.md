# Protocolo de comparação de pronomes

A [ampliação para outras cinco bases da UD 2.19](../reports/validation/DOMINIOS.md) inclui o PortJur e duas obras literárias. Encontramos mesóclises com objetos expressos. A mudança de F1 depende de poucas observações e da interpretação dos expletivos. As duas extensões da #17 permanecem opcionais.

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
## Validação externa das variantes de oblíquos

A decisão aprovada na #17 preserva a regra corrigida do NILC-Metrix por padrão e mantém “se”. A CLI e o construtor explícito permitem avaliar só mesóclise, só o filtro de sujeito de infinitivo ou as duas extensões. O inventário de formas é o mesmo nos quatro modos. A classificação de clíticos por posição se baseia na [descrição de segmentação da UD para o português](https://universaldependencies.org/pt/index.html). A UD separa clíticos que o extrator mantém em um token de superfície. A identificação do clítico e a classificação de sua função são perguntas distintas.

Ampliei a avaliação com as partições disponíveis de quatro bases externas da UD 2.19, sem reajustar as regras nesses dados. O [Bosque](https://universaldependencies.org/treebanks/pt_bosque/index.html) contém CETENFolha (CF, Brasil) e CETEMPúblico (CP, Portugal), avaliados separadamente. O [PetroGold](https://github.com/UniversalDependencies/UD_Portuguese-PetroGold/tree/20c2c3017a7e8d5e83e238b320723160bffbb847) contém textos acadêmicos brasileiros. O [GSD](https://github.com/UniversalDependencies/UD_Portuguese-GSD/tree/f8a0b62a7aa4990576bf123f259ffb4df25e5e69) e o [PUD](https://github.com/UniversalDependencies/UD_Portuguese-PUD/tree/6c8245f3165a6f8c5482eb8d311a8171de6d15d8) foram usados apenas para auditar mudanças, pois falta a marca PronType=Prs em muitos pronomes pessoais. Não imputar negativos pela ausência desse atributo. Foram 31.323 sentenças externas ao Porttinari, sem inferência de representatividade para a população brasileira.

Cada célula numérica traz precisão, revocação e F1, nessa ordem, com as etiquetas automáticas e a referência sintática do protocolo.

| Painel | Padrão | Mesóclise | Filtro de infinitivo | Ambos |
| --- | --- | --- | --- | --- |
| Porttinari, teste, 1.683 | 0,91176 / 0,63265 / 0,74699 | 0,91176 / 0,63265 / 0,74699 | 0,91176 / 0,63265 / 0,74699 | 0,91176 / 0,63265 / 0,74699 |
| Bosque CF, 4.207 | 0,65385 / 0,76981 / 0,70711 | 0,65385 / 0,76981 / 0,70711 | 0,65385 / 0,76981 / 0,70711 | 0,65385 / 0,76981 / 0,70711 |
| PetroGold, 8.946 | 0,84524 / 0,62832 / 0,72081 | 0,84524 / 0,62832 / 0,72081 | 0,85030 / 0,62832 / 0,72265 | 0,85030 / 0,62832 / 0,72265 |
| Bosque CP, 5.150 | 0,66585 / 0,80059 / 0,72703 | 0,66585 / 0,80059 / 0,72703 | 0,66585 / 0,80059 / 0,72703 | 0,66585 / 0,80059 / 0,72703 |

O filtro de sujeito eliminou um falso positivo no PetroGold, de 26 para 25, com 142 positivos verdadeiros e 84 falsos negativos. No Bosque CP a mesóclise adicionou 14 posições de função inconclusiva. Com as etiquetas derivadas da UD, em vez das automáticas, recuperou um positivo sobre 677 e o F1 no CP foi de 0,81477 a 0,81555. No GSD (12.020) e no PUD (1.000), as variantes não mudaram as detecções automáticas. Nenhum desses resultados estabelece ganho consistente para o português brasileiro. O padrão permanece inalterado e a adoção em qualquer dos projetos depende de aprovação futura.

Para reproduzir, colocar os diretórios Bosque, PetroGold, GSD e PUD da distribuição 2.19 em `$UD19`. Os [hashes das dez partições](../tools/validation/ud19.sha256) são verificados na leitura. A saída inclui as contagens de exclusões, TP, FP, FN e as taxas com etiquetas UD e de produção.

```sh
python tools/validation/oblique_transfer.py --ud "$UD19" --models "$D/models" \
  --exe "$NILC_CLI" --out "$PAINEL/externo"
```

## Critério adotado para “aquilo”, “naquilo”, “tal” e “tais”

A #18 mantém a equivalência com a tabela do NILC-Metrix corrigido. “Tal” conta candidatos singulares dos dois gêneros e “tais” conta os plurais. “Aquilo” e “naquilo” aceitam somente o masculino singular. Essa restrição é uma convenção da heurística e pode omitir candidatos femininos ou não representar uma retomada de evento. A referência pode ser discursiva mesmo quando a contagem é zero.

A aceitação dos dois gêneros no singular fica registrada como possível melhoria metodológica. A decisão requer um corpus com anotação independente de correferência, separação de retomadas nominais e de eventos, medida de cobertura do antecedente e do número de candidatos adicionais por ocorrência. Uma mera elevação da média de candidatos não valida a mudança. Nenhuma ampliação de gênero foi ativada.

## Critério adotado para “mesmo” e “próprio”

A #19 reconhece uma única ocorrência para cada par contíguo dos artigos o, a, os e as com “mesmo” ou “próprio” na flexão correspondente. Não atravessa sinais nem fronteiras de sentença. Um N ou NPROP imediatamente após o par exclui a ocorrência inteira, inclusive do divisor. As sentenças são as originais e não há retokenização. O filtro só vale para os oito pares.

O NILC-Metrix corrigido conta também os pares seguidos de substantivo. Assim, “A casa. A mesma casa.” recebe 0 neste programa e 1 na referência. “A casa. A mesma e este.” recebe (1 + 0)/2 em ambos. Esta divergência intencional reduz a contagem de modificadores e usos enfáticos. Etiquetas incorretas ou palavras intervenientes podem fazer a heurística falhar. O teste de função nominal não equivale à resolução de correferência.

### Transferência do filtro para as bases externas

O [mesmo comando](#validação-externa-das-variantes-de-oblíquos) produz [pairs.json](../reports/validation/pairs.json) com os resultados por base. Nas 31.323 sentenças, os 357 pares anotados alinharam com os tokens automáticos. A função sintática de 59 deles ficou fora dos critérios fixados no Porttinari. Entre os 298 restantes, 40 tinham função nominal e 258 eram modificadores. A classificação usa UPOS e relações de dependência, sem depender de PronType=Prs. Por isso GSD e PUD admitem esta verificação mesmo com a limitação descrita para os oblíquos.

| Base | Pares / indeterminados | Nominais preservados | Adnominais excluídos | F1 literal | F1 com filtro automático | F1 com filtro e etiquetas UD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Bosque CF, Brasil | 42 / 7 | 2 de 2 | 31 de 33 | 0,1081 | 0,6667 | 0,8000 |
| PetroGold, Brasil | 127 / 18 | 14 de 15 | 94 de 94 | 0,2419 | 0,9655 | 1,0000 |
| Bosque CP, Portugal | 69 / 12 | 12 de 12 | 42 de 45 | 0,3478 | 0,8889 | 0,9600 |
| GSD | 114 / 20 | 10 de 11 | 79 de 83 | 0,2095 | 0,8000 | 0,8800 |
| PUD | 5 / 2 | 0 de 0 | 3 de 3 | 0,0000 | indefinido | indefinido |
| **Conjunto** | **357 / 59** | **38 de 40** | **249 de 258** | **0,2367** | **0,8736** | **0,9412** |

As duas colunas de contagens de acertos usam o filtro automático. O F1 é 2VP / (2VP + FP + FN). No PUD, o filtro não fez nenhuma predição positiva e não havia positivos identificáveis. A regra literal fez três predições incorretas.

No Bosque CF e no PetroGold em conjunto, o filtro automático preservou 16 dos 17 positivos e excluiu 125 dos 127 negativos. A única perda no PetroGold ocorreu com um verbo que recebeu N. No GSD houve uma perda com uma conjunção subordinativa que recebeu N. Fixando as etiquetas UD, o filtro preservou todos os 40 positivos, porém manteve cinco falsos positivos nas cinco partições combinadas. Três destes antecediam numerais. As anotações de classe do token seguinte ajudam a separar o erro do etiquetador da limitação de uma regra restrita à palavra imediata.

Esta medida é condicional à ocorrência de um dos oito pares contíguos e à função sintática identificável. Não mede cobertura de todos os demonstrativos, nem se o antecedente de um par aceito está na sentença anterior. São controles de transferência, sem pesos populacionais. O teste de [erros de classificação](../tests/study.py) inclui um modificador, um sujeito, um uso incerto e uma quebra de sentença.

### Sensibilidade aos 59 pares de função indeterminada

O ganho de F1 do filtro automático permanece positivo ao atribuir qualquer combinação de rótulos binários aos 59 pares excluídos da avaliação principal. O custo em revocação também persiste no conjunto das cinco partições. Somamos as contagens de ocorrências antes de calcular cada taxa, sem dar o mesmo peso a bases de tamanhos diferentes.

Nas reexecuções com `ccebc8b` e `6a15be2`, o arquivo de entrada e o registro de etiquetas das 31.323 sentenças foram idênticos aos originais. O filtro manteve 57 dos 59 pares incertos e excluiu dois. Para cada combinação, usamos a mesma classificação hipotética nos dois métodos. Se `x` dos 57 mantidos e `y` dos dois excluídos tiverem função nominal, a contagem literal tem `40 + x + y` verdadeiros positivos e faz 357 predições. O filtro tem `38 + x` verdadeiros positivos e faz 104 predições. Há `40 + x + y` positivos de referência.

O [controle de sensibilidade](../tools/validation/pair_bounds.py) avaliou as 58 × 3 combinações de contagens, que cobrem todas as atribuições binárias. Por exemplo, no caso mais desfavorável ao ganho de F1, `x = 0` e `y = 2`. A diferença é `76/146 − 84/399 = 0,31002`. A tabela mostra o menor e o maior valor de **filtro menos contagem literal** em cada taxa. As pontas de colunas distintas podem corresponder a classificações diferentes.

| Conjunto | Pares incertos | Δ precisão | Δ revocação | Δ F1 |
| --- | ---: | ---: | ---: | ---: |
| Bosque CF e PetroGold | 25 | +0,27150 a +0,70497 | −0,05882 a −0,02381 | +0,35054 a +0,56660 |
| Cinco partições | 59 | +0,24774 a +0,64175 | −0,09524 a −0,02062 | +0,31002 a +0,51796 |

Os [limites por base](../reports/validation/pair-bounds.json) incluem o controle com etiquetas UD e registram denominadores nulos. No PUD a variação do F1 pode ser zero. Trata-se de uma análise posterior de sensibilidade, restrita aos pares e às duas classes consideradas. Os limites não são intervalos de confiança. Não atribuímos rótulos definitivos aos pares incertos e não alteramos as regras de produção.

Para reproduzir com uma pasta nova e a mesma versão de UD, execute na raiz do projeto.

```bash
python tools/validation/pair_bounds.py "$UD19" "$D/models" "$NILC_CLI" \
  "$PAINEL/sensibilidade-19" reports/validation/pairs.json "$PAINEL/limites-19.json"
python tests/study.py Study.test_demonstrative_filter_bounds
```

## Painel principal do Carolina

Para reproduzir a [análise de sensibilidade](../reports/validation/variants.csv), use as variáveis e os dados privados da [campanha Carolina](CAROLINA.md) após a extração de B e a recontagem em `language.py`. O executável precisa ser o mesmo usado na coleta principal.

```bash
python tools/validation/variants.py "$W" "$W/bin/22a1704" "$BM" \
  "$W/analysis/variants.csv"
```

Na #17, os três modos opcionais da CLI deram exatamente as 3.600 razões previstas pela recontagem Python sobre formas e etiquetas congeladas. As outras 144 métricas de `core` ficaram iguais ao padrão nas 518.400 comparações. O padrão contou 63.756 oblíquos sobre 375.480 pronomes. A mesóclise acrescentou 364 ao numerador e ao denominador. O filtro local excluiu 37 do numerador. A combinação deu 64.083 sobre 375.844. São somas de ocorrências amostrais, sem ponderar documentos.

| Alteração em relação ao padrão de B | Documentos alterados em 1.200 | Proporção ponderada e IC de 95% | Aumentos / quedas | Média ponderada de Δ | Maior módulo de Δ |
| --- | ---: | ---: | ---: | ---: | ---: |
| #17, mesóclise | 48 | 2,07% [1,49% a 2,65%] | 48 / 0 | +0,000105 | 0,03405 |
| #17, filtro de sujeito | 25 | 1,21% [0,65% a 1,77%] | 0 / 25 | −0,000730 | 0,50000 |
| #17, as duas extensões | 61 | 2,77% [1,99% a 3,54%] | 46 / 15 | −0,000625 | 0,50000 |
| #18, ambos os gêneros | 62 | 2,52% [1,73% a 3,30%] | 62 / 0 | +0,001757 | 0,37500 |
| #19, admitir todos os pares | 197 | 12,01% [10,27% a 13,74%] | 82 / 115 | +0,013282 | 8,25556 |
| #18 e #19, ambos os gêneros e todos os pares | 209 | 13,04% [11,27% a 14,81%] | 111 / 98 | +0,015022 | 8,25556 |

Δ é a alternativa menos o padrão aprovado. Em 12 documentos, ambas as extensões de #17 mudaram a razão quando ativadas isoladamente. Os 61 documentos com mudança conjunta são a união dos dois conjuntos. Um efeito máximo alto pode coexistir com uma média próxima de zero quando há poucos pronomes em parte dos textos e as direções se compensam. Esses documentos não contêm a anotação sintática exigida pelo teste de acurácia. Prevalência de mudanças não confirma ganhos de precisão ou revocação. A decisão de manter os modos opcionais é sustentada pela [avaliação externa](#validação-externa-das-variantes-de-oblíquos).

Para #18 e #19, a análise usou os quatro recálculos com as mesmas etiquetas. A regra aprovada preservou 613 pares e eliminou 1.772 seguidos de N ou NPROP. O aumento de gênero acrescentaria 365 candidatos às 57.444 ocorrências de demonstrativos, sem comprovar a identidade de um antecedente. O filtro adnominal modifica tanto o numerador quanto o divisor, de modo que a média pode subir ou cair. A escolha do lema da #15 também afeta a concordância nominal em dois documentos. As interações ficam registradas na matriz privada de comparação.

## Construções raras e função sintática

A [auditoria das formas](../reports/validation/external.json) usa o mesmo alinhamento e a [reprodução externa dos lemas](LEMAS.md#reprodução-externa). Não altera a definição de acerto utilizada na tabela de precisão, revocação e F1. Separa a ocorrência de uma construção da função sintática de cada pronome. É possível reconhecer a primeira e ainda ter informação insuficiente sobre a segunda.

**Mesóclise.** Procuramos tokens de três segmentos com dois hífens, decompostos pela UD em verbo ou auxiliar no futuro ou condicional mais pronome pessoal, com o pronome no segmento central. A busca não usou a lista de desinências do extrator. Encontrou 18 casos alinhados, todos no Bosque CP, incluindo uma grafia terminada em “-é” com anotação de futuro. Com etiquetas automáticas, a extensão acrescentou 14 dessas 18 formas. Todas as 14 estavam anotadas como expletivas. Com etiquetas UD, acrescentou 17 formas. Entre as 18, a única com pronome marcado como objeto, “torná-la-ia”, foi etiquetada automaticamente como N e não passou pela verificação de verbo. Assim, 14 reconhecimentos da forma não autorizam contabilizar 14 acertos de função oblíqua. A ausência de exemplos nas duas bases brasileiras impede concluir como a extensão generalizaria para essa variedade.

**Sujeito de infinitivo.** Para os pronomes do inventário após “de”, identificamos sujeitos anotados de infinitivo, incluindo a construção com auxiliar infinitivo ligado a outro predicado. O único exemplo das três bases foi uma passiva no PetroGold. Na UD o sujeito se liga ao particípio e o auxiliar no infinitivo recebe VAUX no mapeamento fixo. No etiquetador automático, o auxiliar recebeu V, satisfazendo o filtro experimental. O filtro corrigiu esse falso positivo apenas com a etiqueta automática. O [teste sintético](../tests/study.py) reproduz o contraste em “de elas serem vistas”.

Verificamos posição por posição que a variante conjunta preserva as adições e exclusões das duas variantes isoladas. O resultado recomenda manter a equivalência com o NILC-Metrix por padrão. Faltam casos brasileiros com anotação funcional independente, incluindo verbos irregulares, passivas, pronomes reflexivos e sujeitos separados do infinitivo por outras palavras, antes de propor uma mudança simultânea nos dois projetos.

### Efeito de classificações alternativas de “se”

A [análise de sensibilidade pareada](../reports/validation/EXPLETIVOS.md) compara o padrão e as três variantes em 66.761 sentenças. Para cada ocorrência alinhada de “se” expletivo, atribui a mesma classificação aos sistemas comparados e determina os limites de precisão, revocação e F1. No PortJur, o efeito da extensão de mesóclise sobre o F1 pode mudar de sinal. Mantivemos ambas as extensões experimentais.

## Ênclise com etiqueta pronominal

**Há uma regressão linguística compartilhada com o Python.** Em “Ana considera-a boa.”, o único pronome é o objeto direto “a”. A análise morfossintática automática dá a `considera-a` a etiqueta `PROPESS`. O C++ corrigido e o NILC-Metrix de referência publicam 0,00000 em `oblique_pronouns_ratio`. Pela interpretação linguística são um oblíquo e um pronome, razão 1,00000.

O caso foi investigado depois da avaliação principal, a partir da [issue 110 do NILC-Metrix](https://github.com/galdutro13/nilcmetrix/issues/110) e da sua [auditoria diferencial](https://github.com/galdutro13/nilcmetrix/blob/784e77d56389a15a6d0a7e3a4c9af395feaf4b8b/docs/auditorias/2026-12-auditoria-diferencial/reproducao/controles/110.md). A #110 identifica um problema adicional em R. A referência da [#17 do C++](https://github.com/galdutro13/NILC-CPP/issues/17) continua sendo a [#13 do Python](https://github.com/galdutro13/nilcmetrix/issues/13). O achado não altera os resultados nem as opções das campanhas publicadas.

A [classificação de clíticos](../src/token.hpp) encontra uma base verbal válida no DELAF. Em [`Extra::sentence`](../src/extra.hpp), a etiqueta pronominal leva ao ramo de formas livres, onde o token inteiro não pertence ao inventário. A condição seguinte, que reconheceria a forma ligada, é mutuamente exclusiva. O denominador já inclui o token pronominal. O [Python](https://github.com/galdutro13/nilcmetrix/blob/a0d1f264e12a2d1ae668ac39283bf40702597a84/text_metrics/metrics/guten.py#L2941-L2963) segue a mesma ordem.

### Controles positivos e negativos

Os dois perfis deram resultados idênticos. [17b498f](https://github.com/galdutro13/NILC-CPP/commit/17b498f) é o pai imediato de [3f9a9b5](https://github.com/galdutro13/NILC-CPP/commit/3f9a9b51720153abedcee587ce2e024e447709cf). As etiquetas do segundo token foram iguais nas quatro versões.

| Entrada | Etiqueta | 9982d77 e 17b498f | 3f9a9b5 e 6a15be2 | Esperado pela contagem manual |
| --- | --- | ---: | ---: | ---: |
| Ana considera-a boa. | PROPESS | 1 | 0 | 1 |
| Ela deixou-lhes ontem um bilhete. | N | 1 | 0,5 | 0,5 |
| Ela considera-a capaz. | V | 1 | 0,5 | 0,5 |
| A menina canta. | N | 0 | 0 | 0 |
| Ana viu-o. | N | 0 | 1 | 1 |

Fixando apenas a etiqueta da forma hifenizada, sem mudar os demais tokens de “Ela deixou-lhes ontem um bilhete.”, o analisador do C++ e a chamada direta a R deram 0,5 com `V` e `N`, e zero com `PROPESS` e `PROSUB`. “Ela considera-a capaz.” repetiu os quatro resultados. Os casos evidenciam por que retornar integralmente à lógica anterior perderia outros acertos.

### Exposição e limites da anotação

- Na [amostra principal](../reports/validation/IMPACTO.md), recontamos as 1.200 razões na configuração publicada. Houve 12.772 ocorrências com sufixo elegível e base verbal no DELAF. Só uma também tinha etiqueta pronominal. C++ e R deram 0,23673 nesse texto. Acrescentar uma ocorrência ao numerador, preservando o denominador já correto, levaria de 174/735 a 175/735, ou 0,23810. É um cálculo de sensibilidade. A exposição por si só não classifica a função sintática.
- Nas 66.761 entradas dos [nove painéis externos](../reports/validation/EXPLETIVOS.md), encontramos uma sobreposição do mesmo tipo em 4.290 candidatos. A [anotação do DANTEStocks](https://github.com/UniversalDependencies/UD_Portuguese-DANTEStocks/blob/a3a9d3d7b07552e431505fedc62a2184feb7c63f/pt_dantestocks-ud-train.conllu#L59156-L59158) identifica “la” como objeto de “destruí”. A anotação separa verbo, hífen e clítico. O etiquetador automático une “destruí-la” e dá `PROPESS`. O [alinhamento estrito](../tools/validation/porttinari.py) excluiu as três posições. Portanto, a perda não aparece em precisão, revocação ou F1 já publicados. O caso não autoriza reclassificar outros segmentos sem alinhamento.

**Decisão de 28 de dezembro de 2026.** Mantemos a equivalência com o NILC-Metrix nesta versão. O [registro na #17](https://github.com/galdutro13/NILC-CPP/issues/17#issuecomment-8163607215) e o teste abaixo preservam o contraexemplo para revisão conjunta dos dois projetos. Uma alternativa a avaliar é reconhecer o clítico quando a base verbal estiver no DELAF, contando o pronome uma única vez. Antes de adotar essa regra, será necessário validar os homógrafos e o tratamento de “se” e obter aprovação metodológica.

### Como reproduzir a limitação

O [teste dirigido](../tools/validation/bound_pronouns.py) cria arquivos temporários e mostra o valor esperado, o observado e a etiqueta nos dois perfis. Com `--require-recognition` ele retorna erro enquanto houver um contraexemplo. Esse teste de validade linguística é separado dos testes de compatibilidade.

```bash
D="$PWD/build/corrigido"
python tools/validation/bound_pronouns.py "$D/mac/nilc-cpp" "$D/models"
python tools/validation/bound_pronouns.py "$D/mac/nilc-cpp" "$D/models" --require-recognition
```

Para as recontagens opcionais, use `--panel "$W"` com os artefatos do [estudo do Carolina](CAROLINA.md) e `--ud-panel` com a pasta produzida por `oblique_bounds.py`. Cada execução histórica deve usar os modelos correspondentes à sua revisão. Os dados textuais e identificadores individuais permanecem locais.
