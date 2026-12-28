# Controles científicos e de integração

A revisão compara três conjuntos de resultados. Cada um conserva seus próprios recursos e sua identidade.

| Conjunto | Código congelado | Recursos |
| --- | --- | --- |
| A, anterior | [NILC-CPP 9982d77](https://github.com/galdutro13/NILC-CPP/tree/9982d77cf2c366c6fd95d9073779aee178b00011) | [21 hashes de A](../reports/validation/models-A.sha256) |
| B, candidata | [NILC-CPP 22a1704](https://github.com/galdutro13/NILC-CPP/tree/22a170475348d84d36b5819f07a0b7c60b4e4b46) | [21 hashes de B](../reports/validation/models-B.sha256) |
| R, comparação | [NILC-Metrix a0d1f26](https://github.com/galdutro13/nilcmetrix/tree/a0d1f264e12a2d1ae668ac39283bf40702597a84) | Código, banco e modelos da referência corrigida |

Os manifestos registram os bytes usados nestas comparações. Os arquivos da campanha histórica em `reports/` continuam no contexto em que foram gerados. Entre A e B mudaram `brwac.tsv`, `freq.tsv`, as três tabelas DELAF, `patterns.json` e `rules.json`. Use diretórios e índices separados. A ordem de geração do TeP e a enumeração de tabelas no exportador Java podem mudar os bytes entre ambientes. Qualquer discrepância de hash exige verificação antes de comparar o desempenho.

## Doze textos oficiais

A saída publicada é comparada diretamente em cinco casas. Foram obtidas 1.824 células por versão, sendo 152 métricas por documento.

| Comparação | Iguais | Diferentes |
| --- | ---: | ---: |
| A e B | 1.438 | 386 |
| A e R | 1.488 | 336 |
| B e R | 1.577 | 247 |
| B com ordem binária nos lemas e R | 1.820 | 4 |
| B com ordem binária e menor ID nas frequências e R | 1.824 | 0 |

Os dois últimos testes isolam decisões operacionais. Na primeira intervenção, as três tabelas DELAF foram exportadas com `bash tools/delaf.sh DIRETORIO all binary`. Na segunda, as 36 chaves com contagens conflitantes receberam os valores do menor ID. A ordem binária explica 243 diferenças relativas ao padrão [escolhido para lemas](LEMAS.md). As quatro restantes vêm do ID usado em `cw_freq` e `min_cw_freq`. Os contrastes dependem dos textos. Esta decomposição vale para este painel.

A [tabela de alterações](../tests/official_changes.csv) reúne 402 pares de documento e métrica para os quais houve mudança em alguma etapa ou diferença entre as referências. Cada linha contém os valores de A, R e B. A coluna `issues` dá a sequência de intervenções no C++ que mudaram o valor naquele texto. O código `5+6` identifica o conserto conjunto. A coluna `policies` identifica a decisão que separa B de R, inclusive quando A e B coincidem. Uma célula pode sofrer mais de uma intervenção. As linhas foram reconstituídas a partir das execuções isoladas e verificadas contra a extração conjunta.

O [leitor dos controles](../tests/official.py) identifica a referência histórica ou corrigida pela impressão digital das 1.824 observações e verifica os textos e IDs. Ele reconstrói as três tabelas e exige os três hashes. A comparação da CLI usa **todos** os campos de B. Não há exceções por coluna. O arquivo `official.ref` permanece intacto.

O [controle de separadores](../reports/validation/SEPARADORES.md) acrescenta 365 entradas dirigidas às #27 e #28. Documenta a correção da classificação de U+180E, o efeito sobre as demais métricas e a verificação de sua incidência no quadro completo de amostragem.

## Execução

Com `D` apontando para a pasta de trabalho que contém `data/official.parquet`, `data/official.ref`, `state` e `models`, defina `NILC_CLI` como o caminho absoluto do executável candidato. Use o Python com NumPy e PyArrow 21.

```bash
python tests/integration.py
python tests/metrics_regression.py
python tests/lsa_regression.py
python tests/core_stability.py
ctest --test-dir "$D/build" --output-on-failure
```

O ensaio de Linux `bash tools/verify.sh` também exige o repositório R em `$S/nilc`, os arquivos da campanha conferidos por `reports/folds.txt` e o manifesto B. Para validar em outro sistema sem transportar o índice, congele uma referência em pasta nova com `python tests/portability.py DIRETORIO --freeze`. Execute `python tests/portability.py DIRETORIO` no segundo ambiente usando os mesmos modelos e os mesmos dados. O índice é criado no destino.

## Pares e projeções de LSA

A [recontagem independente no Corpus Carolina](../reports/validation/LSA.md) abrange as oito métricas de sentença, com comparação de dados de entrada, cálculo por momentos, projeção por SVD e diagnóstico de diferenças de precisão.

- **#10.** Média e desvio populacional consideram todos os pares de sentenças. Para os vetores e₁, e₁, e₂ a resposta é 1/3 e √2/3, independentemente das fronteiras de parágrafo. A enumeração escalar controla as reduções em blocos, a identidade de Gram e a interface de dispositivos. O código não cria uma tabela de todos os pares na memória.
- **#11.** Com 300 vetores anteriores a coluna inicial permanece na base. Acima desse limite ela é substituída pela média das palavras do prefixo de tamanho i−300, preservando as demais colunas. A escolha para históricos maiores reproduz a referência. Ela não estabelece um modelo teórico ideal da memória discursiva.
- **#12.** A reconstrução do vetor projetado e o cosseno mantêm precisão dupla. O corte de posto na solução direta é ε × máx(300, i) × σₘₐₓ. Os caminhos incrementais usam verificações de condicionamento e repetem cálculos perto das fronteiras de arredondamento. Os vetores anteriores à projeção mantêm a precisão do agrupamento original. Vetor nulo e falha de convergência são tratados separadamente.

Os verificadores `NILC_VERIFY_PAIRS=1`, `NILC_VERIFY_QR=1` e `NILC_VERIFY_SPAN=1` destinam-se aos controles funcionais. O último resolve os sistemas completos por DGELSD. Em textos muito extensos, a memória e o tempo da referência direta podem ser proibitivos.

### Controle analítico da #12

O ensaio [precision.py](../tools/validation/precision.py) fixa as duas colunas em s(1, 1, 0) e s(1, 1+δ, 0) e o alvo em s(1, −1, h). As demais coordenadas são zero. Os coeficientes 1+2/δ e −2/δ projetam o alvo em s(1, −1, 0). Assim, o primeiro cosseno é (2+δ)/√(2(1+(1+δ)²)) e o segundo é √(2/(2+h²)). Para dois valores, o desvio populacional é metade da diferença absoluta. A conta usa 90 dígitos decimais. As 48 geometrias combinam s = 2ᵖ, p em {−10, 0, 10}, δ = 2⁻ᵉ, e em {6, 12, 20, 23} e quatro alturas de 0 a 3.

```bash
python tools/validation/precision.py "$B_CLI" "$BM" "$W/precision-B.json"
# O programa retorna erro depois de gravar os desacordos na base anterior.
python tools/validation/precision.py "$A_CLI" "$AM" "$W/precision-A.json"
```

O teste constrói um espaço temporário com 300 dimensões. Na CLI, 48 textos × 2 métricas × 2 soluções × 2 perfis dão 384 comparações. A versão 9982d77 divergiu em 108, sendo 27 em cada configuração. A versão 22a1704 acertou as 384. A repetição com [as classes de R](../tools/validation/precision_reference.py) fixa os tokens e vetores no lugar do carregamento do léxico. As 192 verificações da média e do desvio, incluindo armazenamento nas duas precisões, coincidiram. O script é executável dentro da imagem e com a montagem da referência de [run_python.py](../tools/validation/run_python.py), como `python3 /code/validation/precision_reference.py` com `tools` montado em `/code`.

As 96 verificações da solução em dupla precisão com entradas representáveis em float32 e float64 tiveram posto 2. O maior número de condição foi 33.554.434 e o maior erro absoluto observado no segundo cosseno foi 2,23 × 10⁻¹⁶ ou menor. O diagnóstico de ortogonalidade do resíduo e de idempotência é limitado por 64 εκ, com ε da dupla precisão e κ estimado pela razão dos valores singulares. É uma verificação interna conservadora para esta família de duas colunas. Na saída publicada exigimos igualdade exata nas cinco casas.

## Fronteiras de publicação das #5 e #6

O [agregador do NILC-Metrix](https://github.com/galdutro13/nilcmetrix/blob/a0d1f264e12a2d1ae668ac39283bf40702597a84/text_metrics/metrics/guten.py#L3797-L3807) usa `min` e `max` sobre números `float` do Python e `np.std` para o desvio populacional. A [publicação](https://github.com/galdutro13/nilcmetrix/blob/a0d1f264e12a2d1ae668ac39283bf40702597a84/text_metrics/base.py#L350-L352) usa `round(x, 5)`. O tipo de `x` determina a operação. Em B congelada, os extremos seguiam a operação escalada do NumPy.

Em uma sentença com um pronome entre 320 palavras, a representação binária de 1/320 está ligeiramente acima de 0,003125. O produto em dupla precisão por 100.000 cai exatamente em 312,5. A operação escalada produz 0,00312, enquanto o arredondamento direto do `float` produz 0,00313. Em 3/320 acontece a diferença inversa, de 0,00938 para 0,00937. Com duas sentenças de 160 palavras e proporções de 1/160 e 0, o desvio populacional é 1/320 e o NumPy publica 0,00312. Os métodos diferem na aritmética de publicação. As frações, a população e a definição do desvio permanecem iguais.

O [controle de integração](../tests/metrics_regression.py) falhou nos 12 extremos das seis classes em `22a1704` e passou nas 176 verificações de cada perfil após a correção. O [teste de fronteira](../tests/rounding.cpp) percorre os 100.000 pontos médios de cinco casas no intervalo unitário, seus representantes em float32 e float64 e os vizinhos imediatos, com ambos os sinais. A referência calcula o sinal do resíduo com uma operação fundida. Foram 600.000 entradas por sinal, das quais 55.346 distinguiram os dois caminhos de arredondamento. Essa frequência em uma malha de fronteiras não estima a incidência em documentos.

```bash
python tests/metrics_regression.py 5 6
ctest --test-dir "$D/mac" -R rounding-equivalence --output-on-failure
```

O caminho rápido dos extremos é preservado quando o produto não coincide com uma meia unidade. Nessa magnitude, se o produto exato e o arredondado estivessem em lados opostos de uma meia unidade, essa meia unidade representável estaria mais perto do produto exato. Quando o produto arredondado coincide com o ponto médio, a [rotina](../src/rounding.hpp) usa o valor original para a conversão decimal. Os desvios continuam seguindo a operação escalada.

O [ensaio de ponta a ponta](../tools/validation/decimal_cases.py) contém 14 textos sintéticos e 28 colunas. A execução de R salva o tipo, os bits do valor antes do arredondamento em notação hexadecimal e o resultado de `Category._result_value`. A segunda etapa compara os resultados publicados pela CLI `core`. A saída JSON lista os desacordos e o processo termina com código 1 se houver algum.

```sh
# Em R, com os mesmos recursos, código montado e banco dos controles oficiais
python3 tools/validation/decimal_cases.py reference > limites.json
# No host, usando o arquivo produzido em R
python tools/validation/decimal_cases.py check limites.json "$B_CLI" "$BM"
```

Houve 41 divergências em nove textos na [revisão intermediária](https://github.com/galdutro13/NILC-CPP/commit/22a170475348d84d36b5819f07a0b7c60b4e4b46), todas nos 12 extremos de proporções. Na [revisão corrigida](https://github.com/galdutro13/NILC-CPP/commit/f1c08b9dd7bf8649d5d80ad5416d4909ae4a9caa), houve 392 igualdades em 392 comparações. Os ensaios de fronteira foram construídos para distinguir os dois tipos de arredondamento. Estimar a prevalência do problema requer medições em textos naturais.

## Fronteiras nas predições psicolinguísticas da #7

Nas 1.824 chamadas dos 12 controles oficiais, registramos o tipo antes de `round` em R. Das 152 colunas, 110 retornaram `float` em pelo menos um documento, 35 retornaram `numpy.float64` e sete sempre retornaram inteiros. Também ocorreram inteiros em algumas chamadas de 24 das colunas de ponto flutuante. Os oito agregados psicolinguísticos retornaram `numpy.float64` em todos os 12 documentos. Há uma conversão a `float` seguida por [`np.nan_to_num`](https://github.com/galdutro13/nilcmetrix/blob/a0d1f264e12a2d1ae668ac39283bf40702597a84/text_metrics/metrics/guten.py#L83-L96). A classe do resultado dessa última operação determina a publicação. A [correção](https://github.com/galdutro13/NILC-CPP/commit/96b2be6bb7e4dba94a945152cf5938bf66cfe719) preserva o arredondamento das 16 proporções por faixa.

Para duas observações x e y, a média é (x+y)/2 e o desvio populacional é |x−y|/2. O [ensaio dirigido](../tools/validation/score_limits.py) lê as 26.167 entradas alfabéticas entre 26.874 linhas de `psy.tsv`, limita cada escore a [1,7] e procura somas ou diferenças decimais que sejam múltiplos ímpares de 0,00001. Seleciona casos em que as duas operações de publicação diferem para a média ou o desvio em dupla precisão. Os critérios de seleção independem das saídas de ambos os motores. Cada par entra como “x e y.”, na ordem do arquivo.

```sh
python tools/validation/score_limits.py cases "$BM" > pares.jsonl
# No ambiente de R
python3 tools/validation/score_limits.py reference < pares.jsonl > valores.jsonl
# De volta ao host, antes e depois da correção
python tools/validation/score_limits.py check valores.jsonl "$B_CLI" "$BM"
```

Os SHA-256 foram `3f20b1dad57baea5f3b87b3a16abcc167c5c7170fa6cefa85858e90221416afd` e `312e7200dbcd235a123ae892c4a09722a27d1cdba5e1a19aaa3aa8f7df44f9a4` para `pares.jsonl` e `valores.jsonl`. A [versão anterior ao ajuste](https://github.com/galdutro13/NILC-CPP/commit/f1c08b9dd7bf8649d5d80ad5416d4909ae4a9caa) apresentou uma diferença de 0,00001 em cada um dos 165 textos que preservaram o par de lemas previsto, 90 acima e 75 abaixo de R. Nos demais 66 textos, a seleção de palavras e lemas afastou o caso do ponto de teste e as saídas coincidiram.

| Dimensão | Diferenças na média | Diferenças no desvio |
| --- | ---: | ---: |
| Concretude | 39 | 11 |
| Imageabilidade | 34 | 7 |
| Familiaridade | 50 | 10 |
| Idade de aquisição | 11 | 3 |

Após o ajuste, as 5.544 verificações em R concordaram com o resultado nativo, inclusive nas 16 proporções por texto. Exatamente 165 dos 33.495 campos de `core` mudaram. A nova [recontagem lexical](../tools/validation/lexical_check.py) independente no Carolina reproduziu as 60.000 observações da candidata congelada, incluindo as 9.600 médias e desvios. A frequência de divergências nos casos de fronteira não é uma estimativa para o português brasileiro.

## Reconstrução dos recursos a partir da referência corrigida

Verificamos quatro revisões com dois pacotes de modelos. B conserva os bytes usados na campanha. A nova exportação usa o código de R, o mesmo banco e os mesmos modelos auxiliares. Repetimos a [verificação](../tools/validation/reexport.py) depois de otimizar o carregamento e após o [ajuste de U+180E](../reports/validation/SEPARADORES.md). Os registros de [96b2be6](../reports/validation/reexport.json), [6aff89b](../reports/validation/reexport-6aff89b.json), [ccebc8b](../reports/validation/reexport-ccebc8b.json) e [6a15be2](../reports/validation/reexport-6a15be2.json) só diferem pelo hash do executável. As quatro revisões reproduziram os mesmos 38.610 valores e estados e recusaram os dois cruzamentos incompatíveis de modelos e índices.

Dos 21 arquivos, 19 coincidiram byte por byte. Nesse grupo estão as três tabelas DELAF, `freq.tsv`, os pesos, a configuração, os recursos sintáticos, o modelo de linguagem e os seis arquivos produzidos pelos exportadores lexical e semântico. Estes últimos vieram de uma reexportação independente já conferida. Os arquivos Java foram exportados com Temurin 21. A extração de `symboltables.sym` do arquivo MCO foi feita com `unzip -p` no host porque a imagem de Java não incluía `unzip`.

| Arquivo distinto | Evidência |
| --- | --- |
| `tep.tsv` | As 44.326 linhas coincidiram após ordenação integral, preservando multiplicidades. A consulta com `GROUP BY` não fixa a ordem física. |
| `psy.tsv` | Em 26.874 palavras, os 107.496 escores coincidiram após aplicar `min(7, max(1, x))`. B mantém valores brutos, sendo 4 abaixo de 1 e 14.280 acima de 7. O exportador com R já produz os 14.284 valores limitados. Aplicar o limite duas vezes mantém o valor. |

**Como conferir uma exportação nova sem possuir o pacote B.** Com Python 3.11 ou posterior, execute o [verificador de recursos](../tools/validation/export_check.py) depois de gerar os arquivos e antes de criar o índice. O programa exige os hashes dos 19 arquivos comuns e o de `psy.tsv` da exportação com R. Para `tep.tsv`, exige as mesmas linhas completas terminadas em LF, ordenadas por bytes apenas para calcular o hash de controle. Inserir, substituir ou remover uma ocorrência invalida a conferência. A verificação não reescreve nenhum recurso.

```bash
python3 tests/verify_export.py
python3 tools/validation/export_check.py "$D/models" "$D/state/export.sha256"
(cd "$D/models" && sha256sum -c "$D/state/export.sha256")
```

Use `shasum -a 256 -c` no macOS. O manifesto local contém o hash de cada arquivo **na ordem efetiva dos bytes**, inclusive o de `tep.tsv`. Um manifesto anterior no destino impede a publicação de outro. Os [testes](../tests/verify_export.py) verificam a preservação do manifesto anterior, variação da ordem do TeP, perda ou troca de linhas, truncamento e alterações em outros arquivos. A integração com os dados oficiais também passou com a nova exportação em `6aff89b`.

**Como conferir a reprodução exata da campanha.** Use [models-B.sha256](../reports/validation/models-B.sha256) para o pacote experimental. O controle de nova exportação recusa `psy.tsv` bruto de B. Reciprocamente, a conferência estrita de B rejeitou `psy.tsv` e `tep.tsv` da nova exportação. Os procedimentos de validação e de desempenho conservam os hashes originais de A e B.

Foram gerados dois índices. Nas duas direções, cruzar o índice de um pacote com o outro interrompeu a extração com `stale lexical index` antes de publicar o Parquet. Sempre gere um novo índice para uma exportação nova.

Em 12 textos oficiais e 53 sintéticos, os resultados reexportados coincidiram com os controles de 22a1704 em todas as **38.610 comparações**, incluindo estados não numéricos. São 65 × (145 + 152) por modo de carregamento, sem índice com uma thread e com índice local com duas. O resultado descreve estes controles. As medições de desempenho usam os arquivos originais de cada lado, com verificação exata dos manifestos.

```bash
# Executar na raiz. D contém models de B, data/official.parquet e state.
# REF e os quatro destinos em OUT são diretórios novos. Use caminhos absolutos.
D="$D" NILC_CLI="$CLI_22A1704" python tests/portability.py --freeze "$REF"
mkdir -p "$OUT"
python tools/validation/reexport.py "$CLI_96B2BE6" "$D/models" "$REEXPORTADOS" \
  "$D/data/official.parquet" "$REF" "$OUT/96b2be6"
python tools/validation/reexport.py "$CLI_6AFF89B" "$D/models" "$REEXPORTADOS" \
  "$D/data/official.parquet" "$REF" "$OUT/6aff89b"
python tools/validation/reexport.py "$CLI_CCEBC8B" "$D/models" "$REEXPORTADOS" \
  "$D/data/official.parquet" "$REF" "$OUT/ccebc8b"
python tools/validation/reexport.py "$CLI_LX" "$D/models" "$REEXPORTADOS" \
  "$D/data/official.parquet" "$REF" "$OUT/6a15be2"
```

A verificação interrompe se qualquer outro arquivo divergir, se a ordem das palavras ou o número de colunas em `psy.tsv` mudar, se surgir valor fora das duas representações aceitas ou se qualquer resultado do controle mudar. Mantenha os arquivos de índice fora dos dois diretórios de modelos.
