# Medições após os ajustes de U+180E e da entrada do LX

Comparamos o executável anterior de `9982d77` com o motor `6a15be2` segundo a [seleção registrada antes das medições](revalidacao-lx.json). A [campanha com o motor intermediário](MEDICOES.md) permanece disponível.

A [síntese de desempenho](../DESEMPENHO.md) descreve a máquina, os controles e a interpretação. A CLI mede a vazão de ponta a ponta. A API mede a vazão da biblioteca já carregada. Para a geração do índice medimos o tempo. O RSS corresponde ao pico por processo.

Nas colunas A → B estão as medianas de cada versão. O Δ mostra a mediana das variações pareadas, calculadas como 100 × (B/A − 1). O intervalo de 95% reamostra os pares. O veredito usa os números antes da formatação. Um aumento de vazão ou uma redução de custo favorece B. Cada veredito vale somente para aquele contraste. Não há ajuste para comparações múltiplas.

- **pres.** indica preservação ou melhora demonstrada no critério escolhido.
- **perda** indica piora demonstrada nesse contraste.
- **inc.** indica resultado inconclusivo.
- **carga** indica interferência excessiva ou desconhecida e impede conclusão.

O ganho compara a mediana da vazão com a de uma thread no mesmo painel e versão. A eficiência divide o ganho pelo número de threads. Os picos máximos absolutos de RSS abrangem as repetições medidas, sem o aquecimento. † indica uma condição ou linha de base com carga alta ou desconhecida. Esses ganhos e eficiências são inconclusivos.

## Comparação principal

[Medições](revalidacao-principal/trials.csv) · [Resultados](revalidacao-principal/results.csv) · [Manifesto](revalidacao-principal/manifest.json) · [Escalabilidade](revalidacao-principal/scaling.csv)

Configurações medidas · 40  /  Pares válidos após aquecimento · 400  /  Tentativas descartadas · 0

### Reserva de textos longos com índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CLI core · 1t | 10 | 35,160 → 42,769 | +21,46 [+21,33 a +22,12] | pres. | 3.881,9 → 2.148,8 | −44,65 [−44,65 a −44,65] | pres. |
| CLI core · 2t | 10 | 47,987 → 62,128 | +30,60 [+27,15 a +31,12] | pres. | 3.891,2 → 2.156,6 | −44,58 [−44,58 a −44,56] | pres. |
| CLI core · 4t | 10 | 57,568 → 80,683 | +39,77 [+38,18 a +43,50] | pres. | 3.920,3 → 2.174,8 | −44,52 [−44,54 a −44,49] | pres. |
| CLI core · 8t | 10 | 67,380 → 97,385 | +43,71 [+43,24 a +44,58] | pres. | 3.951,8 → 2.203,3 | −44,25 [−44,30 a −44,22] | pres. |
| CLI core · 10t | 10 | 66,255 → 100,457 | +52,21 [+49,03 a +55,59] | pres. | 3.955,5 → 2.215,4 | −43,97 [−44,07 a −43,92] | pres. |
| CLI full · 1t | 10 | 5,059 → 5,489 | +8,44 [+8,31 a +8,54] | pres. | 2.677,0 → 2.032,4 | −24,08 [−24,09 a −24,04] | pres. |
| CLI full · 2t | 10 | 8,201 → 9,373 | +13,75 [+12,73 a +15,09] | pres. | 2.721,6 → 2.069,6 | −23,99 [−24,28 a −23,96] | pres. |
| CLI full · 4t | 10 | 11,273 → 13,119 | +16,28 [+15,36 a +16,58] | pres. | 2.787,2 → 2.127,9 | −23,65 [−23,69 a −23,61] | pres. |
| CLI full · 8t | 10 | 15,149 → 18,876 | +23,95 [+23,31 a +26,09] | pres. | 2.865,2 → 2.211,4 | −22,83 [−23,13 a −22,54] | pres. |
| CLI full · 10t | 10 | 15,704 → 19,815 | +26,29 [+23,87 a +27,68] | pres. | 2.893,3 → 2.244,8 | −22,37 [−22,60 a −22,25] | pres. |
| API core · 1t | 10 | 64,514 → 70,431 | +9,09 [+7,51 a +10,11] | pres. | 3.862,7 → 2.132,4 | −44,79 [−44,80 a −44,79] | pres. |
| API core · 2t | 10 | 118,251 → 129,013 | +9,74 [+7,67 a +11,04] | pres. | 3.869,8 → 2.140,5 | −44,68 [−44,69 a −44,68] | pres. |
| API core · 4t | 10 | 200,223 → 219,137 | +9,54 [+6,94 a +10,84] | pres. | 3.899,6 → 2.158,8 | −44,63 [−44,67 a −44,60] | pres. |
| API core · 8t | 10 | 283,639 → 317,285 | +12,71 [+9,54 a +16,13] | pres. | 3.933,3 → 2.189,3 | −44,35 [−44,42 a −44,24] | pres. |
| API core · 10t | 10 | 304,192 → 351,441 | +15,17 [+12,52 a +16,95] | pres. | 3.934,7 → 2.199,7 | −44,09 [−44,18 a −44,04] | pres. |
| API full · 1t | 10 | 5,536 → 5,664 | +2,29 [+2,01 a +2,55] | pres. | 2.655,6 → 2.016,6 | −24,08 [−24,10 a −24,05] | pres. |
| API full · 2t | 10 | 9,580 → 9,935 | +3,48 [+2,83 a +4,10] | pres. | 2.700,9 → 2.052,5 | −24,01 [−24,02 a −23,98] | pres. |
| API full · 4t | 10 | 14,228 → 14,424 | +1,52 [+0,95 a +2,24] | pres. | 2.767,5 → 2.110,8 | −23,75 [−23,77 a −23,63] | pres. |
| API full · 8t | 10 | 21,290 → 21,971 | +3,20 [+1,74 a +5,79] | pres. | 2.844,2 → 2.194,6 | −22,86 [−23,09 a −22,71] | pres. |
| API full · 10t | 10 | 22,748 → 23,467 | +2,86 [−1,08 a +4,16] | inc. | 2.879,8 → 2.228,6 | −22,48 [−22,65 a −22,38] | pres. |

