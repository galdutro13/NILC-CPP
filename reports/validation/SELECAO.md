# Como a revisão altera uma seleção por escore

**Em `positive_words`, pelo menos 12.459 dos 21.849 documentos com maiores escores sairiam da seleção ao trocar o motor.** Recalcular o ponto de corte para manter o mesmo número de textos ainda troca pelo menos 57,02% do conjunto. Em `words`, com a mesma cota, saem quatro documentos. A frequência de mudanças numéricas, por si só, não informa quantos textos trocam de grupo.

Este é um diagnóstico exploratório de sensibilidade dos resultados às correções em conjunto. Usamos os mesmos [436.992 documentos, duas revisões e 135 métricas do censo](CENSO.md). As duas caudas de 5% são exemplos de uso dos escores. A análise não define quais textos têm melhor qualidade, sentimento mais positivo ou maior adequação para treinamento. Não modifica a biblioteca nem os perfis.

## Mesmo número de documentos

Para cada métrica, ordenamos os valores publicados a cinco casas e reservamos 21.849 posições em cada extremo da ordenação, a parte inteira de 5% da população. Os documentos que passam do corte entram obrigatoriamente. Completamos a cota entre os empatados. Contamos substituições, ou seja, o número que sai, igual ao que entra. Não somamos saídas e entradas.

Os resultados abaixo mostram a **menor troca possível** qualquer que seja o desempate e a maior troca possível se os desempates forem independentes. Os valores correspondem à seleção dos maiores escores. A correlação de Spearman usa todos os documentos, com postos médios nos empates.

| Métrica | Correlação de postos | Mín. de substituições | Máx. de substituições | Mín. da cota substituída |
| --- | ---: | ---: | ---: | ---: |
| `content_word_standard_deviation` | 0,85361 | 15.393 | 15.399 | 70,45% |
| `hypernyms_verbs` | 0,75958 | 14.872 | 15.019 | 68,07% |
| `positive_words` | 0,51981 | 12.459 | 14.203 | 57,02% |
| `oblique_pronouns_ratio` | 0,67314 | 11.966 | 14.523 | 54,77% |
| `negative_words` | 0,56457 | 11.721 | 12.459 | 53,65% |
| `dalechall_adapted` | 0,92194 | 6.538 | 6.538 | 29,92% |
| `words` | 0,99996 | 4 | 4 | 0,02% |

Em cinco das 135 métricas é inevitável substituir mais da metade do grupo superior. Em 31, os empates permitem preservar toda a seleção superior. A mediana dos 135 mínimos foi de 12 textos. Para a seleção dos **menores** escores, o mínimo ultrapassou metade da cota em duas métricas, `nouns_max` (18.724) e `positive_words` (11.844). Para 82 métricas o mínimo foi zero. Em `subtitles` todos os escores são iguais, a correlação é indefinida e o máximo decorre inteiramente da liberdade de escolher entre empates. Um máximo alto sem um mínimo alto não caracteriza, por si só, um efeito das correções.

## Mesmo valor de corte

A segunda pergunta é quantos documentos ficam **estritamente acima** do percentil 95 calculado com o motor anterior. Mantemos o valor do corte e deixamos mudar o tamanho do conjunto. A última coluna mostra o que acontece quando recalculamos o percentil 95 no motor final, ainda excluindo todos os empates. Esse terceiro cenário também pode selecionar menos de 21.849 textos.

| Métrica | Corte anterior → final | Antes | Depois com corte anterior | Em ambos com corte anterior | Depois com novo corte |
| --- | ---: | ---: | ---: | ---: | ---: |
| `positive_words` | 0,83333 → 0,33333 | 20.630 | 302 | 153 | 17.256 |
| `negative_words` | 0,42857 → 0,08897 | 20.856 | 75 | 57 | 21.844 |
| `dalechall_adapted` | 13,13573 → 11,06017 | 21.849 | 3.660 | 3.642 | 21.849 |
| `content_word_standard_deviation` | 0,19834 → 0,24427 | 21.843 | 67.205 | 10.772 | 21.847 |
| `oblique_pronouns_ratio` | 0,18026 → 0,33333 | 21.848 | 97.630 | 18.226 | 18.525 |
| `words` | 3.218 → 3.219 | 21.848 | 21.852 | 21.848 | 21.843 |

Em `positive_words`, 20.477 textos saem e 149 entram quando se mantém o limiar de 0,83333. Os 302 selecionados pelo motor final são todos resenhas de produtos. Desses, 297 têm até 213 caracteres. Com o novo corte de 0,33333, dos 17.256 selecionados, 17.242 são resenhas e 17.178 têm até 213 caracteres. As margens de gênero e comprimento se sobrepõem. A seleção por essa métrica concentra resenhas curtas nas duas versões.

