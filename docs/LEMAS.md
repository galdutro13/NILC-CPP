# Seleção de lemas no NILC-CPP

A consulta contextual escolhe uma análise da classe atribuída à ocorrência. Se essa classe faltar, busca o primeiro lema por ordem binária da grafia em todo o inventário da palavra. Se nem a forma estiver no DELAF, cada métrica mantém a sua política de ausência. Os filtros próprios das métricas psicolinguísticas e de ambiguidade continuam independentes.

| nlpnet | DELAF |
| --- | --- |
| V, VAUX, PCP | V |
| N | N |
| NPROP | N+Pr |
| ADJ | A |
| ADV, PREP+ADV | ADV |

O índice contém o lema geral e cinco lemas por classe no mesmo registro de 64 bytes. A exportação conserva os candidatos do DELAF e marca uma escolha por forma e classe. Havendo um vencedor único nas frequências de treino, usa esse lema, desde que seja um dos candidatos do recurso consultado. Para chaves inéditas, empates e demais campos morfológicos, usa a ordem binária. Quando só o lema ausente da classe está disponível por outra análise, a consulta geral não lhe confere preferência especial.

Para repetir a regra binária do [NILC-Metrix corrigido](https://github.com/galdutro13/nilcmetrix/blob/a0d1f264e12a2d1ae668ac39283bf40702597a84/text_metrics/database.py#L217-L253), gere **uma cópia separada** dos três arquivos com `bash tools/delaf.sh DIR all binary`. No padrão `preferred`, os exportadores aplicam as [25 preferências](../tools/lemma-choices.tsv) da avaliação. Uma combinação das duas políticas é rejeitada. Reconstrua o índice após a exportação.

## Fontes, atribuição e reprodução

As preferências derivam das anotações de lemas do [Porttinari-base, Duran et al. (2023)](https://sol.sbc.org.br/index.php/stil/article/view/25443), distribuídas pelo [projeto Universal Dependencies](https://github.com/UniversalDependencies/UD_Portuguese-Porttinari/tree/36e089fdf03ee8c2b4b6f643347b675b5d0f9d3f) sob [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). A tabela reduz as anotações a escolhas de lemas em minúsculas e inclui apenas os vencedores diferentes da ordem binária. Os textos permanecem externos ao repositório.

Use `UD` para a pasta dos três arquivos CoNLL-U, `ANTERIOR` para os modelos congelados do commit 9982d77 e `PAINEL` para um diretório de trabalho vazio. O cálculo original usou o etiquetador da revisão 9320276. O código confere os hashes dos três arquivos.

```bash
python tools/validation/porttinari.py "$UD" "$NILC_CLI" "$D/models" "$PAINEL"
python tools/validation/lemma_choice.py "$UD" "$ANTERIOR" "$PAINEL"
cmp tools/lemma-choices.tsv "$PAINEL/lemma-choices.tsv"
python tests/lemmas.py
```

As divisões oficiais compartilham 587 documentos entre treino e teste, 437 entre treino e desenvolvimento e 355 entre desenvolvimento e teste. As sentenças idênticas foram identificadas em minúsculas, normalizando espaços. Conservamos as 1.683 sentenças de teste e excluímos dos conjuntos anteriores os documentos ou textos que se repetiam nos posteriores. Restaram 620 sentenças de treino em 307 documentos e 140 de desenvolvimento em 116 documentos. Somente o treino contribuiu para a tabela.

Usamos as classes UD VERB e AUX para V, PROPN para N+Pr, NOUN para N, ADJ para A e ADV para ADV. Excluímos tokens compostos com mais de uma unidade sintática na comparação lexical. Os resultados com a anotação manual isolam a escolha entre candidatos. A comparação com a etiqueta automática exige correspondência da forma de superfície em ordem. As regras de alinhamento e exclusão estão no script.

## Resultados no teste jornalístico

Entre 15.762 ocorrências elegíveis, 1.091 ficaram fora do léxico, 901 não tinham a classe solicitada e 123 não tinham o lema anotado entre as alternativas da classe. Os 436 casos ambíguos com alternativa correta disponível vieram de 264 documentos e 74 combinações de forma e classe. Em 107 casos faltou evidência de treino e a escolha recorreu à ordem binária. Não houve empate de frequência positiva nesses 436 casos.

| Regra | Acertos em 436 | Média por forma e classe | Acertos em 15.762 |
| --- | ---: | ---: | ---: |
| Primeira análise geral de 9982d77 | 64 | 22,95% | 13.408 |
| Classe manual e desempate binário | 131 | 54,03% | 13.900 |
| Classe manual e frequência de treino | 381 | 71,24% | 14.150 |

Comparada à regra binária, a frequência ganhou 260 ocorrências e perdeu 10. O ganho líquido foi de 57,34 pontos percentuais, com intervalo de 95% de 52,09 a 62,65 pontos em 5.000 reamostragens pareadas de documentos com semente 20261227. O ganho veio de verbos, com 348 acertos em 400 contra 98. Ambas acertaram 33 de 34 substantivos e nenhum dos dois adjetivos. Não houve exemplos ambíguos elegíveis de advérbios ou nomes próprios. Com as etiquetas automáticas, foram alinhados 15.707 tokens e a classe divergiu em 1.114 deles. Nos 435 ambíguos alinhados, a frequência acertou 379 e a ordem binária 130.

O ganho médio não resolve a leitura contextual de “foi” e “foram”. A escolha de “ser” errou oito e dois usos de “ir”, respectivamente. O estudo mede o efeito em material jornalístico, sem assegurar a mesma qualidade em outros gêneros. A seleção não resolve o sentido entre homógrafos com o mesmo lema.

Ambas as políticas geraram índices de 355.846.057 bytes na revisão desta mudança em macOS ARM64. A escolha ocorre na exportação. Os dois caminhos usam o mesmo número de consultas à tabela durante a análise. Os ensaios iniciais de dois pares em 32 textos foram exploratórios. A comparação de desempenho da revisão completa requer o protocolo pareado.
