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