## Quando o desempate pode mudar a conclusão

Para `positive_words`, comparamos a fração de documentos de cada fonte que passa do corte global. A população contém 126.863 textos da B2W e 33.751 da Olist. O denominador nesta tabela é o tamanho da respectiva fonte. Estas proporções medem seleção. O [contraste de médias entre resenhas curtas](CONTRASTES.md#conferência-nas-140652-resenhas-curtas) mede outra quantidade.

| Fonte | Antes, > 0,83333 | Depois, > 0,83333 | Depois, > 0,33333 | Antes com cota fixa | Depois com cota fixa |
| --- | ---: | ---: | ---: | ---: | ---: |
| B2W | 13,09% | 0,04% | 10,45% | 13,80% a 14,05% | 12,81% a 13,68% |
| Olist | 11,51% | 0,75% | 11,82% | 11,51% a 12,41% | 13,24% a 16,49% |

Ao excluir empates, a proporção da B2W era maior e a da Olist passa a ser maior. Com cota fixa, a ordem inicial vale em qualquer desempate. Na versão final, faltam 4.593 vagas a preencher entre 5.691 empatados. Se entrarem todos os 4.102 empatados da B2W e os 14 das outras fontes, sobram 477 vagas para a Olist. A B2W chega a 13,68% e a Olist a 13,24%. Dando preferência à Olist ocorre a ordem oposta. Portanto, a inversão com cota fixa depende de como se escolhem os empatados. Os extremos das faixas representam possibilidades de seleção, sem incerteza de amostragem.

## Como conferir

Os [agregados por métrica](census-ranks.json) incluem os produtos dos postos centrados e as duas tabelas de contingência. Usamos os [percentis censitários](census-distributions.csv) como cortes. Em `p95` a entrada estrita exige um escore maior e em `p5`, menor. Em `table` as linhas são do motor anterior e as colunas do final, ambas na ordem fora, empate e entrada estrita. Os índices começam em zero.

Para `positive_words` no extremo superior, 7.039 documentos entram estritamente nos dois motores. Podemos ainda conservar 490 escolhendo no empate anterior quem entra estritamente no final e 1.705 na situação inversa. Restam 156 empatados em ambos, todos aproveitáveis. A sobreposição máxima é 9.390 documentos, de onde vêm as 12.459 trocas inevitáveis. Para minimizar a sobreposição, preenchemos os empates primeiro com os documentos de fora do outro conjunto, depois com os empates comuns em ordens opostas. Só forçamos a sobreposição restante quando faltam vagas disjuntas. Neste exemplo, além dos 7.039 estritos, ao menos 607 outros ficam nos dois conjuntos.

Na [tabela por grupo](census-cutoffs.csv), `old`, `same_cut` e `recalibrated` são os totais estritos nos três cenários. Os campos terminados em `_both` são as interseções com `old`. Para calcular a faixa de uma fonte com cota fixa, sejam `r` as vagas restantes na população, `t` os empatados no conjunto inteiro e `g` os empatados da fonte. Ao total estrito dela acrescente no mínimo `max(0, r − (t − g))` e no máximo `min(r, g)`. As 11.610 linhas usam os mesmos 43 grupos do [censo](CENSO.md#comprimento-gênero-e-fonte), com cortes globais em cada versão. O campo `morphology` do JSON registra separadamente a coincidência das mudanças nas dez estatísticas da análise de incidência.

Uma segunda implementação ordenou os escores e construiu explicitamente as seleções que atingem os 540 extremos. Confirmou as 135 correlações ou estados de ausência, as 270 tabelas e as 11.610 linhas por grupo. Os testes abaixo enumeram todas as tabelas de até seis documentos e todas as escolhas compatíveis com cada cota. A conferência dos agregados verifica cotas, margens, direções, totais e produtos de postos. Reconstituir os postos e as interseções de origem exige os arquivos por documento.

```bash
python tests/census_ranks.py
python tools/validation/census_ranks.py published reports/validation
```

Depois de [reproduzir as saídas do censo](CENSO.md#como-verificar), no mesmo ambiente e com os mesmos caminhos, execute em um diretório que ainda não tenha os dois arquivos de saída.

```bash
python "$V/census_ranks.py" calculate "$PAINEIS/ptbr.parquet" \
  "$OUT/curtos" "$OUT/contrastes" "$Z" "$OUT/short-texts.json" \
  "$OUT/census-support.json" "$OUT/tail-columns.json" "$OUT"
```
