# Registro de decisões

## Referência e escopo

A implementação original local em S/nilc, revisão 5416e430747530e0054a45259329a306d37c8b69, roda com o código montado somente para leitura sobre a imagem fixada em tools/env.sh. O banco temporário é restaurado a partir do dump da PoC. As versões das imagens são identificadas por digest. A interface de validação usa o perfil no_palavras_metrics. Os 48 campos que exigem PALAVRAS ficam fora das 152 métricas locais. A saída de produção é um Parquet por partição e o identificador original é preservado.

Os perfis full e core contêm, respectivamente, 152 e 145 colunas. A única diferença consiste nas seis métricas de constituintes e na distância de dependência. As chamadas isoladas à referência são úteis para diagnóstico no perfil core. O teste principal do full usa values_for_text(...).as_flat_dict(). Ausência de valor, exceção, zero e NaN são registrados separadamente. O teste usa igualdade de valor após a regra da referência de cinco casas, sem tolerância absoluta adicional. Em extremos de vetores vazios, a chamada isolada produz ValueError para algumas métricas e a coluna Parquet correspondente fica nula. A exceção do perfil inteiro elimina a comparabilidade daquele documento e aparece em coluna própria.

## Execução nativa

* Processar lotes Arrow com agendamento dinâmico OpenMP por documento. Compartilhar pesos e dicionários imutáveis entre threads. Conservar a ordem nos índices de saída. A carga inicial de modelos deve ser medida separadamente do regime estacionário.
* Reproduzir limpeza, Punkt, tokenização e inferência NLPNet. A matriz de pesos transposta permite SIMD sobre as 100 unidades sem reordenar o somatório de cada unidade. O CUDA experimental distribui os trabalhadores entre dispositivos explícitos, mantém pesos e buffers por thread e usa uma fila de execução por trabalhador. O Viterbi permanece em CPU.
* Usar somas compatíveis com o tipo original. O arredondamento de float Python usa conversão decimal. As saídas NumPy pertinentes usam arredondamento ao inteiro mais próximo com desempate pelo par. As projeções LSA com matrizes e alvo em precisão simples empregam DGELSD e reconversão para float. As projeções em precisão dupla usam ortogonalização incremental com duas passagens. O comportamento acima de 299 sentenças precisa preservar a substituição da primeira coluna. A validação é empírica e não demonstra equivalência para entradas arbitrárias.
* Converter modelos existentes em ambiente offline. A gramática CINTIL é específica do modelo distribuído. Os únicos arcos de dependência com núcleo à direita têm como núcleo a fronteira da sentença. Essa propriedade reduz o espaço de busca. A fila reproduz atualizações de itens já extraídos e o limite de trabalho. A análise de contingência usa a PCFG.
* O OpenNLP usa feixe de três hipóteses. O modelo linear Malt usa transições arc-eager, as 22 características ordenadas e os pesos originais. Python, Java e PostgreSQL são utilizados apenas em conversão e referência.

## Validação e retomada

Os conjuntos são fixados por tools/sample.py e reports/folds.txt. Os documentos de reserve foram excluídos da PoC pelo identificador e pelo hash do texto, com amostragem estratificada. Depois de consultar divergências, rotular reexecuções do mesmo conjunto como regressão. A ordem de retorno assíncrono da referência privilegia textos curtos. Resultados sobre os primeiros documentos a terminar não estimam vazão do corpus.

O diário reports/progress.tsv registra tempo ativo. O diretório privado D/state contém os horários, o uso do grupo de controle Docker e os contadores da campanha. Um arquivo .ref.tmp contém linhas completas já escritas. Para retomar uma campanha interrompida, preservar as linhas completas, processar somente IDs pendentes e verificar a unicidade antes de publicar a referência final. Não iniciar dois escritores para o mesmo arquivo. Não incluir o tempo de uma pausa entre sessões no orçamento. Pausas em que um benchmark segue em execução contam como tempo de trabalho.

## Análise de constituintes e SIMD

A partir de 64 posições, duplicar os escores internos em dois arranjos triangulares, um por início do intervalo e o outro por fim. Os candidatos passam a ocupar posições adjacentes e o máximo pode usar SIMD. O agrupamento das duas somas de cada candidato permanece igual ao escalar. A reconstrução percorre as regras na ordem esperada pelo analisador de referência. A opção NILC_SCALAR_CKY=1 permite o controle experimental.

Os testes de tools/quick.sh e tools/stress.sh requerem os tokens e as árvores gerados por tools/trees.sh official e tools/lxverbose.sh. O segundo ensaio usa os primeiros 60, 120, 200 e 300 tokens da concatenação dos casos oficiais, sem representar a distribuição do corpus. As duas modalidades emitiram a mesma saída de diagnóstico. Os tempos em reports/cky.txt incluem carga do analisador e execução conjunta das quatro entradas por processo. Há concorrência com a campanha de validação. O aumento de memória por trabalhador torna importante medir também a ocupação do processo inteiro.

## Ajustes do analisador após 288 documentos

