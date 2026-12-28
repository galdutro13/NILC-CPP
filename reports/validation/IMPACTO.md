# O que muda nas análises do Corpus Carolina

Nos 1.200 documentos da amostra, **todos mudaram em pelo menos uma métrica**, tanto em `core` quanto em `full`. O maior risco interpretativo aparece nas medidas de afeto. Para `positive_words`, a média ponderada caiu de 0,40348 para 0,11023 e a correlação de postos entre as versões ficou em 0,550. Reutilizar um limiar de seleção ou um ranking obtido com a versão anterior pode incluir textos diferentes. A magnitude depende também da composição do corpus.

Comparamos o [C++ anterior A](https://github.com/galdutro13/NILC-CPP/commit/9982d77cf2c366c6fd95d9073779aee178b00011) ao [C++ corrigido B](https://github.com/galdutro13/NILC-CPP/commit/22a170475348d84d36b5819f07a0b7c60b4e4b46), cada um com seus próprios recursos. Esta comparação cobre todos os documentos e independe da disponibilidade do Python. Veja a [reavaliação das 33 issues](REVISAO.md), os [controles de equivalência](../../docs/CONTROLES.md) e o [desenho e os comandos de reprodução](../../docs/CAROLINA.md).

## Universo e unidade de comparação

Os resultados ponderados descrevem os **436.992 documentos rotulados exclusivamente como `pt-BR`** no Carolina v2.0.1. A amostra, sem truncamento, abrange 120 estratos de gênero, fonte e faixa de comprimento. O tamanho efetivo é 1.030,4. Os pesos expandem cada estrato à sua participação no inventário. Contagens com `n` são observadas. Percentuais, médias e distribuições a seguir são ponderados, salvo indicação expressa. Os 36 documentos do piloto e os 360 de desempenho ficam fora desse painel.

Uma célula é o resultado de uma métrica em um documento. Contamos qualquer mudança do valor publicado nas cinco casas ou do estado. Cada linha da tabela resume separadamente um perfil. As 145 colunas comuns não se somam entre os perfis.

| Perfil | Células alteradas / total amostral | Média de alterações por documento (IC 95%) | P5 | Mediana | P95 | Mín. a máx. |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `core` | 43.780 / 174.000 | 33,12 (32,62 a 33,63) | 5 | 38 | 59 | 1 a 133 |
| `full` | 46.381 / 182.400 | 35,09 (34,56 a 35,62) | 5 | 40 | 63 | 1 a 138 |

Em `full`, 46.369 pares numéricos mudaram. Houve 1.922 transições de zero para outro número e 254 no sentido inverso. As outras 12 mudanças envolvem seis saídas de análise de constituintes em dois documentos com sentenças acima do limite do analisador. A publicou cinco zeros, seis outros valores finitos e um NaN a partir de análises parciais. B sinalizou o limite e omitiu somente essas seis saídas por documento. Esses casos entram na incidência e ficam fora da magnitude numérica. As demais 146 métricas continuaram disponíveis em ambos os textos.

Em toda a amostra, 151 das 152 colunas mudaram ao menos uma vez. Apenas `subtitles` ficou invariável. Um efeito raro nas entradas pode atingir muitas colunas no mesmo texto. As contagens de colunas ou famílias não medem a gravidade do erro. A taxa amostral de 100% não exclui documentos inalterados no restante da população.

O [censo de 135 métricas comuns](CENSO.md) encontrou pelo menos uma mudança em 436.738 de 436.992 documentos. Os 254 textos restantes estão na primeira faixa, onde [conferimos todas as colunas](#até-onde-vale-a-taxa-de-100-da-amostra). Deles, dois tiveram mudanças apenas em `full`. A média censitária de 32,80 mudanças nessas 135 colunas é comparável à estimativa ponderada de 32,51 para as mesmas métricas. A tabela acima usa os dois perfis completos.

O [teste de seleção por escore](SELECAO.md) verifica diretamente a reordenação em toda a população para essas 135 colunas. Mesmo escolhendo entre os empatados para minimizar trocas, selecionar os 21.849 maiores valores de `positive_words` com o novo motor retira 12.459 textos do conjunto anterior.

## Magnitude, direção e reordenação

A seleção abaixo cobre famílias com grande incidência, uma mudança de sinal entre métricas de ambiguidade e casos em que as duas direções se compensam. Δ é B menos A. A última coluna é a correlação ponderada dos postos médios com empates. Os CSV preservam todos os 152 resultados e mais casas para a reanálise.

| Métrica | n alterados | % alterados | Média A | Média B | Média de Δ (IC 95%) | Média de ∣Δ∣ | Postos |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `positive_words` | 1.176 | 98,06 | 0,40348 | 0,11023 | −0,29325 (−0,30504 a −0,28147) | 0,30311 | 0,550 |
| `negative_words` | 1.107 | 91,11 | 0,21241 | 0,03399 | −0,17843 (−0,18545 a −0,17141) | 0,17970 | 0,587 |
| `dalechall_adapted` | 1.118 | 92,13 | 10,21835 | 7,99119 | −2,22715 (−2,30610 a −2,14821) | 2,22716 | 0,910 |
| `content_words_ambiguity` | 1.081 | 88,29 | 4,62372 | 5,66231 | +1,03859 (+1,00316 a +1,07402) | 1,05609 | 0,872 |
| `nouns_ambiguity` | 975 | 77,89 | 2,55088 | 2,09394 | −0,45694 (−0,47966 a −0,43422) | 0,45694 | 0,892 |
| `idade_aquisicao_mean` | 1.015 | 82,42 | 4,64373 | 4,63058 | −0,01315 (−0,01767 a −0,00862) | 0,05063 | 0,995 |
| `hypernyms_verbs` | 836 | 66,39 | 0,50177 | 0,61076 | +0,10899 (+0,07711 a +0,14088) | 0,14708 | 0,765 |
| `oblique_pronouns_ratio` | 678 | 52,03 | 0,04793 | 0,10477 | +0,05684 (+0,04989 a +0,06379) | 0,06799 | 0,678 |
| `demonstrative_pronoun_ratio` | 220 | 13,45 | 0,93811 | 0,98613 | +0,04802 (+0,02814 a +0,06789) | 0,05157 | 0,981 |
| `lsa_all_std` | 450 | 26,11 | 0,09770 | 0,10485 | +0,00715 (+0,00504 a +0,00927) | 0,01683 | 0,895 |

- **Afeto.** A proporção de textos com `negative_words` igual a zero subiu de 9,74% para 24,38%. O desvio da distribuição caiu de 0,13335 para 0,03101. Em `positive_words`, 95,31% diminuíram e 2,75% aumentaram. Uma correção constante aplicada ao banco antigo não recupera as novas classificações. As medidas contam correspondências lexicais e não certificam o sentimento de um texto.
- **Legibilidade.** A mediana de Dale–Chall passou de 10,66566 a 8,42003. Entre os pares alterados a mediana da alteração absoluta foi 2,27074. A queda do escore reflete a mudança de reconhecimento lexical. Inferir uma diferença na compreensão de leitores exigiria validação independente.
- **Ambiguidade e frequência.** As razões por classe e a agregada usam populações diferentes. O crescimento da agregada com redução na de substantivos é compatível com os denominadores documentados. Em `cw_freq_brwac`, a média passou de 4,24878 a 4,49378 e o desvio de 0,59841 a 0,44342. Consulte a [recontagem lexical](lexical.json).
- **Psicolinguística.** Uma média muito próxima pode esconder mudanças individuais de sinais opostos. A idade de aquisição cresceu em 22,74% e caiu em 59,68% dos textos. Houve 328.824 aplicações do limite da escala entre 9.319.272 escores avaliados, em 937 documentos. A diferença final também incorpora mudanças de lematização.
- **Coesão.** Em `lsa_all_std`, 14,24% aumentaram e 11,88% diminuíram. A massa em zero caiu de 33,17% para 30,55%. Em `oblique_pronouns_ratio`, a mediana passou de zero para 0,07895. As [variantes experimentais](../../docs/PRONOMES.md) ficam fora das médias de B.

## Quando dois textos trocam de posição

Para cada métrica, comparamos dois documentos distintos por vez. Uma inversão exige que o maior valor em A passe a ser estritamente menor em B. Um empate desfeito indica valores iguais em A e distintos em B. Um novo empate indica o inverso. Usamos os valores publicados nas cinco casas. A [tabela das 152 métricas](carolina/ordering-ab.csv) separa também os empates preservados e as ordens estritas mantidas.

| Métrica | Inversões observadas em 719.400 pares | Inversões ponderadas | Empates desfeitos | Novos empates |
| --- | ---: | ---: | ---: | ---: |
| `positive_words` | 211.384 | 29,35% | 0,32% | 0,30% |
| `negative_words` | 181.986 | 24,99% | 0,31% | 5,12% |
| `content_words_ambiguity` | 104.407 | 15,02% | 0,06% | 0,10% |
| `idade_aquisicao_std` | 95.963 | 13,68% | <0,01% | <0,01% |
| `oblique_pronouns_ratio` | 109.430 | 12,96% | 13,98% | 1,06% |
| `dalechall_adapted` | 81.443 | 11,89% | 0,04% | 0,05% |
| `content_word_max` | 56.700 | 10,21% | 2,21% | 10,93% |
| `lsa_all_std` | 70.236 | 6,45% | 1,67% | <0,01% |

Houve pelo menos uma inversão em 149 métricas. As três exceções foram `tmp_neg_conn_ratio`, `sentence_length_min` e `subtitles`. Nas duas primeiras houve mudanças de valor. Em `oblique_pronouns_ratio`, desfazer empates foi tão relevante quanto inverter ordens. Considerando apenas pares estritamente ordenados nas duas versões, a taxa de inversão foi de 19,31% nessa métrica. Comparações desse tipo mostram onde uma seleção de documentos baseada em postos pode mudar. Não identificam qual dos dois documentos é de maior qualidade.

O [estimador](../../tools/validation/rank_changes.py) expande cada par pelo inverso da probabilidade conjunta de inclusão. Para dois documentos no mesmo estrato h, o peso é Nₕ(Nₕ−1)/[nₕ(nₕ−1)] por [amostragem sem reposição](https://www.ee.columbia.edu/~cylin/course/netsci-12/NetSci-Fall2012-Lecture4.pdf#page=14). Em estratos diferentes é o produto dos pesos individuais. Os pesos recuperam 95.480.785.536 pares na população. Excluímos da razão os pares sem ambas as observações numéricas válidas. Todas as linhas acima têm cobertura completa. Como um mesmo texto participa de vários pares, não usamos intervalos que pressuponham independência dos pares.

Conferimos o cálculo por [enumeração de todas as amostras de uma população pequena](../../tests/survey.py). Uma segunda implementação com pesos racionais sobre as saídas originais reproduziu as cinco classes para as duas polaridades, ambiguidade de palavras de conteúdo, máximo de palavras de conteúdo, pronomes oblíquos e Dale–Chall.

## Comprimento, gênero e fonte

Nos cinco [contrastes de médias](CONTRASTES.md) com grupos comparáveis, 26 das 760 diferenças mudaram de sinal. Por exemplo, a diferença de `positive_words` entre as resenhas curtas da Olist e da B2W passou de −0,11488 a +0,01335. O intervalo da candidata inclui zero. As contagens de colunas alteradas abaixo respondem a outra pergunta, a frequência com que as correções afetam cada grupo.

O corte de cinco documentos por grupo serve para a divulgação das tabelas. As quatro faixas de comprimento e as 15 fontes cobrem a amostra inteira. Os 24 grupos publicados por gênero somam 1.122 textos, com peso para 436.578 documentos do universo. Os 27 cruzamentos de gênero com fonte somam 1.113 textos, equivalentes a 436.354 documentos. Ao acrescentar a faixa de comprimento, ficam 15 grupos com 986 textos e peso de 424.536. Os grupos menores continuam nas estimativas gerais. As tabelas por gênero e por cruzamento não permitem reconstruir sozinhas o total de 436.992.

| Caracteres Unicode | n | Média de colunas alteradas em `full` | % que mudam em Dale–Chall | % em oblíquos | % em `lsa_all_std` |
| --- | ---: | ---: | ---: | ---: | ---: |
| Até 213 | 341 | 13,35 | 76,40 | 3,61 | 1,59 |
| 214 a 2.888 | 398 | 38,70 | 99,98 | 56,06 | 18,49 |
| 2.889 a 90.896 | 407 | 51,93 | 100 | 96,32 | 56,98 |
| Acima de 90.896 | 54 | 95,40 | 100 | 100 | 100 |

Mais texto dá mais oportunidades para que ao menos um gatilho ocorra. A incidência e a magnitude podem divergir. Em `positive_words`, por exemplo, a redução média na primeira faixa foi 0,3043 e na última foi 0,2687.

Na comparação marginal por gênero, as resenhas de produtos tiveram 14,58 colunas alteradas em média, as notícias 43,27, as legendas 55,16 e os registros de acórdãos 57,45. Notícias e resenhas juntas representam 327.417 documentos do inventário. A fonte e a extensão também variam entre esses grupos.

Para os contrastes a seguir, exigimos cinco ou mais documentos em cada lado de um mesmo estrato comparável. Padronizamos as duas distribuições pela massa conjunta dos estratos em comum. São associações descritivas. Apenas cinco contrastes satisfizeram o critério.

| Dimensão que varia | Condições comuns | Comparação em `full` | n em cada grupo | Diferença na média (IC 95% quando estimável) |
| --- | --- | --- | ---: | ---: |
| Comprimento | Resenhas da B2W | Segunda faixa menos primeira | 243 e 47 | +10,47 (+7,79 a +13,15) |
| Comprimento | Notícias da Folha e seções do Jornal da USP, cada uma em sua fonte | Terceira faixa menos segunda | 263 e 162 | +6,71 (+5,22 a +8,20) |
| Fonte | Resenhas até 213 caracteres | Olist menos B2W | 243 e 78 | +0,12 (−2,29 a +2,53) |
| Gênero | Jornal da USP, segunda faixa | Rádio menos seção | 32 e 8 | +3,03 |
| Gênero | STF, terceira faixa | `REQUEST_FOR_PROPOSALS_JUR_W` menos `APPELLATE_DECISION_RECORDS_JUR_W` | 74 e 6 | −4,71 |

A diferença entre as duas fontes de resenhas é pequena ante a incerteza. Os contrastes de gênero dependem de grupos pequenos. Não há suporte para isolar um efeito geral de gênero ou de procedência. Tampouco há contraste ajustado suficiente com a faixa extrema.

## Sensibilidade e uso dos dados

A média bruta de alterações em `full` foi 38,65. A ponderação proporcional produz 35,09. Excluir a população do piloto do denominador preserva 35,09. Retirar o 1% mais longo leva a 34,48. Dividir os pesos pela multiplicidade de títulos coincidentes leva a 36,81. Títulos iguais não comprovam identidade de obra. Restringir aos gêneros identificados dá 35,04. Dar o mesmo peso a cada um dos 57 gêneros conhecidos eleva a média para 65,19 e muda a pergunta populacional. Os 2.274 documentos sem gênero conhecido, cerca de 0,52% do inventário, entram na análise proporcional.

Os intervalos são pontuais, exploratórios, com estratificação e correção de população finita. Não incluem incerteza sobre anotação linguística, cobertura dos léxicos ou eventual dependência por obra. Os intervalos de mudança de mediana e dispersão usam 2.000 réplicas pareadas. Células sem sustentação para um intervalo ficam vazias. A alta incidência em textos longos tampouco permite estimar a taxa de erros linguísticos por token.

| Arquivo agregado | Como ler |
| --- | --- |
| [Famílias e perfis](carolina/families.csv) | União por documento, colunas e distribuição da contagem. `ALL` reúne o perfil. |
| [Todas as métricas](carolina/metrics.csv) | Frequência, direção, magnitude, intervalos, falhas e estados parciais. `n_invalidated` exige valor válido anterior. Uma análise anterior parcial entra em `n_partial_a`. |
| [Distribuições](carolina/ab.csv) | Linha `AB` de cada métrica. Quantis, zeros, dispersão, postos, diferenças absolutas, relativas e condicionadas à mudança. A variação relativa exclui bases nulas e identifica bases de módulo abaixo de 0,001. |
| [Cenários de ponderação](carolina/sensitivity.csv) | Cada métrica representa a incidência. As linhas finais resumem os perfis. |
| [Grupos](carolina/groups.csv) e [métricas por grupo](carolina/group-metrics.csv) | Ao menos cinco observações por grupo. Faixas de 0 a 3, em ordem crescente. As colunas `br_*` relativas à referência Python são omitidas aqui. |
| [Contrastes](carolina/contrasts.csv) | `a` e `b` designam grupos. `difference` é o segundo menos o primeiro. Para métricas compara proporções e para perfis compara contagens médias. |

## Conferência sem acesso aos textos

Na raiz, execute `python3 tools/validation/check_carolina.py`. A [verificação](../../tools/validation/check_carolina.py) reconstrói as 46.381 mudanças em `full` por métrica, família e sequência de intervenções. Confere as 55.529 ocorrências nas etapas, os denominadores dos pares de ordenação e as médias ponderadas por fonte e comprimento. Também verifica quais grupos entram nas tabelas publicadas.

A margem de 10⁻¹¹ vale apenas para recompor agregados em ponto flutuante já gravados em CSV, por exemplo ao somar estimativas por grupo em outra ordem. As contagens são inteiras e a comparação original exige igualdade nas cinco casas. Conferir os totais públicos não substitui recalcular os resultados por documento com os [dados e procedimentos do estudo](../../docs/CAROLINA.md).

## Até onde vale a taxa de 100% da amostra

A taxa amostral não se repete em toda a população. Comparamos A com o [motor final](https://github.com/galdutro13/NILC-CPP/commit/6a15be29ca78c7ed45408cf3d10ab47f9cb7164a) nas [duas primeiras faixas](short-texts.json) e na [terceira](census-support.json). Em `core` houve ao menos uma mudança em **432.368 dos 432.622 documentos** com até 90.896 caracteres (99,941%). Os 254 restantes estavam na primeira faixa. Nela também executamos `full` e encontramos 252 sem nenhuma mudança.

| Comprimento em caracteres | Perfil | Documentos com mudança / total | Células alteradas | Colunas com mudança | Média do censo | Média amostral ponderada e IC 95% |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 1 a 213 | `core` | 145.436 / 145.690 | 1.847.245 | 120 de 145 | 12,67928 | 12,86150 (11,90971 a 13,81330) |
| 1 a 213 | `full` | 145.438 / 145.690 | 1.905.017 | 127 de 152 | 13,07583 | 13,35112 (12,39644 a 14,30579) |
| 214 a 2.888 | `core` | 145.677 / 145.677 | 5.387.689 | 144 de 145 | 36,98380 | 36,70866 (35,94268 a 37,47465) |
| 2.889 a 90.896 | `core` | 141.255 / 141.255 | 6.991.271 | 143 de 145 | 49,49397 | 48,56393 (47,69387 a 49,43399) |

As três médias das duas primeiras faixas ficaram dentro dos intervalos da amostra. Na terceira, a média observada superou a estimativa em 0,93004 coluna por documento e o limite superior em 0,05998. O intervalo de 95% descreve a incerteza do sorteio. Uma estimativa pode ficar aquém do valor observado na população mesmo com o desenho corretamente aplicado. Mantivemos o sorteio e os pesos dos 1.200 textos.

Em `core`, as três faixas somaram 14.226.205 mudanças. Na terceira faixa, os 407 documentos da amostra deixaram de revelar alterações em cinco colunas. Entre elas, `adjectives_min` mudou em dois textos, `pronouns_min` em nove e `indefinite_pronouns_diversity` em 47. A extensão a `full` cobriu três estratos da segunda faixa. Os [contrastes](CONTRASTES.md#comparação-com-os-grupos-completos-do-carolina) detalham os cinco documentos com perda de resultados de sintaxe e o alcance de cada comparação.

Amostras podem deixar passar ocorrências raras. Na primeira faixa, 52 métricas com mudança em `full` não tiveram nenhuma alteração entre os 341 sorteados desse grupo. Por exemplo, `hard_conjunctions_ratio` mudou em 268 documentos e `dep_distance` em 27. Já `positive_words` mudou em 136.729. Na segunda faixa, apenas `subtitles` ficou invariável entre as 145 colunas de `core`.

Nas duas primeiras faixas, o [verificador](../../tools/validation/short_texts.py) confere a ordem dos documentos, o conteúdo, os 21 arquivos de modelo por versão e o conjunto de colunas. Entre os 739 documentos também presentes na amostra, os valores nas duas versões coincidiram com os do painel principal nos perfis cobertos. A expansão por estrato recuperou as incidências por coluna e as três médias amostrais. Uma segunda contagem, valor por valor, conferiu as **43.268.045 posições** distintas, sem duplicar as 145 colunas comuns. Todas tinham dois números finitos. Os totais incluem cada texto uma vez por perfil, inclusive quando o conteúdo se repete.

A [consulta direta ao Python corrigido](short-stable.json) reproduziu os 36.830 valores das duas versões de `core` nos 254 textos em que elas coincidiram. Em dois deles, `full` mudou mesmo assim. Nesses [dois documentos](short-syntax.json), a concordância com o Python passou de 297 para **304 de 304**. Yngve e Frazier mudaram nos dois. O mínimo, a média e o máximo do comprimento dos sintagmas nominais mudaram em um deles. A seleção depende da estabilidade de `core` e não estima a taxa de acertos das três versões no universo do Carolina.

### Oito métricas em toda a primeira faixa

Consultamos o [NILC-Metrix corrigido](https://github.com/galdutro13/nilcmetrix/tree/a0d1f264e12a2d1ae668ac39283bf40702597a84) para oito métricas nos **145.690 textos de até 213 caracteres**. A comparação por documento e métrica passou de 908.214 para **1.165.520 acertos em 1.165.520**. Toda mudança nessas oito colunas recuperou a resposta de R. As 908.214 posições restantes já coincidiam e foram preservadas. Uma segunda leitura comparou os registros originais de R com as saídas de `full` e reproduziu as contagens obtidas com `core`.

| Métrica | Diferenças de A com R no censo | Dessas, quantas nos 341 sorteados | Diferenças de 6a15be2 com R no censo |
| --- | ---: | ---: | ---: |
| `positive_words` | 136.729 | 320 | 0 |
| `negative_words` | 107.671 | 251 | 0 |
| `easy_conjunctions_ratio` | 8.265 | 25 | 0 |
| `hard_conjunctions_ratio` | 268 | 0 | 0 |
| `punctuation_ratio` | 2.288 | 5 | 0 |
| `punctuation_diversity` | 2.082 | 7 | 0 |
| `words` | 3 | 0 | 0 |
| `sentences` | 0 | 0 | 0 |

O [resumo por métrica](short-reference.json) distingue ganho e perda de concordância, mudanças sem coincidência e posições estáveis com ou sem coincidência. As métricas foram escolhidas após a análise amostral e a inspeção das margens do censo. O piloto de 576 documentos está incluído no total, assim como os textos sorteados e os selecionados por estabilidade. O resultado cobre essas oito colunas e essa faixa de comprimento. A concordância com R testa a implementação das regras comuns. Ela não mede a adequação de um léxico de afeto para classificar opiniões.

### Como refazer o censo

Para conferir os histogramas, as margens por métrica e a reprodução dos resultados amostrais publicados, basta executar `python3 tools/validation/short_texts.py published reports/validation/short-texts.json --controls reports/validation/short-stable.json reports/validation/short-syntax.json`. Os nove testes em `tests/short_texts.py` exercitam os limites, os valores ausentes, a diferença entre perfis e a verificação da amostra.

Para repetir os cálculos por documento, preparar os [painéis e as execuções principais](../../docs/CAROLINA.md) com o mesmo `W`, o executável `CLI_LX` de 6a15be2 e um diretório privado novo `OUT`. Conferir as compilações antes de registrar os hashes locais. Os lotes já concluídos podem ser reutilizados se as entradas, os modelos, os executáveis, os argumentos, as saídas e os registros continuarem íntegros.

```bash
V=tools/validation
D="$OUT/curtos"
T="$V/short_texts.py"
python "$T" extract "$CAROLINA" "$D"
python "$T" inputs "$D" "$PAINEIS/ptbr.parquet"
A_BIN="$W/bin/9982d77"
args=("$D" "$PAINEIS/ptbr.parquet" "$A_BIN" "$AM" "$CLI_LX" "$BM"
      "$(shasum -a 256 "$A_BIN" | cut -d' ' -f1)"
      "$(shasum -a 256 "$CLI_LX" | cut -d' ' -f1)")
python "$T" run "${args[@]}"
python "$T" check "${args[@]}" "$W" "$OUT/short-texts.json"
python "$T" published "$OUT/short-texts.json"
```

Com o ambiente de R do estudo principal, os comandos a seguir consultam o Python somente nos documentos escolhidos e depois conferem os recibos. O segundo conjunto é um subconjunto do primeiro. Os pares de `core` em comum não constituem novas observações.

```bash
for mode in core syntax; do
  flags=(--memory 2300m)
  if [[ "$mode" == syntax ]]; then
    flags=(--memory 2650m --syntax-only)
  fi
  args=("$D" "$PAINEIS/ptbr.parquet" "$OUT/short-texts.json"
        "$R" "$OUT/direto-$mode" "$REDE" "${flags[@]}")
  python "$V/short_stable.py" "${args[@]}"
  python "$V/short_stable.py" "${args[@]}" --check --output "$OUT/controle-$mode.json"
done
```

Para as oito métricas da primeira faixa, usar os mesmos arquivos privados e a mesma imagem de R. A primeira chamada abaixo executa as consultas que faltam. A segunda exige registros completos, confere as identidades dos modelos e das duas versões do C++, relê as respostas de R e produz o agregado.

```bash
args=("$OUT/curtos" "$PAINEIS/ptbr.parquet" "$OUT/short-texts.json"
      "$R" "$OUT/oito-metricas" "$REDE")
python "$V/short_reference.py" run "${args[@]}"
python "$V/short_reference.py" run "${args[@]}" --check "$OUT/short-reference.json"
python "$V/short_reference.py" published "$OUT/short-texts.json" "$OUT/short-reference.json"
```
