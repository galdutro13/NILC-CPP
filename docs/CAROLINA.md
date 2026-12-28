# Avaliação emparelhada no Corpus Carolina

A população é o subconjunto inequivocamente brasileiro no [Corpus Carolina v2.0.1](https://huggingface.co/datasets/carolina-c4ai/corpus-carolina/tree/fe2fc8030f730932002d445a2f2152896f9b3bff/corpus). A unidade é um documento TEI completo. Os resultados não representam todo o português brasileiro nem a coleção inteira. A coluna de idioma é extraída de `langUsage/language/@ident` conforme o [esquema](https://huggingface.co/datasets/carolina-c4ai/corpus-carolina/blob/fe2fc8030f730932002d445a2f2152896f9b3bff/corpus/schema.rng). Dos 2.108.999 documentos, 436.992 têm exclusivamente `pt-BR`, 1.672.007 têm `pt` genérico. Não havia duplicatas de ID ou SHA-256 de conteúdo nem texto de comprimento zero no primeiro grupo.

## Reprodução local

Respeite os [créditos e as condições de cada documento](https://sites.usp.br/corpuscarolina/creditos/). Não publique os textos, identificadores ou dados por documento. Com os XML comprimidos da revisão indicada em `$CAROLINA/corpus`, use um diretório privado novo. A rotina valida os [554 objetos](../tools/validation/carolina.sha256), reconstitui o inventário e confere os hashes lógicos da população e de cada sorteio, incluindo ordem e conteúdo.

```sh
umask 077
# Ambiente usado para extrair os painéis
python -m pip install 'numpy==2.5.5' 'pyarrow==21.0.0' 'lxml==6.2.1'
python tests/carolina.py
python tests/survey.py
python tools/validation/carolina.py "$CAROLINA" "$PAINEIS" --workers 2
python tools/validation/overlap.py "$CAROLINA" "$PAINEIS" "$PAINEIS/overlap.json"
```

O corpo é a concatenação do texto interno de cada `p`, em ordem, com uma quebra de linha entre parágrafos. Os três motores recebem os mesmos bytes. O [leitor padrão](https://huggingface.co/datasets/carolina-c4ai/corpus-carolina/blob/fe2fc8030f730932002d445a2f2152896f9b3bff/corpus-carolina.py#L182-L206) usa espaços. Preservamos a divisão porque as métricas de parágrafo dependem dela. Os lotes `standard`, `large` e `extreme` separam custos em até 50.000, de 50.001 a 200.000 e acima de 200.000 caracteres Unicode. Nenhum texto é truncado. O arquivo de metadados registra ainda quantidades de parágrafos, palavras separadas por espaço em branco, arquivo e posição de origem.

A tipologia usa o código literal de `catRef[@scheme="#Source_typology"]`, sem inventar um gênero pelo conteúdo. Há 57 códigos conhecidos e uma categoria sem informação que abrange 2.274 documentos, dos quais 18 na amostra. A discussão dos [autores do corpus](https://arxiv.org/pdf/2303.16098#page=5) distingue a categoria de procedência da classificação do texto. Usamos a URL do primeiro elemento `media`. A fonte é o domínio sem `www.`, agrupando subdomínios do STF. Para GitHub, Kaggle, Linguateca e NILC mantemos até os dois primeiros segmentos da URL. São 15 origens. Um repositório de dados pode reunir mais de uma fonte editorial. Há 65 combinações de gênero e fonte. Somente notícias, resenhas de produtos, ensaios acadêmicos e o grupo sem classificação têm mais de uma origem e o número de observações pode ser insuficiente para um contraste.

## Sorteio antes de medir o efeito

O gerador é `numpy.random.default_rng` (PCG64). O piloto usa semente 20261228 e retira 36 unidades sem reposição, separando a faixa extrema em 200 mil caracteres. O painel principal usa a semente 20261227 e reserva até duas observações em cada estrato de gênero, fonte e faixa, com distribuição proporcional à capacidade restante e maiores restos, desempate pela chave do estrato. A seleção é aleatória sem reposição entre os elegíveis que não entraram no piloto. O sorteio não consulta saídas do extrator. Dos 120 estratos, 33 são censitários, totalizando 43 observações, inclusive os 23 estratos unitários.

| Faixa de comprimento | População | Amostra principal |
| --- | ---: | ---: |
| Até 213 | 145.690 | 341 |
| De 214 a 2.888 | 145.677 | 398 |
| De 2.889 a 90.896 | 141.255 | 407 |
| Acima de 90.896 | 4.370 | 54 |
| Total | 436.992 | 1.200 |

Os cortes são os tercis e o percentil 99, mantendo empates. Para o desempenho foram sorteados outros 320 textos no conjunto disponível e 40 entre 11.677 e 90.896 caracteres, todos distintos. O painel principal contém 35.086.338 caracteres. O maior documento contém 5.499.623. Os controles oficiais, Porttinari e as provas sintéticas não entram nas proporções do Carolina.

## Precisão e análise de sensibilidade

Os pesos principais de expansão são Nₕ/nₕ. A soma é 436.992 e o tamanho efetivo de Kish é 1.030,4. São pesos de calibração ao inventário completo. Condicionalmente ao piloto já retirado, a probabilidade de seleção dos restantes é nₕ/(Nₕ−pₕ), com pₕ unidades no piloto daquele estrato. O efeito máximo de retirar essas 36 unidades do denominador de uma proporção global limitada a [0,1] é 0,00824 ponto percentual. A leitura secundária dá o mesmo peso aos 57 gêneros identificados, preservando as proporções dentro de cada gênero. A categoria ausente permanece na análise principal.

O cálculo de [variância estratificada](https://online.stat.psu.edu/stat506/Lesson06) em [survey.py](../tools/validation/survey.py) usa a soma de (Nₕ/N)² (1−nₕ/Nₕ) sₕ²/nₕ com contribuição nula de censos. Os intervalos normais de 95% são aproximações para o inventário calibrado. Para incidências não apresentamos intervalos com variância empírica zero, tamanho efetivo abaixo de 30 ou menos de cinco casos ou complementos, tanto observados quanto esperados pelo tamanho efetivo. Uma amostra sem exceções não garante ausência de exceções na população. Os intervalos são pontuais e exploratórios. Não interpretamos testes múltiplos como confirmações individuais.

Para mudanças de dispersão ou mediana, mantemos o pareamento, com 2.000 réplicas de pesos e semente 20261227. Em cada estrato não censitário, com mᵢ ocorrências em nₕ−1 sorteios equiprováveis com reposição, multiplicamos o peso por 1 + √(1−nₕ/Nₕ) [nₕ mᵢ/(nₕ−1) − 1]. A soma de cada estrato é constante e a variância condicional da média reproduz a fórmula anterior. Consulte a discussão sobre [reamostragem em populações finitas](https://www150.statcan.gc.ca/n1/pub/12-001-x/2009002/article/11044-eng.pdf#page=3). Usamos percentis das diferenças emparelhadas, omitindo intervalos degenerados. Os quantis são a inversa à esquerda da distribuição empírica ponderada. O desvio da distribuição usa a média ponderada dos quadrados centrados. Os postos são as massas abaixo do valor mais metade do peso dos empates. A diferença relativa divide a mudança pelo módulo da base quando esta é diferente de zero. Identificamos bases de módulo inferior a 0,001.

A análise de [possíveis versões repetidas](../tools/validation/overlap.py) confronta textos após normalizar caixa, espaços e NFC, títulos e autoria disponíveis e conjuntos de sequências contíguas de cinco palavras. Para textos com pelo menos 30 palavras, a triagem usa Jaccard ≥ 0,8 e confirma candidatos com as sequências originais. Nenhum dos 1.596 textos coincidiu após normalização ou atingiu esse limiar com outro. Tampouco se repetiu a combinação não vazia de autor e título. Na amostra principal havia títulos em 853 casos e ambos os campos em apenas 32. Os 247 pares de títulos coincidentes não provam identidade de obra. A sensibilidade por título é um cenário de agrupamento extremo. Traduções, edições, trechos ou reescritas podem escapar a esses testes.

As [famílias](../tools/validation/families.json) são os `table_name` do conjunto `no_palavras_metrics` do [NILC-Metrix a0d1f26](https://github.com/galdutro13/nilcmetrix/blob/a0d1f264e12a2d1ae668ac39283bf40702597a84/text_metrics/__init__.py#L187-L211), restringindo aos 152 nomes do perfil completo. A categoria GUTEN é heterogênea e contém 76 métricas. As prevalências de famílias são uniões de documentos e não se somam.

## Extração, controles e rastreabilidade

A versão A é [9982d77](https://github.com/galdutro13/NILC-CPP/commit/9982d77cf2c366c6fd95d9073779aee178b00011). A versão B é [22a1704](https://github.com/galdutro13/NILC-CPP/commit/22a170475348d84d36b5819f07a0b7c60b4e4b46). A referência R é [a0d1f26](https://github.com/galdutro13/nilcmetrix/commit/a0d1f264e12a2d1ae668ac39283bf40702597a84). Use os bancos de modelos [A](../reports/validation/models-A.sha256) e [B](../reports/validation/models-B.sha256) em diretórios separados, `AM` e `BM`. Os 21 arquivos de cada diretório são conferidos antes e depois da coleta. A mudança de sete recursos acompanha a mudança do programa. As execuções de diagnóstico isolam a regra de desempate de lema, o registro de frequência e o filtro adnominal. Não alteram os diretórios originais.

Use Bash e caminhos absolutos. Defina `W` como um espaço de trabalho privado novo. `PAINEIS` é a saída do sorteio acima, `KENLM` a árvore local de KenLM 0.3.0, `R` um checkout limpo da referência, `NILC_DB` o nome de um contêiner PostgreSQL dedicado e `REDE` a rede Docker interna com o banco acessível por `pgs_cohmetrix`. Usamos PostgreSQL 17.11 e `pg_restore --no-owner --no-acl` com o dump `env/cohmetrix_pt_br`, usuário e base `cohmetrix`. O hash do dump não atesta o estado de uma base já alterada. Restaure em uma base nova e confira os controles oficiais antes de iniciar.

```bash
set -euo pipefail
umask 077
export NILC_DB OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p "$W/analysis"
ln -s "$PAINEIS" "$W/data"
ln -s "$PAINEIS/overlap.json" "$W/analysis/overlap.json"
V=tools/validation
python tests/study.py
# Requer o histórico da branch e as dependências da compilação macOS.
python "$V/snapshots.py" "$W/bin" --check-only
python "$V/snapshots.py" "$W/bin" --kenlm "$KENLM"
python "$V/collect.py" "$W" A "$W/bin/9982d77" "$AM"
python "$V/collect.py" "$W" B "$W/bin/22a1704" "$BM"

# Desempate binário de lema em lugar das preferências aprovadas.
mkdir "$W/binary" "$W/counters"
bash tools/delaf.sh "$W/binary" all binary
for item in "$BM"/*; do
  if [[ ! -e "$W/binary/$(basename "$item")" ]]; then
    ln -s "$item" "$W/binary/"
  fi
done
# Menor id de frequência, mantendo a alternativa de lema.
for item in "$W/binary"/*; do
  if [[ $(basename "$item") != freq.tsv ]]; then
    ln -s "$item" "$W/counters/"
  fi
done
docker exec "$NILC_DB" psql -Xq -v ON_ERROR_STOP=1 -U cohmetrix -At -F $'\t' \
  -c 'SELECT DISTINCT ON (word COLLATE "C") word,freq FROM frequencies ORDER BY word COLLATE "C",id ASC' \
  > "$W/counters/freq.tsv"
for mode in binary counters; do
  python "$V/collect.py" "$W" "$mode" "$W/bin/22a1704" "$W/$mode"
done
python "$V/boundaries.py" --old "$W/bin/markup-A" --new "$W/bin/markup-B" \
  --data "$W/data" --models "$BM" --trace "$W/analysis/counters" \
  --output "$W/analysis/boundaries"
python "$V/language.py" --trace "$W/analysis/counters" --results "$W/results" \
  --models "$BM" --binary "$W/counters" --output "$W/analysis/language"
python tests/lexical_check.py
python "$V/lexical_check.py" "$W" "$BM" "$W/analysis/lexical"
python "$V/cohesion.py" "$W" "$BM" "$W/analysis/cohesion.json"
python "$V/replay.py" "$W" "$W/bin" "$AM" "$BM"
python "$V/trajectory.py" "$W" "$W/analysis/trajectory"
```

A reprodução usa a [sequência de revisões](../tools/validation/stages.json) e monta os modelos correspondentes de cada etapa. A partir da #31, confirma a estabilidade das sete colunas de sintaxe até B e acompanha as outras 145 nas etapas posteriores. A seleção é verificada por ID, ordem, conteúdo e dimensões. A [recontagem de pontuação](../tools/validation/boundaries.py) usa o texto limpo e o número de tokens. As demais [recontagens](../tools/validation/language.py) usam as etiquetas congeladas e os dois conjuntos de recursos. As versões isoladas de #25 e #26 aplicam apenas a substituição de `markup.hpp` ou `engine.cpp` a A. Basta executar ambas onde muda a limpeza. Nos demais documentos, #25 isolada mantém a entrada e #26 isolada recebe o mesmo texto da aplicação conjunta.

### Recontagem lexical

[lexical_check.py](../tools/validation/lexical_check.py) lê formas e etiquetas fixadas, verifica os arquivos contra as impressões digitais de B e calcula 50 colunas sem consultar o índice binário do C++. Reconstrói as preferências por forma e classe a partir dos lemas disponíveis e das [25 decisões do treino](../tools/lemma-choices.tsv). Confere todas as marcas de escolha dos TSV, inclusive as alternativas descartadas. Para LIWC, procura a palavra e seus prefixos em conjuntos separados por polaridade, verificando cada letra do sufixo. Para as conjunções, enumera as janelas de cada extensão. Mantém separados os dois denominadores da ambiguidade e refaz a distribuição psicolinguística com histogramas.

Nos 1.200 documentos, as 60.000 comparações com B foram exatas. O [resumo](../reports/validation/lexical.json) dá contagens amostrais sem ponderação. Das 5.530.123 palavras, 28.854 ativam uma preferência contextual, em 790 documentos. A análise do TeP admite 3.387.672 observações nas classes gramaticais, das quais 2.021.740 têm pelo menos um sentido para a média agregada. Houve 328.824 previsões fora da escala em 9.319.272 observações, contando quatro dimensões por ocorrência coberta. Os limites foram aplicados antes de todos os cálculos. O arquivo local `tokens.csv` identifica documentos e fica fora da publicação.

Esta verificação controla a aritmética e as regras lexicais. Compartilha os recursos originais e as etiquetas do programa. A qualidade da anotação automática e a cobertura de cada dicionário requerem evidência independente. Uma palavra que admite um lema favorecido pode manter o mesmo escore de uma métrica, por exemplo se os dois lemas estiverem fora do léxico consultado.

### Sobreposição

A [segunda recontagem](../tools/validation/cohesion.py) dispensa a enumeração quadrática de pares de palavras. Para uma forma com frequência total `f` e frequências `fᵢ` por sentença, o número de pares iguais entre sentenças distintas é `f(f−1)/2 − Σᵢ fᵢ(fᵢ−1)/2`. Em sentenças vizinhas é `Σᵢ fᵢ fᵢ₊₁`. Somamos as contribuições das formas e dividimos pelo número de pares de sentenças, incluindo as que não têm palavras elegíveis. A multiplicidade importa. Duas ocorrências de um termo em cada uma de duas sentenças fornecem quatro combinações.

Nos 1.200 textos, a contagem coincidiu com B para as cinco métricas de sobreposição de argumentos, lemas e palavras de conteúdo. A recontagem com desempate binário também coincidiu nas duas colunas de lemas com o controle alternativo. São [8.400 verificações](../reports/validation/cohesion.json) na [mesma unidade da referência](https://github.com/galdutro13/nilcmetrix/blob/a0d1f264e12a2d1ae668ac39283bf40702597a84/text_metrics/metrics/coref.py#L40-L108). Preservamos as lacunas das chamadas originais a R, mesmo quando a identidade combinatória permite verificar o resultado em separado.

## Referência e análise

O [executor de referência](../tools/validation/run_python.py) monta o código sem permissão de escrita, usa a imagem fixada por digest e preserva o arredondamento da referência. O conjunto padrão cobre 152 métricas. Há também grupos `core`, `linear`, `syntax`, `dep`, `overlap`, `all`, `given` e `span` para recuperar resultados parciais. Aqui `all` designa somente as duas medidas de similaridade entre todos os pares. O nome `linear` identifica um conjunto de 137 colunas de menor custo, sem garantia assintótica. Uma opção de reprodução conservadora usa um processo por documento. A campanha inicial aproveitou lotes para documentos menores e conferiu a execução por métrica contra os textos oficiais. A cobertura pode depender de tempo, memória e escalonamento. Registre todas as tentativas.

```bash
python "$V/run_python.py" "$W" --reference "$R" --network "$REDE" \
  --run "$W/full" --group full --timeout 3600
# Somente posições que continuam sem resposta numérica.
python "$V/run_python.py" "$W" --reference "$R" --network "$REDE" \
  --prior "$W/full" --run "$W/retry" --group linear --timeout 3600
python "$V/run_python.py" "$W" --reference "$R" --network "$REDE" \
  --prior "$W/full" "$W/retry" --run "$W/lx" --group syntax --lazy --timeout 3600
python "$V/run_python.py" "$W" --prior "$W/full" "$W/retry" "$W/lx" --merge

python "$V/matrix.py" "$W" "$W/analysis/matrix"
python "$V/impact.py" "$W" "$W/analysis/matrix" "$W/analysis/impact"
python "$V/strata.py" "$W/data" "$W/analysis/matrix" "$W/analysis/strata"
python "$V/availability.py" "$W/data" "$W/analysis/matrix" "$W/analysis/availability"
python "$V/rank_changes.py" "$W/data" "$W/analysis/matrix" \
  "$W/analysis/availability/ordering.csv"
python "$V/reference_effects.py" "$W/data" "$W/analysis/matrix" \
  "$W/analysis/availability/transitions.csv" \
  --domains "$W/analysis/availability/reference-groups.csv"
python "$V/attribution.py" "$W/data" "$W/analysis/matrix" \
  "$W/analysis/trajectory" "$W/analysis/attribution"
python "$V/group_means.py" "$W/data" "$W/analysis/matrix" \
  "$W/analysis/trajectory" "$W/analysis/contrastes"
python "$V/tables.py" "$W/analysis/matrix" "$W/analysis/impact" \
  "$W/analysis/strata" "$W/analysis/availability" "$W/tabelas" \
  --attribution "$W/analysis/attribution"
```

`--begin` e `--end` delimitam um intervalo de índices de base zero, com o final exclusivo. Uma nova passagem pode ter vários diretórios anteriores. A junção rejeita valores numéricos repetidos que discordem. Não preenche lacunas com resultados de B ou com zeros. Registra separadamente exceções, chamadas interrompidas, métricas não alcançadas e métricas não tentadas. Um resultado posterior válido pode substituir uma falha, que permanece no histórico. A confirmação de equivalência exige valores publicados idênticos, sem novo arredondamento. Mesmo com uma diferença metodológica prevista, exige-se um controle específico que recupere R naquela célula. A matriz mantém as divergências brutas visíveis.

`--lazy` deixa o próprio NILC-Metrix carregar os recursos exigidos por cada grupo. A execução padrão também carrega LSA, etiquetador e léxicos de frequência antes da primeira chamada. A execução sob demanda pode reduzir a disputa de memória com os analisadores Java. Os modelos, o binário Java, o documento e as funções das métricas permanecem iguais. Os dois modos reproduziram as 84 observações sintáticas dos 12 textos oficiais. No painel principal, uma tentativa isolada recuperou as seis observações de um documento que havia falhado duas vezes com pré-carga. A associação observada não determina a causa de cada falha.

O arquivo privado `cells.parquet` tem uma linha por documento e métrica, com os valores A, B, R, o controle, os estados, as diferenças e a classificação. `history.parquet` preserva os passos intermediários. `issues.csv` mede a incidência na ordem de aplicação dos commits. Uma célula pode sofrer vários efeitos ou voltar ao valor inicial. `transitions.csv` separa a magnitude condicional entre células numéricas alteradas na etapa. `order.csv` compara a ordem principal com a inversa nos pares #25/#26, #27/#28 e #5/#6. A ordem principal segue a numeração dentro de cada par. O efeito conjunto compara os dois extremos. Essas incidências podem se sobrepor e não são somáveis.

Os limites de [disponibilidade](../tools/validation/availability.py) respondem a duas perguntas. Por documento, basta uma discrepância numérica para detectar mudança. Somente uma linha completamente comparável e sem diferenças conta como acordo completo. As demais ficam indeterminadas. A proporção máxima de documentos divergentes inclui todos os indeterminados e a mínima inclui apenas os já divergentes. Por célula, o denominador é o total de valores numéricos válidos do lado nativo, excluindo resultados parciais e falhas. Para a concordância, o limite inferior conta como divergentes todos os casos sem resposta numérica de R e o superior conta esses mesmos casos como concordantes. São extremos de sensibilidade, sem imputação na matriz. Não são intervalos de confiança. A coluna `CONTROL` simula as opções de R e fica separada do resultado que o usuário recebe em B.

### Conferência dos agregados

O [montador das tabelas](../tools/validation/tables.py) exige um diretório novo, confere a identidade da matriz e dos arquivos de impacto e cruza os denominadores das contagens, distribuições e ordens. Usa a comparação com 2.000 réplicas. O nível superior separa o efeito entre versões nativas. Em `python/` ficam os pares com R, as lacunas e os limites de concordância. Sem `--attribution` é possível conferir os agregados antes de terminar a reprodução das revisões. Com essa opção, a pasta `issues/` também contém a decomposição. As verificações de reprocessamento da LSA têm [procedimento próprio](../reports/validation/LSA.md).

Uma transição representa uma mudança de valor publicado ao introduzir uma etapa. Um documento pode ter várias transições por métrica. A decomposição compara o resultado imediatamente antes e depois de cada mudança e confere as duas extremidades da trajetória. `exclusive_final` conta transições que foram a única mudança daquela célula. `shared_final` conta transições em células que terminaram diferentes após mais de uma mudança. `cancelled` registra as que terminaram com o valor de A. Somar transições de etapas diferentes pode contar a mesma célula várias vezes. `paths.csv` conta cada célula movimentada uma vez.

Em `issue-domains.csv`, a incidência de uma etapa é a fração ponderada de documentos com pelo menos uma transição nela, inclusive quando outra etapa anula a mudança. A unidade de amostragem é o documento. `issue-contrasts.csv` padroniza a incidência nos estratos comuns aos dois grupos e calcula a diferença do segundo menos o primeiro. A variância combina os erros das duas proporções estimadas em estratos disjuntos. Suprimimos o intervalo quando o desenho não oferece suporte em qualquer dos lados. Os contrastes são exploratórios, sem correção para múltiplos testes.

### Ordem entre documentos

O arquivo `ordering.csv` contém uma linha por métrica e comparação. Em `universe=AB`, usamos os documentos com número válido nas duas revisões nativas. Essa parcela compõe [ordering-ab.csv](../reports/validation/carolina/ordering-ab.csv). Em `universe=ABR`, restringimos as comparações AB, AR e BR à mesma base observada nos três sistemas. A letra inicial de `pair` é a origem, a final é o destino. `n_pairs` conta pares de documentos e `coverage` mede sua cobertura ponderada. Os campos `steady`, `reversed`, `split`, `joined` e `tied` dão frações nos pares elegíveis. As respectivas colunas `n_` contêm as contagens amostrais. `reversed_if_strict` usa apenas os pares estritamente ordenados nas duas versões e fica vazio quando esse conjunto é vazio.

### Ganhos e perdas de concordância com o Python

[reference_effects.py](../tools/validation/reference_effects.py) compara A e B com R no **mesmo conjunto de células válidas nas três versões**. `both` conta as duas versões iguais a R, `gain` as concordâncias recuperadas em B e `loss` as perdidas em B. Nas demais posições, nenhuma das duas coincidia com R. `neither_same` mantém o mesmo número em A e B e `neither_changed` registra dois resultados diferentes. As cinco contagens particionam `paired`. Uma perda de concordância com R não prova perda de validade linguística.

A definição de cada grupo independe das respostas de R. `inside` inclui as 40 colunas potencialmente ligadas às escolhas de frequência, lema e demonstrativos de [panel.py](../tools/validation/panel.py). `outside` contém as demais. `any_step`, `no_step` e `step_*` descrevem mudanças efetivamente observadas nas execuções alternativas, antes de consultar R. O grupo `step_15+19` impede contar duas vezes uma ocorrência com as duas causas. Os grupos por coluna e por mecanismo são leituras alternativas da mesma matriz. `control_effect` conta as diferenças entre o resultado de produção e o controle com as escolhas do Python mesmo onde R ficou indisponível. Não entra como acerto da referência nesses casos.

Os intervalos de `ar`, `br` e `net` são os percentis 2,5 e 97,5 de 2.000 réplicas pareadas do desenho amostral, semente 20261227, mantendo as frações de amostragem de cada estrato. A razão ponderada é recalculada sobre os pares disponíveis em cada réplica. `net` é a diferença de concordância B menos A. Omitimos os intervalos para subconjuntos definidos por alterações de valor, réplicas constantes ou denominadores que se anulam. A incerteza por indisponibilidade é reportada em `limits.csv`, separada da incerteza amostral.

Em `reference-groups.csv`, repetimos o cálculo nos grupos de gênero, fonte, faixa e combinações com ao menos cinco documentos. As três taxas `ar`, `br` e `net` usam todas as células triplamente válidas, ponderadas por documento. As correspondentes colunas `complete_*` restringem a comparação aos documentos com todas as métricas do perfil válidas nas três versões. Suprimimos taxas com menos de cinco documentos contribuintes. `cell_coverage` é a proporção ponderada de células comparáveis no grupo e `p_complete` a de documentos integralmente válidos. Um documento com respostas parciais pode entrar só no primeiro conjunto. Não reatribuímos os pesos de grupos sem cobertura.

### Reexecução após os ajustes numéricos, as otimizações e as mudanças de segmentação

Os arquivos principais de B permanecem os de `22a1704`. As mudanças de [arredondamento nas #5, #6](CONTROLES.md#fronteiras-de-publicação-das-5-e-6) e [#7](CONTROLES.md#fronteiras-nas-predições-psicolinguísticas-da-7) exigiram uma nova execução dos dois perfis sobre os mesmos 1.200 documentos. Em cada revisão, os 174.000 valores em `core` e 182.400 em `full` conservaram o resultado e o estado de cada célula. Os 3.600 campos `lx_max_tokens`, `lx_omitted` e `lx_trees` e os diagnósticos de falha também coincidiram. Todos os seis arquivos Parquet de cada repetição foram idênticos aos respectivos originais, inclusive os arquivos de textos extremos.

| Revisão | Mudança de cálculo desde a conferência anterior | Resultados do Carolina em desacordo | Registro |
| --- | --- | ---: | --- |
| [f1c08b9](https://github.com/galdutro13/NILC-CPP/commit/f1c08b9dd7bf8649d5d80ad5416d4909ae4a9caa) | Tipo numérico usado para publicar as estatísticas morfossintáticas | 0 / 356.400 | [Conferência por arquivo](../reports/validation/revalidate-f1c08b9.json) |
| [96b2be6](https://github.com/galdutro13/NILC-CPP/commit/96b2be6bb7e4dba94a945152cf5938bf66cfe719) | Publicação das médias e desvios psicolinguísticos | 0 / 356.400 | [Conferência por arquivo](../reports/validation/revalidate-96b2be6.json) |
| [6aff89b](https://github.com/galdutro13/NILC-CPP/commit/6aff89b1a5511c6986b7dd728c353f0b1b250914) | [Momentos dos pares](../reports/validation/MOMENTOS.md), mapeamento do KenLM e [carga do índice](../reports/validation/INDICE.md) | 0 / 356.400 | [Conferência por arquivo](../reports/validation/revalidate-6aff89b.json) |
| [ccebc8b](https://github.com/galdutro13/NILC-CPP/commit/ccebc8bde6175b71f1147f861be804eab9db1765) | [Classificação de U+180E](../reports/validation/SEPARADORES.md) | 0 / 356.400 | [Conferência por arquivo](../reports/validation/revalidate-ccebc8b.json) |
| [6a15be2](https://github.com/galdutro13/NILC-CPP/commit/6a15be29ca78c7ed45408cf3d10ab47f9cb7164a) | [Separação adicional na entrada do LX](../reports/validation/LX.md) | 0 / 356.400 | [Conferência por arquivo](../reports/validation/revalidate-6a15be2.json) |

Por isso, as tabelas de impacto referentes a B também descrevem os resultados de `6aff89b`, `ccebc8b` e `6a15be2` neste painel. A [API indexada de 6a15be2](../reports/validation/api-sample-6a15be2.json) processou os textos em ordem inversa e publicou os mesmos valores e estados nos dois perfis. Há diferenças reproduzidas nos controles dirigidos das fronteiras de arredondamento, de U+180E e de entrada do LX. A identidade de arquivos depende também do ambiente de gravação. O [verificador](../tools/validation/revalidate.py) compara esquema, ordem, IDs, valores e estados mesmo se a codificação física do Parquet variar.

```bash
# Um executável por revisão e um diretório novo para cada conferência.
python "$V/revalidate.py" "$W" "$CLI_F1C08B9" "$BM" "$W/analysis/revalidate-f1c08b9" \
  "$(git rev-parse f1c08b9)"
python "$V/revalidate.py" "$W" "$CLI_96B2BE6" "$BM" "$W/analysis/revalidate-96b2be6" \
  "$(git rev-parse 96b2be6)"
python "$V/revalidate.py" "$W" "$CLI_6AFF89B" "$BM" "$W/analysis/revalidate-6aff89b" \
  "$(git rev-parse 6aff89b)"
python "$V/revalidate.py" "$W" "$CLI_CCEBC8B" "$BM" "$W/analysis/revalidate-ccebc8b" \
  "$(git rev-parse ccebc8b)"
python "$V/revalidate.py" "$W" "$CLI_LX" "$BM" "$W/analysis/revalidate-6a15be2" \
  "$(git rev-parse 6a15be2)"
```

### Percurso de uma célula

Em [`sequences.csv`](../reports/validation/carolina/issues/sequences.csv), `15>3>4` indica que a célula teve mudanças observadas nas etapas #15, #3 e #4, nessa ordem e somente nessas etapas. `changed` compara os extremos A e B. `cells` conta documentos da amostra e `proportion` estima a fração correspondente na população, usando o conjunto dos documentos como denominador de cada métrica. Sequências diferentes para a mesma métrica são mutuamente exclusivas. A [análise por issue](../reports/validation/ATRIBUICAO.md) explica como as transições se relacionam com a estimativa global.

## Conferir as colunas associadas a cada issue

É possível reconstruir as contagens finais por issue usando apenas as tabelas agregadas da mesma campanha. `T` aponta para a pasta das tabelas, com `python/agreement.csv` e `issues/{issues,transitions}.csv`. Use um caminho de saída novo.

```bash
python tools/validation/issue_scopes.py "$T" "$W/analysis/issue-scopes.csv"
```

As colunas de interesse seguem a lista de dependências da [trajetória](../tools/validation/trajectory.py). A #5 restringe a comparação às três estatísticas de densidade, um subconjunto das 18 da #6. A #14 inclui as duas frequências afetáveis pela escolha de ID no Python, mesmo que a implementação em C++ deva preservar a saída anterior. As #25 e #26 precedem todo o processamento e por isso abrangem o perfil inteiro. As #32 e #33 tratam da infraestrutura e ficam fora desta contagem.

- `documents`, `p_mean`, `columns_changed` e `events` referem-se à mudança imediatamente observável na etapa, na ordem de integração. Uma coluna pode ser relevante sem registrar mudança na amostra.
- `metrics` e `n_columns` definem o conjunto de interesse. `all_valid` conta células numéricas comuns a A, B e R. `not_triple` conta as demais. `all_valid_ar_equal` e `all_valid_br_equal` são os acertos das versões inicial e final diante de R nessa mesma base. `weighted_ar` e `weighted_br` usam os pesos amostrais.
- `policy_*` separa discordâncias finais explicadas por decisões aprovadas, inclusive a combinação de #15 e #19. `control_equal` verifica se aplicar as escolhas de R no controle do C++ reproduz o Python. `br_unexplained` precisa ser zero para concluir a verificação.

Várias issues compartilham métricas. Não some as linhas. A mudança total de concordância pode envolver outras etapas e não estima o efeito causal de uma correção isolada.

## Direção das diferenças entre grupos

`group_means.py` usa exatamente os mesmos grupos padronizados de `strata.py`. Exige valores válidos nas três versões dentro de todo o suporte comum e a trajetória verificada de cada intervenção. Uma ausência dentro do suporte impede o cálculo. Não há exclusão automática de casos. Os dois arquivos produzidos em `analysis/contrastes` podem ser comparados por `cmp` com [as 760 comparações](../reports/validation/carolina/group-means.csv) e [as contribuições](../reports/validation/carolina/group-contributions.csv). A [interpretação](../reports/validation/CONTRASTES.md) separa o sinal observado das limitações de inferência.

## Conferência pela API em ordem inversa

Repetimos o ensaio nas revisões [96b2be6](../reports/validation/api-sample.json), [6aff89b](../reports/validation/api-sample-6aff89b.json), [ccebc8b](../reports/validation/api-sample-ccebc8b.json) e [6a15be2](../reports/validation/api-sample-6a15be2.json). Em cada uma, a API coincidiu com a CLI nos 356.400 resultados dos dois perfis. As verificações das 174.000 posições compartilhadas entre os perfis também passaram.

Compile `bench-api` para a candidata segundo o [protocolo pareado](BENCHMARK_CORRECOES.md). Use o índice da própria candidata e a pasta da execução que guarda os três painéis da CLI. Os arquivos de saída têm textos ou dados por documento e devem ficar no espaço privado.

```bash
python tests/study.py
python tools/validation/api_sample.py "$W" "$P/build-B/bench-api" "$BM" "$P/B.idx" \
  "$W/analysis/api-inversa"
```

O [programa](../tools/validation/api_sample.py) compara cada perfil em uma chamada da matriz densa com um lote de 1.200 documentos na ordem inversa de `main.parquet`. O lote inclui comprimentos variados. Usa uma thread em `core` e duas em `full`. A unidade de comparação continua sendo o mesmo ID, texto e métrica. O programa associa os IDs pela posição dos textos entregues à biblioteca. Confere a ordem das colunas devolvidas pela API e compara cada linha com a do ID correspondente na CLI. O `verified.json` só é gravado se coincidirem as saídas dos dois perfis com seus controles e as 145 colunas comuns entre si.

Nesta amostra só as falhas de análise sintática causaram resultados ausentes em B. Para cada nulo no Parquet da CLI, a representação binária do NaN correspondente na API deve indicar `syntax_error`. Uma indicação de erro de consulta ou de ausência estatística na mesma posição é rejeitada, ainda que o mapa de nulos seja idêntico. Esse critério é específico do sorteio. A [suíte da API](../tests/api.cpp) também exercita textos sem observações elegíveis e as saídas nomeadas. Não use os tempos deste teste funcional como estimativas de desempenho.

## Sobreposição com entradas do próprio NILC-Metrix

A [contagem adicional](../tools/validation/reference_overlap.py) consulta `ArgumentOverlap.get_sentences` e `StemOverlap.get_sentences` diretamente na imagem de R. Para cada palavra em minúsculas, soma a frequência observada antes da sentença, ou somente na sentença anterior para a medida adjacente. Só depois de consultar todas as palavras incorpora a sentença atual ao histórico. Assim preserva a multiplicidade e exclui pares internos. Os divisores são `n(n−1)/2` e `n−1`. Para `n < 2` ambas as medidas valem zero.

O procedimento não chama `value_for_text` e não fornece respostas ao registro de execuções diretas do Python. Ele também não usa as etiquetas do C++. A [conferência](../tools/validation/overlap_check.py) exige os mesmos textos, IDs, quantidades de sentenças e a mesma saída de cinco casas do controle com a política de lemas de R. Verifica as respostas diretas disponíveis em separado. Use o banco de R, a rede `REDE` do estudo e diretórios absolutos.

```bash
set -euo pipefail
umask 077
V="$PWD/tools/validation"
image=$(PYTHONPATH="$V" python - "$R" <<'PY'
import sys
from pathlib import Path
from run_python import verify
print(verify(Path(sys.argv[1]))["image"])
PY
)
out="$W/analysis/overlap-reference"
mkdir "$out"
for panel in main-standard main-large main-extreme; do
  python - "$W/data/$panel.parquet" <<'PY' |
import json, sys
import pyarrow.parquet as pq
rows = pq.read_table(sys.argv[1]).to_pylist()
for r in sorted(rows, key=lambda x: len(x["text"])):
    print(json.dumps([r["document_id"], r["text"]], ensure_ascii=False))
PY
  docker run -i --rm --platform linux/amd64 --network "$REDE" \
    --memory=1800m --memory-swap=1800m -e OPENBLAS_NUM_THREADS=1 \
    -e OMP_NUM_THREADS=1 -e PYTHONHASHSEED=42 -e PYTHONWARNINGS=ignore \
    -e PYTHONPATH=/opt/text_metrics -e PYTHONDONTWRITEBYTECODE=1 \
    -v "$R/text_metrics:/opt/text_metrics/text_metrics:ro" \
    -v "$V:/verify:ro" --entrypoint python3 "$image" \
    /verify/reference_overlap.py > "$out/$panel.jsonl"
done
python "$V/overlap_check.py" "$W/data" "$W/analysis/matrix" \
  "$out/results.json" "$out"/main-*.jsonl
```

Cada painel pode usar um limite de memória diferente e um processo isolado. Os arquivos `main-*.jsonl` contêm dados por documento e são privados. No agregado, `matches` e `denominator` são somas de contagens brutas. Dividi-las entre si daria uma média por par, diferente da estimativa por documento. O campo `word_pairs` conta as comparações entre palavras que seriam feitas por enumeração nas colunas globais. O total de respostas diretas depende de quais execuções conseguiram terminar.

Na [recontagem com listas extraídas de R](../reports/validation/reference-overlap.json), todos os 4.800 resultados coincidiram com o controle que usa os mesmos critérios de lema. As duas medidas de argumentos também coincidiram com a configuração padrão de B em todos os textos. Nas medidas de radicais, o padrão de B coincidiu com a recontagem de R em 541 documentos para todos os pares e em 718 para os adjacentes. A política de lemas da #15 afeta justamente essas duas medidas. Tanto a contagem sobre as entradas de B quanto a que usa as entradas de R foram verificadas com suas respectivas escolhas.

Na rodada anterior aos benchmarks, as 4.795 respostas diretas disponíveis de R coincidiram com a contagem. Nas outras cinco posições houve verificação independente, sem resposta direta nessa rodada. A enumeração dos pares globais demandaria 171.174.100.315 comparações entre palavras para argumentos e 283.043.573.473 para radicais em toda a amostra. O [teste de enumeração](../tests/study.py) verifica o algoritmo em 256 sequências de quatro sentenças com repetições, mudança de caixa, acentos e sentenças vazias.

A [recontagem atualizada](../reports/validation/reference-overlap-recheck.json) registra 4.798 respostas diretas de R em 4.800. Todas as respostas disponíveis concordaram com o cálculo independente sobre as mesmas entradas. A comparação direta continua sem resposta em 2 posições.

Na entrada de 135.544 sentenças, fizemos duas consultas isoladas ao Python com limite de 38.126 segundos de relógio por processo. Cada janela inclui 11.338 segundos de suspensão para as medições de desempenho do C++. O tempo restante inclui a inicialização, a execução e a concorrência por recursos. Ele não mede o tempo de CPU de cada função.

| Métrica | C++ corrigido | C++ com as regras de R | Consulta direta a R |
| --- | ---: | ---: | ---: |
| `arg_ovl` | 0,04000 | 0,04000 | limite de tempo |
| `stem_ovl` | 0,04870 | 0,04759 | limite de tempo |

A [recontagem independente](../reports/validation/reference-overlap-recheck.json) usa listas de cada implementação e permite separar o efeito da escolha dos lemas. A falta de uma resposta direta permanece fora da contagem de concordância.
