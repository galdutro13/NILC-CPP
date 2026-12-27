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