* A referência produziu uma árvore em uma sentença de 628 tokens de entrada do analisador. Aumentou-se a capacidade do gráfico para 700 posições incluindo a fronteira. O valor é uma aproximação da capacidade de uma JVM com heap de 500 MiB. A alocação de vetores depende do histórico do documento. Uma repetição do original com diagnóstico registrou OutOfMemoryError na sentença 294 de um documento com 301 sentenças. A interface Python aceitou as 293 árvores anteriores. O comparador contabiliza as diferenças dos campos publicados mesmo nessas situações. Não interromper deliberadamente a análise de um documento em função de seu identificador ou de um erro estocástico da JVM.
* A serialização e releitura de frações pelo NLTK pode gerar várias folhas por categoria. A contagem da locução usa o número de categorias. Os índices de Yngve e Frazier usam folhas individuais.
* Reproduzir as prioridades do ArrayHeap com atualização in situ. Preservar os parênteses das somas no cálculo dos escores externos. A ordem dos termos em precisão simples altera o caminho até o objetivo mesmo quando o escore final coincide.
* A fila e a tabela hash reutilizam blocos por trabalhador. Em reports/probe.txt, o controle usa a versão anterior sem blocos, slab usa blocos, pN ajusta o início do caminho SIMD em N posições. O fluxo com 2.964 sentenças produziu diagnósticos iguais em todas as configurações antes do ajuste da fila. Adotou-se 16 como limiar experimental. As medidas foram concorrentes com a referência e são exploratórias.

## Lotes do NLPNet

O caminho CUDA monta até atingir 2.048 posições por grupo dentro de cada documento, sem cortar sentenças. Cada sentença recebe dois vetores à esquerda e dois à direita. O kernel calcula também as janelas entre sentenças. O decodificador descarta essas posições e reinicia a busca de Viterbi. NILC_PACK_NLP=1 executa esse mesmo empacotamento com a camada densa na CPU para teste. O perfil core passou nos 5.000 documentos em ambos os modos em CPU. O intervalo somado do NLPNet passou de 25,21 para 31,82 segundos de trabalhador. Manter o caminho direto por padrão em CPU. A execução do lote na CPU não avalia a camada CUDA.

A tabela da busca sintática utiliza 44 bits para a chave e 20 para o índice de arena. A validade desses limites pressupõe no máximo 190 posições no analisador combinado. O teste de 5.000 sentenças distintas sorteadas de dev levou 30,29 s com ponteiros e 28,64 s com índices compactos, com igualdade dos diagnósticos. Os componentes medidos antes dessa troca estão em reports/dev-timing.csv. O limite superior de cada classe inclui a fronteira.

## Tamanho do lote

Em reports/io5k.csv cada célula teve três repetições em ordem pseudoaleatória no perfil core com oito trabalhadores. As medianas por 5.000 documentos com leitura síncrona foram 30,98 s em lotes de 128, 19,83 s em lotes de 512 e 17,43 s em lotes de 2.048. Com antecipação do próximo lote, as medianas foram 27,67 s, 20,90 s e 17,44 s. Houve concorrência com a referência. A igualdade das saídas foi verificada entre todas as configurações. Adotou-se 2.048 com leitura síncrona por padrão. Lotes pequenos continuam úteis para limitar a memória das entradas. A ordenação por tamanho antes de distribuir o trabalho ajuda a reduzir espera no fim de um lote.

## Interrupções da JVM

A comparação continua a usar o resultado publicado pelo NILC-Metrix mesmo quando o LX-Parser termina com erro. Em reports/lx-replay.txt, cada linha informa amostra de diagnóstico, índice local do documento, repetição, número de sentenças, número de árvores inicialmente observadas, árvores obtidas na repetição, código de retorno e presença de OutOfMemoryError. O programa de diagnóstico usa os tokens originais e o mesmo comando Java do pacote. Em reports/limits.txt cada linha informa comprimento sintético, padrão lexical, árvores retornadas, presença de uma frase final de controle, código de saída, presença de OutOfMemoryError e duração. A JVM abortou em ambos os padrões com 190 e 196 tokens, em apenas um padrão com 188, 192 e 194, e concluiu ambos com 198 a 210 nos comprimentos testados. Um corte por tamanho não reproduz a falha. Preservar o processamento das sentenças subsequentes no nativo e marcar a divergência. O modo de auditoria permite dimensionar a exposição sem alterar as métricas.

## Limite final do gráfico

Na validação independente, o analisador original conseguiu produzir árvores com 707 e 708 tokens em documentos com pouco uso anterior de memória. O limite inicial de 700 posições omitiu essas árvores. O novo teto é de 730 posições contando a fronteira. A estimativa de dois gráficos triangulares com 224 floats por célula já alcança cerca de 456 MiB nessa dimensão, sem a estrutura dos vetores, pesos, arcos de dependência e demais objetos Java. O teto protege a memória nativa. Não existe garantia de que reproduza a capacidade variável de uma JVM. O modo de auditoria deve acompanhar a análise dos textos longos. Os resultados do teste cego preservam o limite anterior.

A comparação de 730 com 700 posições reduziu o total de sentenças omitidas de 45 para 38. O total de documentos iguais ao original caiu de 9.948 para 9.947. A capacidade de 730 permanece disponível com NILC_EXTENDED_LX=1. O padrão de 700 foi restaurado por compatibilidade. Os CSV candidate-* preservam a ablação de 730 posições.
