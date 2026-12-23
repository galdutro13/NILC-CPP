# Fase 2 do NILC-CPP

Objetivo de 50.000 documentos integrais por segundo em uma máquina, com as 145 colunas de `tools/core`. Início em 23/12/2026 às 15h48 UTC. A sessão tem limite em 24/12 às 15h51 UTC e o orçamento solicitado é de até 48 h acumuladas. O relógio de implementação desta fase fica separado do da primeira.

## Referências e protocolo

* Revisão inicial `c5ac1684b2584c2fe7d85ee14d5cec5bba1c8f31`, executável congelado com SHA-256 `d55afec5fd3c9a0abb2e0e927ae0126886d4efdf450fe32ea48547c1881de9ce`. A referência linguística é o NILC-Metrix em `5416e430747530e0054a45259329a306d37c8b69`.
* A contagem principal usa o tempo externo da CLI, com inicialização, leitura, processamento, gravação e encerramento. Arquivos locais com cache do sistema de arquivos permitido. Registrar também o tempo da CLI após o carregamento e, quando instrumentado, a soma dos intervalos por trabalhador.
* Primeiro exigir esquema, ordem dos IDs, nulos, NaNs e valores de todas as 145 colunas iguais ao executável congelado. Investigar cada diferença contra a referência. Uma correção comprovada contra o original pode dispensar igualdade com o código antigo, desde que documentada. Medir o original em separado com o contrato de cinco casas e sem tolerância adicional.
* O gerador `tools/sample.py --phase2` amplia a seleção estratificada congelada da primeira fase. Exclui os 50 mil IDs e hashes de texto da PoC e os quatro conjuntos externos anteriores. Verifica a reprodução desses quatro conjuntos antes de gravar os novos. Reservar p2tune para ajustes, p2oracle para diagnóstico, p2test para desempenho e p2blind para a verificação final. Publicar somente agregados. Nenhum resultado por documento integra o modelo.
* Após `source tools/env.sh`, os executáveis e registros ficam em `$D/phase2`. Verificar `state/revision`, `state/trials.csv`, registros JSON por ensaio, `out/init-*` e os hashes antes de retomar. Cada arquivo de resultados finalizado é publicado atomicamente pela CLI. Repetir ensaios incompletos com um novo nome.

## Diário UTC

* 23/12, 15h49. Aferição inicial em 28 núcleos físicos. Em scaleCore, 5 mil documentos, 4.138.159 palavras, 455.195 sentenças, 101.014.375 pares. Tempo externo de 8,99 s, 2,86 s de inicialização e 5,08 s nas chamadas ao motor. Soma dos intervalos internos de 58,49 s em métricas, 20,61 s em NLPNet, 3,12 s em texto e 1,30 s em KenLM.
* 15h52. A amostragem de instruções em 8 threads identificou 26,9% das amostras em produtos escalares float da LSA. Trata-se de amostragem do processo, incluindo inicialização e finalização. Usar para formular hipóteses, sem estimar ganhos diretamente desses percentuais. A saída do programa amostrado coincidiu em todas as 725 mil células.
