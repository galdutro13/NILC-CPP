# Pronomes oblíquos em cinco outras bases anotadas

## A decisão sobre os oblíquos

A [#17](https://github.com/galdutro13/NILC-CPP/issues/17) mantém como padrão a regra corrigida do NILC-Metrix, incluindo o tratamento de “se”. A busca de mesóclises recuperou **um objeto indireto no PortJur e um objeto direto em O Alienista**. O ganho de F1 com as etiquetas automáticas foi, respectivamente, 0,00262 e 0,00159. A maioria dos novos casos jurídicos tem função expletiva, de interpretação incerta para esta métrica. O filtro de sujeito de infinitivo não mudou o resultado nas quatro novas coleções do Porttinari.

As duas extensões continuam experimentais. A direção do efeito depende do tratamento dos expletivos, a quantidade de objetos recuperados é pequena e houve poucos sujeitos de infinitivo com anotação explícita. Uma eventual promoção em ambos os projetos depende de mais evidência em textos brasileiros e de aprovação metodológica.

## Controles independentes

Este complemento aos [ensaios iniciais](../../docs/PRONOMES.md) usa as outras cinco coleções de português da UD 2.19, com as regras já fixadas. Cada sentença original foi uma entrada da CLI. Mantivemos as partições disponíveis, sem treinar com elas. A distribuição de gêneros dessas coleções não é representativa do Carolina. Os escores medem o reconhecimento das posições pronominais com função classificável pelo [protocolo](../../tools/validation/pronouns.py), condicionados ao alinhamento conservador de tokens. A razão publicada pelo NILC-CPP também inclui o denominador, que pode mudar.

| Coleção, revisão da UD | Sentenças | Tokens de superfície | Sem alinhamento | Positivos sem alinhamento | Alinhados de classificação incerta |
| --- | ---: | ---: | ---: | ---: | ---: |
| [PortJur](https://github.com/UniversalDependencies/UD_Portuguese-PortJur/tree/34cc63c081d015c79cdc51e1e1bc94427aedf82f) | 2.005 | 91.859 | 2.376 | 1 | 683 |
| [Alienista](https://github.com/UniversalDependencies/UD_Portuguese-Alienista/tree/8388922903c0e5d363335d42bb6e4f570f53f228) | 801 | 19.175 | 171 | 0 | 174 |
| [PPrincipe](https://github.com/UniversalDependencies/UD_Portuguese-PPrincipe/tree/6241ecb23b58c5094f3f285df95fa590f1442cbd) | 1.527 | 16.026 | 79 | 0 | 165 |
| [DANTEStocks](https://github.com/UniversalDependencies/UD_Portuguese-DANTEStocks/tree/a3a9d3d7b07552e431505fedc62a2184feb7c63f) | 4.042 | 77.576 | 14.065 | 9 | 106 |
| [CINTIL](https://github.com/UniversalDependencies/UD_Portuguese-CINTIL/tree/49d3fcb01107f0bdb9452071afa1379037427c50) | 38.400 | 441.991 | 766 | 0 | 250 |

O [PortJur](https://universaldependencies.org/treebanks/pt_portjur/index.html) abrange legislação e textos do Judiciário revistos por especialistas. [Alienista](https://universaldependencies.org/treebanks/pt_alienista/index.html) e [PPrincipe](https://universaldependencies.org/treebanks/pt_pprincipe/index.html) são obras literárias, a segunda em tradução. [DANTEStocks](https://universaldependencies.org/treebanks/pt_dantestocks/index.html) reúne mensagens sobre o mercado acionário. A [conversão do CINTIL para a UD](https://universaldependencies.org/treebanks/pt_cintil/index.html) partiu de outras convenções de anotação. Analisamos essa coleção em separado. Não somamos suas etiquetas de sujeito e objeto aos resultados brasileiros.

## Precisão, revocação e F1 da #17

Cada célula traz as três taxas nessa ordem. O resultado principal usa etiquetas automáticas do NILC-CPP. A referência de função é sempre a anotação externa. O filtro testa a exclusão de prováveis sujeitos de infinitivo após “de”. O [arquivo agregado](ud-extra.json) contém as matrizes de contagem, inclusive as avaliações com classes fixadas pela UD e as duas leituras extremas de “se”.

| Painel | Padrão | Só mesóclise | Só filtro | Ambos |
| --- | --- | --- | --- | --- |
| PortJur | 0,86765 / 0,64130 / 0,73750 | 0,86829 / 0,64493 / 0,74012 | 0,86765 / 0,64130 / 0,73750 | 0,86829 / 0,64493 / 0,74012 |
| Alienista | 0,93789 / 0,71905 / 0,81402 | 0,93808 / 0,72143 / 0,81561 | 0,93789 / 0,71905 / 0,81402 | 0,93808 / 0,72143 / 0,81561 |
| PPrincipe | 0,96262 / 0,77057 / 0,85596 | 0,96262 / 0,77057 / 0,85596 | 0,96262 / 0,77057 / 0,85596 | 0,96262 / 0,77057 / 0,85596 |
| DANTEStocks | 0,17994 / 0,62245 / 0,27918 | 0,17994 / 0,62245 / 0,27918 | 0,17994 / 0,62245 / 0,27918 | 0,17994 / 0,62245 / 0,27918 |
| CINTIL, separado | 0,72986 / 0,88734 / 0,80093 | 0,72955 / 0,89451 / 0,80365 | 0,73034 / 0,88734 / 0,80122 | 0,73002 / 0,89451 / 0,80394 |

**PortJur.** Dos 30 casos de mesóclise, 29 tinham pronome anotado como expletivo e um como objeto indireto. O modo automático acrescentou 27 detecções, das quais 26 incertas e um verdadeiro positivo. A regra padrão teve 177 VP, 27 FP e 99 FN. A extensão teve 178 VP, 27 FP e 98 FN. As três formas perdidas eram flexões de “fazer” classificadas como substantivo ou advérbio. O radical irregular “far” não bastou para confirmar um verbo. A razão mudou em 24 sentenças.

A direção do efeito depende do que se entende por oblíquo. Se todos os “se” expletivos alinhados fossem positivos, o F1 passaria de 0,90838 para 0,92460. Se fossem negativos, cairia de 0,31720 para 0,31146. Esses dois cálculos só testam a sensibilidade da avaliação. Os casos ambíguos continuam fora da tabela principal.

**Literatura.** Em Alienista os dois casos de mesóclise tinham função de objeto. A extensão com etiqueta automática recuperou um. O outro foi classificado como N. Com a etiqueta da UD recuperou os dois. Em PPrincipe, as três mesóclises acrescentadas eram de função incerta e as três razões mudaram.

**DANTEStocks.** O filtro e a mesóclise preservaram os 61 VP, 278 FP e 37 FN. Em 257 dos 278 falsos positivos, o etiquetador marcou como pronome pessoal um “se” anotado como conjunção. Com classes derivadas da UD houve 68 VP, um FP e 30 FN. A alta taxa de tokens sem alinhamento limita a interpretação. Mudar a regra de oblíquos para compensar um erro de etiquetagem poderia afetar os demais gêneros.

**CINTIL.** Para ler o rótulo do clítico, removemos um hífen inicial em 1.751 componentes pronominais reconhecíveis de tokens compostos, mantendo a grafia de entrada intacta. Três grafias com marcação adicional ficaram sem normalização. O modo automático acrescentou 18 positivos e oito negativos nas mesóclises e descartou dois sujeitos de infinitivo que eram falsos positivos. A união dos dois modos produziu 2.247 VP, 831 FP e 265 FN. O CINTIL distingue muitos usos de “se” por rótulos de sujeito e objeto que não correspondem diretamente à categoria expletiva das demais coleções.

## Efeitos sobre outras decisões

**#15.** Repetimos o [desempate de lemas](../../docs/LEMAS.md) sem ajustar as 25 preferências. Excluímos textos coincidentes com o treino após normalização de caixa e espaços. Não houve coincidências nesta ampliação. Para as formas alinhadas com múltiplos candidatos na classe anotada e o lema esperado no léxico, com etiquetas automáticas, a comparação entre ordem binária e frequência obteve os seguintes totais.

| Base | Formas | Acertos pela ordem binária | Acertos por frequência | Ganhos | Perdas | Perdas em “foi” ou “foram” |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PortJur | 547 | 193 | 417 | 228 | 4 | 4 |
| Alienista | 348 | 67 | 295 | 244 | 16 | 15 |
| PPrincipe | 200 | 59 | 161 | 108 | 6 | 5 |
| DANTEStocks | 455 | 91 | 347 | 267 | 11 | 10 |
| CINTIL | 5.678 | 989 | 5.105 | 4.134 | 18 | 14 |

**#19.** No PortJur o filtro automático preservou o único uso nominal identificável e excluiu os 21 usos adnominais, com um caso incerto. Em Alienista preservou dois nominais, excluiu 14 de 15 adnominais e houve um incerto. No DANTEStocks excluiu sete adnominais e perdeu dois dos três nominais identificáveis, com um caso incerto. As duas etiquetas seguintes preditas como N e NPROP correspondiam a SCONJ e X na UD. Os quatro casos de PPrincipe foram inconclusivos. No CINTIL, 53 de 256 pares ficaram indeterminados e os demais foram classificados como adnominais. O filtro eliminou 191 destes 203. Sem positivos observados não se estima a revocação. O objetivo é avaliar a decisão local, sem inferir acerto do antecedente.

## Reprodução

Organize as 12 partições conforme o [manifesto de hashes](../../tools/validation/ud19extra.sha256). Use a porção jornalística do Porttinari na [revisão do treino](../../tools/validation/porttinari.py), os dois conjuntos de modelos da [comparação](../../docs/CONTROLES.md) e o executável B. Opte por caminhos privados e novos para as saídas. O painel e a trilha contêm textos das bases. Publique somente agregados.

```bash
python tools/validation/extra_ud.py --ud "$UD_EXTRA" --porttinari "$PORTTINARI" \
  --models "$BM" --old "$AM" --exe "$B_CLI" \
  --out "$W/ud-extra" --output "$W/ud-extra.json"
python tests/study.py
```

O [programa](../../tools/validation/extra_ud.py) verifica modelo, arquivos de origem, ordem, identidade textual e correspondência entre posições e contagens. As 187.100 razões da CLI, em quatro modalidades, coincidiram nas cinco casas com a recontagem em Python. A comparação das três variantes com o padrão preservou 20.206.800 valores das outras 144 métricas de `core`. A mesóclise alterou 53 razões, o filtro duas e a combinação 55. Uma alteração na contagem de pronomes pode manter uma razão igual a um. Uma sentença também pode conter mais de uma construção.