| Configuração | Ganho A | Ganho B | Eficiência A (%) | Eficiência B (%) | Maior RSS A → B (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| CLI core · 1t | 1,00 | 1,00 | 100,0 | 100,0 | 3.882,1 → 2.148,8 |
| CLI core · 2t | 1,36 | 1,45 | 68,2 | 72,6 | 3.891,6 → 2.157,5 |
| CLI core · 4t | 1,64 | 1,89 | 40,9 | 47,2 | 3.922,5 → 2.177,9 |
| CLI core · 8t | 1,92 | 2,28 | 24,0 | 28,5 | 3.958,6 → 2.205,4 |
| CLI core · 10t | 1,88 | 2,35 | 18,8 | 23,5 | 3.961,8 → 2.222,1 |
| CLI full · 1t | 1,00 | 1,00 | 100,0 | 100,0 | 2.677,8 → 2.034,4 |
| CLI full · 2t | 1,62 | 1,71 | 81,1 | 85,4 | 2.723,7 → 2.071,2 |
| CLI full · 4t | 2,23 | 2,39 | 55,7 | 59,7 | 2.789,9 → 2.129,7 |
| CLI full · 8t | 2,99 | 3,44 | 37,4 | 43,0 | 2.870,7 → 2.219,9 |
| CLI full · 10t | 3,10 | 3,61 | 31,0 | 36,1 | 2.906,9 → 2.248,4 |
| API core · 1t | 1,00 | 1,00 | 100,0 | 100,0 | 3.862,9 → 2.132,5 |
| API core · 2t | 1,83 | 1,83 | 91,6 | 91,6 | 3.870,2 → 2.140,9 |
| API core · 4t | 3,10 | 3,11 | 77,6 | 77,8 | 3.900,8 → 2.161,3 |
| API core · 8t | 4,40 | 4,50 | 55,0 | 56,3 | 3.936,0 → 2.196,0 |
| API core · 10t | 4,72 | 4,99 | 47,2 | 49,9 | 3.936,9 → 2.202,9 |
| API full · 1t | 1,00 | 1,00 | 100,0 | 100,0 | 2.656,9 → 2.016,9 |
| API full · 2t | 1,73 | 1,75 | 86,5 | 87,7 | 2.702,7 → 2.054,0 |
| API full · 4t | 2,57 | 2,55 | 64,3 | 63,7 | 2.770,3 → 2.114,2 |
| API full · 8t | 3,85 | 3,88 | 48,1 | 48,5 | 2.859,9 → 2.204,4 |
| API full · 10t | 4,11 | 4,14 | 41,1 | 41,4 | 2.886,2 → 2.238,3 |

### Reserva proporcional com índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CLI core · 1t | 10 | 79,718 → 108,358 | +38,44 [+33,20 a +45,66] | pres. | 4.451,1 → 2.711,5 | −39,08 [−39,11 a −39,01] | pres. |
| CLI core · 2t | 10 | 105,795 → 157,779 | +48,30 [+44,98 a +51,80] | pres. | 4.590,0 → 2.849,2 | −37,93 [−37,93 a −37,92] | pres. |
| CLI core · 4t | 10 | 107,302 → 161,258 | +52,37 [+50,39 a +63,74] | pres. | 4.614,9 → 2.868,0 | −37,85 [−37,88 a −37,83] | pres. |
| CLI core · 8t | 10 | 106,453 → 158,818 | +50,59 [+43,74 a +55,00] | pres. | 4.637,3 → 2.888,3 | −37,72 [−37,78 a −37,62] | pres. |
| CLI core · 10t | 10 | 110,567 → 167,993 | +51,56 [+50,42 a +52,32] | pres. | 4.644,1 → 2.900,1 | −37,58 [−37,62 a −37,51] | pres. |
| CLI full · 1t | 10 | 6,459 → 6,942 | +7,52 [+6,70 a +9,36] | pres. | 2.987,5 → 2.853,6 | −4,50 [−4,57 a −3,82] | pres. |
| CLI full · 2t | 10 | 10,777 → 11,509 | +7,23 [+5,72 a +10,48] | pres. | 3.038,9 → 2.898,6 | −4,62 [−4,71 a −4,46] | pres. |
| CLI full · 4t | 10 | 13,777 → 15,169 | +8,75 [+5,73 a +12,72] | pres. | 3.153,8 → 3.039,2 | −3,41 [−3,71 a −3,26] | pres. |
| CLI full · 8t | 10 | 16,706 → 18,015 | +9,93 [+5,60 a +13,33] | pres. | 3.352,1 → 3.198,5 | −4,77 [−5,27 a −3,48] | pres. |
| CLI full · 10t | 10 | 16,447 → 18,979 | +15,34 [+12,01 a +21,73] | pres. | 3.419,4 → 3.272,8 | −4,42 [−4,54 a −3,93] | pres. |
| API core · 1t | 10 | 94,272 → 134,309 | +37,97 [+35,88 a +40,38] | pres. | 4.424,5 → 2.688,1 | −39,26 [−39,47 a −39,24] | pres. |
| API core · 2t | 10 | 127,122 → 188,935 | +48,71 [+47,87 a +49,95] | pres. | 4.565,4 → 2.826,7 | −38,08 [−38,09 a −38,08] | pres. |
| API core · 4t | 10 | 127,065 → 193,214 | +51,63 [+49,49 a +58,99] | pres. | 4.588,9 → 2.845,6 | −37,99 [−38,02 a −37,95] | pres. |
| API core · 8t | 10 | 125,884 → 187,829 | +49,36 [+46,48 a +54,49] | pres. | 4.610,6 → 2.866,6 | −37,83 [−37,90 a −37,77] | pres. |
| API core · 10t | 10 | 131,437 → 195,497 | +48,96 [+44,03 a +51,05] | pres. | 4.623,0 → 2.878,5 | −37,75 [−37,81 a −37,67] | pres. |
| API full · 1t | 10 | 6,641 → 7,012 | +4,59 [−4,10 a +7,52] | inc. | 2.959,6 → 2.831,3 | −4,37 [−4,41 a −0,68] | pres. |
| API full · 2t | 10 | 11,368 → 11,872 | +4,34 [+3,50 a +4,74] | pres. | 3.010,2 → 2.871,0 | −4,66 [−4,71 a −4,42] | pres. |
| API full · 4t | 10 | 14,627 → 15,635 | +7,49 [+3,42 a +9,71] | pres. | 3.123,8 → 3.006,2 | −3,66 [−3,98 a −3,42] | pres. |
| API full · 8t | 10 | 17,368 → 18,037 | +7,24 [+3,24 a +9,21] | pres. | 3.319,5 → 3.179,5 | −4,28 [−5,39 a −3,67] | pres. |
| API full · 10t | 10 | 17,093 → 18,834 | +9,93 [+8,15 a +11,96] | pres. | 3.434,1 → 3.251,6 | −5,31 [−5,85 a −3,89] | pres. |

| Configuração | Ganho A | Ganho B | Eficiência A (%) | Eficiência B (%) | Maior RSS A → B (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| CLI core · 1t | 1,00 | 1,00 | 100,0 | 100,0 | 4.453,2 → 2.713,6 |
| CLI core · 2t | 1,33 | 1,46 | 66,4 | 72,8 | 4.591,4 → 2.849,4 |
| CLI core · 4t | 1,35 | 1,49 | 33,7 | 37,2 | 4.618,1 → 2.870,8 |
| CLI core · 8t | 1,34 | 1,47 | 16,7 | 18,3 | 4.641,3 → 2.894,0 |
| CLI core · 10t | 1,39 | 1,55 | 13,9 | 15,5 | 4.651,7 → 2.906,1 |
| CLI full · 1t | 1,00 | 1,00 | 100,0 | 100,0 | 2.991,5 → 2.856,7 |
| CLI full · 2t | 1,67 | 1,66 | 83,4 | 82,9 | 3.041,6 → 2.904,6 |
| CLI full · 4t | 2,13 | 2,19 | 53,3 | 54,6 | 3.161,2 → 3.055,5 |
| CLI full · 8t | 2,59 | 2,60 | 32,3 | 32,4 | 3.399,4 → 3.218,3 |
| CLI full · 10t | 2,55 | 2,73 | 25,5 | 27,3 | 3.471,5 → 3.346,0 |
| API core · 1t | 1,00 | 1,00 | 100,0 | 100,0 | 4.427,1 → 2.688,6 |
| API core · 2t | 1,35 | 1,41 | 67,4 | 70,3 | 4.566,0 → 2.827,2 |
| API core · 4t | 1,35 | 1,44 | 33,7 | 36,0 | 4.591,8 → 2.848,9 |
| API core · 8t | 1,34 | 1,40 | 16,7 | 17,5 | 4.618,0 → 2.872,1 |
| API core · 10t | 1,39 | 1,46 | 13,9 | 14,6 | 4.632,1 → 2.882,3 |
| API full · 1t | 1,00 | 1,00 | 100,0 | 100,0 | 2.962,7 → 2.831,8 |
| API full · 2t | 1,71 | 1,69 | 85,6 | 84,7 | 3.014,5 → 2.874,3 |
| API full · 4t | 2,20 | 2,23 | 55,1 | 55,7 | 3.132,3 → 3.023,6 |
| API full · 8t | 2,62 | 2,57 | 32,7 | 32,2 | 3.361,0 → 3.196,6 |
| API full · 10t | 2,57 | 2,69 | 25,7 | 26,9 | 3.454,4 → 3.323,2 |

### Dependência da ordem e do período de execução

Cada par de números mostra a variação percentual mediana da medida principal. A primeira dupla separa as ordens e a segunda, a metade inicial e final da série. São diagnósticos descritivos. Carga externa é a mediana estimada de outros núcleos ocupados.

| Identificador | AB / BA | Início / fim | Carga externa | Pico de RSS A → B (MiB) |
| --- | ---: | ---: | ---: | ---: |
| `long10-00-cli-core-t4` | +38,39 / +42,81 | +40,81 / +38,21 | 0,88 | 3.922,5 → 2.177,9 |
| `long10-01-cli-full-t4` | +16,22 / +16,34 | +16,45 / +16,22 | 0,33 | 2.789,9 → 2.129,7 |
| `long10-02-api-core-t4` | +10,84 / +6,94 | +9,61 / +9,47 | 0,20 | 3.900,8 → 2.161,3 |
| `long10-03-api-full-t4` | +1,60 / +1,44 | +1,44 / +1,84 | 1,26 | 2.770,3 → 2.114,2 |
| `long10-04-cli-core-t1` | +21,41 / +21,83 | +21,49 / +21,41 | 1,06 | 3.882,1 → 2.148,8 |
| `long10-05-cli-full-t1` | +8,51 / +8,42 | +8,43 / +8,44 | 0,42 | 2.677,8 → 2.034,4 |
| `long10-06-api-core-t1` | +9,75 / +8,76 | +9,75 / +8,14 | 1,40 | 3.862,9 → 2.132,5 |
| `long10-07-api-full-t1` | +2,35 / +2,24 | +2,24 / +2,52 | 0,72 | 2.656,9 → 2.016,9 |
| `long10-08-cli-core-t8` | +43,38 / +43,97 | +43,46 / +43,97 | 0,36 | 3.958,6 → 2.205,4 |
| `long10-09-cli-full-t8` | +23,55 / +24,03 | +23,88 / +24,03 | 1,17 | 2.870,7 → 2.219,9 |
| `long10-10-api-core-t8` | +15,12 / +9,54 | +16,13 / +10,76 | 1,41 | 3.936,0 → 2.196,0 |
| `long10-11-api-full-t8` | +2,99 / +3,20 | +4,29 / +2,99 | 1,00 | 2.859,9 → 2.204,4 |
| `long10-12-cli-core-t2` | +30,42 / +30,78 | +31,03 / +27,66 | 0,29 | 3.891,6 → 2.157,5 |
| `long10-13-cli-full-t2` | +13,95 / +13,55 | +14,14 / +13,55 | 1,14 | 2.723,7 → 2.071,2 |
| `long10-14-api-core-t2` | +7,89 / +10,08 | +10,06 / +7,89 | 1,19 | 3.870,2 → 2.140,9 |
| `long10-15-api-full-t2` | +3,39 / +3,57 | +3,28 / +3,57 | 1,05 | 2.702,7 → 2.054,0 |
| `long10-16-cli-core-t10` | +50,07 / +54,11 | +50,84 / +53,59 | 0,98 | 3.961,8 → 2.222,1 |
| `long10-17-cli-full-t10` | +24,66 / +26,96 | +26,04 / +26,54 | 1,19 | 2.906,9 → 2.248,4 |
| `long10-18-api-core-t10` | +14,91 / +16,92 | +14,98 / +15,36 | 0,78 | 3.936,9 → 2.202,9 |
| `long10-19-api-full-t10` | +2,11 / +3,62 | +3,78 / −0,71 | 0,98 | 2.886,2 → 2.238,3 |
| `pri10-00-cli-core-t4` | +52,05 / +52,69 | +53,40 / +50,92 | 1,26 | 4.618,1 → 2.870,8 |
| `pri10-01-api-core-t4` | +51,74 / +50,01 | +52,54 / +50,01 | 1,15 | 4.591,8 → 2.848,9 |
| `pri10-02-api-full-t4` | +9,22 / +6,83 | +9,71 / +4,06 | 0,92 | 3.132,3 → 3.023,6 |
| `pri10-03-cli-full-t4` | +8,34 / +9,27 | +9,15 / +8,34 | 0,60 | 3.161,2 → 3.055,5 |
| `pri10-04-cli-core-t1` | +38,48 / +38,39 | +38,48 / +38,39 | 0,84 | 4.453,2 → 2.713,6 |
| `pri10-05-api-core-t1` | +38,20 / +37,61 | +39,87 / +37,84 | 0,55 | 4.427,1 → 2.688,6 |
| `pri10-06-api-full-t1` | +3,59 / +7,29 | +3,81 / +5,36 | 0,78 | 2.962,7 → 2.831,8 |
| `pri10-07-cli-full-t1` | +7,69 / +7,14 | +7,35 / +7,69 | 0,96 | 2.991,5 → 2.856,7 |
| `pri10-08-cli-core-t10` | +51,27 / +52,32 | +50,79 / +52,32 | 0,60 | 4.651,7 → 2.906,1 |
| `pri10-09-api-core-t10` | +47,50 / +50,50 | +47,50 / +49,37 | 0,59 | 4.632,1 → 2.882,3 |
| `pri10-10-api-full-t10` | +9,87 / +10,79 | +9,98 / +9,87 | 0,77 | 3.454,4 → 3.323,2 |
| `pri10-11-cli-full-t10` | +13,62 / +17,23 | +17,06 / +12,97 | 0,66 | 3.471,5 → 3.346,0 |
| `pri10-12-cli-core-t2` | +47,57 / +49,41 | +49,04 / +47,57 | 0,49 | 4.591,4 → 2.849,4 |
| `pri10-13-api-core-t2` | +48,75 / +48,68 | +48,86 / +48,03 | 0,64 | 4.566,0 → 2.827,2 |
| `pri10-14-api-full-t2` | +4,34 / +4,35 | +4,34 / +4,35 | 0,57 | 3.014,5 → 2.874,3 |
| `pri10-15-cli-full-t2` | +6,34 / +8,62 | +6,34 / +8,12 | 0,82 | 3.041,6 → 2.904,6 |
| `pri10-16-cli-core-t8` | +51,12 / +49,27 | +51,12 / +49,27 | 0,72 | 4.641,3 → 2.894,0 |
| `pri10-17-api-core-t8` | +47,72 / +49,81 | +50,26 / +48,92 | 0,64 | 4.618,0 → 2.872,1 |
| `pri10-18-api-full-t8` | +7,53 / +6,96 | +8,32 / +4,43 | 0,96 | 3.361,0 → 3.196,6 |
| `pri10-19-cli-full-t8` | +10,76 / +6,11 | +6,11 / +12,11 | 0,97 | 3.399,4 → 3.218,3 |

## Variações da carga e dos recursos

[Medições](revalidacao-sensibilidade/trials.csv) · [Resultados](revalidacao-sensibilidade/results.csv) · [Manifesto](revalidacao-sensibilidade/manifest.json)

Configurações medidas · 15  /  Pares válidos após aquecimento · 150  /  Tentativas descartadas · 0

### Geração do índice

| Configuração | Pares | Tempo A → B (s) | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Construção do índice · 1t | 10 | 0,863 → 0,621 | −25,50 [−32,07 a −22,04] | pres. | 418,7 → 418,6 | −0,03 [−0,05 a −0,02] | pres. |

### Reserva de textos longos sem índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CLI core · 4t | 10 | 28,938 → 38,411 | +32,11 [+30,90 a +33,93] | pres. | 3.931,2 → 2.188,3 | −44,33 [−44,37 a −44,31] | pres. |
| CLI full · 4t | 10 | 9,196 → 10,905 | +18,09 [+13,87 a +18,71] | pres. | 2.798,2 → 2.137,8 | −23,60 [−23,67 a −23,52] | pres. |
| API core · 4t | 10 | 173,697 → 192,244 | +10,68 [+8,93 a +13,42] | pres. | 3.911,4 → 2.173,7 | −44,44 [−44,49 a −44,38] | pres. |
| API full · 4t | 10 | 12,687 → 11,749 | −3,91 [−13,35 a +10,58] | carga | 2.774,1 → 2.121,6 | −23,62 [−23,74 a −14,65] | carga |

### Reserva de textos longos sem índice e com inventário compartilhado

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CLI core · 4t | 10 | 29,575 → 39,727 | +32,16 [+30,01 a +35,61] | pres. | 3.931,0 → 2.188,3 | −44,33 [−44,36 a −44,32] | pres. |
| CLI full · 4t | 10 | 9,424 → 10,922 | +17,60 [+9,17 a +19,28] | pres. | 2.798,1 → 2.138,5 | −23,53 [−23,63 a −23,44] | pres. |
| API core · 4t | 10 | 187,568 → 206,569 | +10,80 [+5,77 a +21,41] | pres. | 3.912,6 → 2.172,3 | −44,50 [−44,52 a −44,47] | pres. |
| API full · 4t | 10 | 13,838 → 13,840 | −0,05 [−3,61 a +1,88] | inc. | 2.777,7 → 2.122,2 | −23,59 [−23,68 a −23,47] | pres. |

### Reserva de textos longos com índice e motor reutilizado

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API core · 4t · 2 chamadas | 10 | 186,708 → 197,396 | +5,11 [+1,25 a +10,50] | pres. | 3.901,7 → 2.159,4 | −44,63 [−44,70 a −44,60] | pres. |
| API full · 4t · 2 chamadas | 10 | 11,023 → 11,420 | −0,63 [−4,65 a +7,64] | inc. | 2.782,4 → 2.126,7 | −23,55 [−23,61 a −23,44] | pres. |

### Demais 316 documentos com índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CLI core · 4t | 10 | 398,899 → 546,435 | +37,08 [+25,08 a +39,74] | pres. | 4.095,0 → 2.356,3 | −42,45 [−42,51 a −42,41] | pres. |
| CLI full · 4t | 10 | 22,321 → 23,751 | +5,00 [+0,81 a +11,69] | pres. | 3.009,5 → 2.553,7 | −15,01 [−15,28 a −14,62] | pres. |

### Quatro textos de maior comprimento com índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CLI core · 4t | 10 | 1,274 → 2,023 | +59,84 [+57,73 a +67,49] | pres. | 4.343,4 → 2.600,4 | −40,13 [−40,13 a −40,12] | pres. |
| CLI full · 4t | 10 | 0,263 → 0,323 | +29,72 [+19,74 a +41,48] | carga | 2.858,1 → 2.562,2 | −10,33 [−12,18 a −2,56] | carga |

### Dependência da ordem e do período de execução

Cada par de números mostra a variação percentual mediana da medida principal. A primeira dupla separa as ordens e a segunda, a metade inicial e final da série. São diagnósticos descritivos. Carga externa é a mediana estimada de outros núcleos ocupados.

| Identificador | AB / BA | Início / fim | Carga externa | Pico de RSS A → B (MiB) |
| --- | ---: | ---: | ---: | ---: |
| `cost10-00-index-core-t1` | −32,07 / −22,42 | −26,16 / −23,04 | 0,73 | 419,0 → 418,6 |
| `cost10-01-cli-core-t4` | +32,55 / +31,07 | +32,55 / +31,29 | 0,80 | 3.933,3 → 2.192,2 |
| `cost10-02-cli-full-t4` | +17,51 / +18,71 | +18,12 / +16,20 | 0,76 | 2.802,3 → 2.143,2 |
| `cost10-03-api-core-t4` | +10,30 / +11,61 | +10,30 / +11,61 | 1,68 | 3.915,2 → 2.175,5 |
| `cost10-04-api-full-t4` | −6,37 / −1,46 | −6,37 / −1,46 | 1,62 | 2.782,0 → 2.127,6 |
| `cost10-05-cli-core-t4` | +30,61 / +32,48 | +34,48 / +30,61 | 0,64 | 3.933,8 → 2.189,1 |
| `cost10-06-cli-full-t4` | +16,67 / +18,09 | +18,04 / +16,67 | 0,93 | 2.802,3 → 2.144,9 |
| `cost10-07-api-core-t4` | +9,90 / +12,86 | +9,90 / +12,86 | 1,38 | 3.918,5 → 2.173,9 |
| `cost10-08-api-full-t4` | −1,39 / +0,40 | +0,93 / −1,39 | 0,87 | 2.780,0 → 2.127,0 |
| `cost10-09-api-core-t4` | +6,23 / +3,99 | +9,19 / +2,74 | 0,72 | 3.904,4 → 2.162,9 |
| `cost10-10-api-full-t4` | −3,00 / +0,05 | −3,00 / +0,59 | 1,23 | 2.785,6 → 2.130,2 |
| `tail10-00-cli-core-t4` | +35,62 / +38,55 | +33,10 / +39,74 | 1,57 | 4.096,9 → 2.358,8 |
| `tail10-01-cli-full-t4` | +0,81 / +6,37 | +5,41 / +2,16 | 1,13 | 3.020,8 → 2.568,0 |
| `tail10-02-cli-core-t4` | +59,36 / +63,36 | +59,36 / +65,59 | 1,23 | 4.345,5 → 2.602,8 |
| `tail10-03-cli-full-t4` | +29,71 / +29,74 | +20,32 / +36,92 | 2,59 | 2.921,0 → 2.566,2 |

## Repetições de condições inconclusivas

[Medições](revalidacao-replica/trials.csv) · [Resultados](revalidacao-replica/results.csv) · [Manifesto](revalidacao-replica/manifest.json) · [Escalabilidade](revalidacao-replica/scaling.csv)

Configurações medidas · 6  /  Pares válidos após aquecimento · 60  /  Tentativas descartadas · 0

### Reserva de textos longos sem índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API full · 4t | 10 | 8,268 → 8,626 | +4,27 [−0,67 a +11,14] | carga | 2.695,8 → 2.122,0 | −21,95 [−23,55 a −13,94] | carga |

### Reserva de textos longos sem índice e com inventário compartilhado

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API full · 4t | 10 | 9,552 → 10,364 | +10,62 [−5,67 a +19,55] | carga | 2.777,1 → 2.121,2 | −23,60 [−23,67 a −23,50] | carga |

### Reserva de textos longos com índice e motor reutilizado

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API full · 4t · 2 chamadas | 10 | 9,695 → 10,377 | +6,32 [−4,71 a +18,43] | inc. | 2.780,4 → 2.126,9 | −23,53 [−23,68 a −21,81] | pres. |

### Reserva de textos longos com índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API full · 10t | 10 | 15,306 → 16,881 | +9,90 [+3,04 a +14,51] | pres. | 2.873,0 → 2.227,0 | −22,50 [−22,56 a −22,14] | pres. |

### Reserva proporcional com índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API full · 1t | 10 | 6,779 → 7,147 | +4,88 [+3,26 a +8,64] | pres. | 2.958,9 → 2.829,2 | −4,35 [−4,45 a +2,88] | inc. |

| Configuração | Ganho A | Ganho B | Eficiência A (%) | Eficiência B (%) | Maior RSS A → B (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| API full · 1t | 1,00 | 1,00 | 100,0 | 100,0 | 2.961,4 → 2.833,8 |

### Quatro textos de maior comprimento com índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CLI full · 4t | 10 | 0,341 → 0,413 | +20,68 [+19,81 a +22,19] | pres. | 2.916,7 → 2.560,7 | −12,24 [−12,30 a −9,92] | pres. |

### Dependência da ordem e do período de execução

Cada par de números mostra a variação percentual mediana da medida principal. A primeira dupla separa as ordens e a segunda, a metade inicial e final da série. São diagnósticos descritivos. Carga externa é a mediana estimada de outros núcleos ocupados.

| Identificador | AB / BA | Início / fim | Carga externa | Pico de RSS A → B (MiB) |
| --- | ---: | ---: | ---: | ---: |
| `cost10r-04-api-full-t4` | +11,14 / −0,55 | +5,33 / −0,10 | 3,26 | 2.776,0 → 2.126,8 |
| `cost10r-08-api-full-t4` | +12,10 / +3,51 | +11,92 / +9,32 | 1,93 | 2.780,2 → 2.124,5 |
| `cost10r-10-api-full-t4` | −0,00056 / +11,97 | +1,95 / +11,97 | 1,50 | 2.787,5 → 2.132,0 |
| `long10r-19-api-full-t10` | +10,45 / +9,34 | +4,72 / +10,45 | 0,66 | 2.881,9 → 2.231,6 |
| `pri10r-06-api-full-t1` | +4,86 / +4,90 | +4,83 / +4,90 | 0,74 | 2.961,4 → 2.833,8 |
| `tail10r-03-cli-full-t4` | +20,48 / +20,88 | +20,32 / +21,40 | 0,76 | 2.920,6 → 2.561,9 |

## Confirmação da API com quatro threads

As [duas séries adicionais](confirmacao-lx.json) repetem as três condições em ordem inversa entre as séries. A vazão é a taxa da API já carregada no perfil `full`. Mantivemos os 40 textos longos e quatro threads em cada execução. Os 60 pares foram medidos separadamente dos que motivaram a verificação.

### Série A

[Medições](confirmacao-lx-a/trials.csv) · [Resultados](confirmacao-lx-a/results.csv) · [Manifesto](confirmacao-lx-a/manifest.json)

Configurações medidas · 3  /  Pares válidos após aquecimento · 30  /  Tentativas descartadas · 0

#### Reserva de textos longos sem índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API full · 4t | 10 | 11,013 → 10,728 | −5,94 [−11,63 a +6,78] | inc. | 2.775,1 → 2.122,5 | −23,55 [−23,59 a −23,41] | pres. |

#### Reserva de textos longos sem índice e com inventário compartilhado

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API full · 4t | 10 | 10,572 → 10,964 | +1,57 [−8,19 a +14,50] | inc. | 2.776,9 → 2.120,8 | −23,60 [−23,70 a −23,48] | pres. |

#### Reserva de textos longos com índice e motor reutilizado

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API full · 4t · 2 chamadas | 10 | 9,936 → 10,247 | +7,05 [−0,01 a +14,87] | inc. | 2.783,9 → 2.127,8 | −23,57 [−23,60 a −23,48] | pres. |

#### Dependência da ordem e do período de execução

Cada par de números mostra a variação percentual mediana da medida principal. A primeira dupla separa as ordens e a segunda, a metade inicial e final da série. São diagnósticos descritivos. Carga externa é a mediana estimada de outros núcleos ocupados.

| Identificador | AB / BA | Início / fim | Carga externa | Pico de RSS A → B (MiB) |
| --- | ---: | ---: | ---: | ---: |
| `confirm10a-04-api-full-t4` | −7,70 / −4,18 | −8,81 / +6,78 | 1,66 | 2.780,1 → 2.128,7 |
| `confirm10a-08-api-full-t4` | −8,19 / +10,35 | +2,24 / +0,90 | 1,35 | 2.781,1 → 2.130,1 |
| `confirm10a-10-api-full-t4` | +6,31 / +7,80 | +7,80 / +6,31 | 1,44 | 2.785,5 → 2.130,2 |

### Série B

[Medições](confirmacao-lx-b/trials.csv) · [Resultados](confirmacao-lx-b/results.csv) · [Manifesto](confirmacao-lx-b/manifest.json)

Configurações medidas · 3  /  Pares válidos após aquecimento · 30  /  Tentativas descartadas · 0

#### Reserva de textos longos sem índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API full · 4t | 10 | 11,665 → 11,354 | −3,49 [−9,28 a +6,72] | inc. | 2.775,9 → 2.120,9 | −23,59 [−23,64 a −23,53] | pres. |

#### Reserva de textos longos sem índice e com inventário compartilhado

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API full · 4t | 10 | 10,118 → 9,854 | +2,10 [−10,09 a +14,04] | inc. | 2.775,9 → 2.123,2 | −23,54 [−23,61 a −23,39] | pres. |

#### Reserva de textos longos com índice e motor reutilizado

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API full · 4t · 2 chamadas | 10 | 10,081 → 10,295 | +0,01 [−5,24 a +22,62] | inc. | 2.781,8 → 2.128,0 | −23,51 [−23,62 a −23,37] | pres. |

#### Dependência da ordem e do período de execução

Cada par de números mostra a variação percentual mediana da medida principal. A primeira dupla separa as ordens e a segunda, a metade inicial e final da série. São diagnósticos descritivos. Carga externa é a mediana estimada de outros núcleos ocupados.

| Identificador | AB / BA | Início / fim | Carga externa | Pico de RSS A → B (MiB) |
| --- | ---: | ---: | ---: | ---: |
| `confirm10b-04-api-full-t4` | −4,65 / −2,72 | −2,72 / −4,65 | 1,21 | 2.778,9 → 2.128,7 |
| `confirm10b-08-api-full-t4` | +2,20 / −6,53 | +2,20 / −6,53 | 1,80 | 2.779,2 → 2.129,6 |
| `confirm10b-10-api-full-t4` | +2,62 / −4,46 | +9,64 / −4,46 | 1,72 | 2.787,5 → 2.134,5 |
