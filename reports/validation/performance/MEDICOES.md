# Medições pareadas por configuração

A [síntese de desempenho](../DESEMPENHO.md) descreve a máquina, os controles e a interpretação. A CLI mede a vazão de ponta a ponta. A API mede a vazão da biblioteca já carregada. Para a geração do índice medimos o tempo. O RSS corresponde ao pico por processo.

Nas colunas A → B estão as medianas de cada versão. O Δ mostra a mediana das variações pareadas, calculadas como 100 × (B/A − 1). O intervalo de 95% reamostra os pares. O veredito usa os números antes da formatação. Um aumento de vazão ou uma redução de custo favorece B. Cada veredito vale somente para aquele contraste. Não há ajuste para comparações múltiplas.

- **pres.** indica preservação ou melhora demonstrada no critério escolhido.
- **perda** indica piora demonstrada nesse contraste.
- **inc.** indica resultado inconclusivo.
- **carga** indica interferência excessiva ou desconhecida e impede conclusão.

O ganho compara a mediana da vazão com a de uma thread no mesmo painel e versão. A eficiência divide o ganho pelo número de threads. Os picos máximos absolutos de RSS abrangem as repetições medidas, sem o aquecimento. † indica uma condição ou linha de base com carga alta ou desconhecida. Esses ganhos e eficiências são inconclusivos.

## Comparação principal

[Medições](principal/trials.csv) · [Resultados](principal/results.csv) · [Manifesto](principal/manifest.json) · [Escalabilidade](principal/scaling.csv)

Configurações medidas · 40  /  Pares válidos após aquecimento · 400  /  Tentativas descartadas · 0

### Reserva de textos longos com índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CLI core · 1t | 10 | 35,328 → 42,629 | +20,76 [+19,42 a +21,55] | pres. | 3.881,9 → 2.148,7 | −44,65 [−44,65 a −44,65] | pres. |
| CLI core · 2t | 10 | 49,733 → 63,715 | +28,41 [+26,76 a +29,98] | pres. | 3.891,3 → 2.156,4 | −44,58 [−44,59 a −44,57] | pres. |
| CLI core · 4t | 10 | 61,808 → 83,984 | +35,71 [+35,06 a +36,77] | pres. | 3.920,5 → 2.174,2 | −44,54 [−44,56 a −44,48] | pres. |
| CLI core · 8t | 10 | 68,667 → 97,763 | +41,30 [+40,10 a +42,68] | pres. | 3.954,3 → 2.204,1 | −44,23 [−44,36 a −44,13] | pres. |
| CLI core · 10t | 10 | 70,085 → 102,332 | +46,18 [+41,17 a +49,30] | pres. | 3.955,0 → 2.216,9 | −43,99 [−44,02 a −43,90] | pres. |
| CLI full · 1t | 10 | 5,034 → 5,438 | +8,27 [+7,40 a +9,26] | pres. | 2.677,1 → 2.031,7 | −24,11 [−24,15 a −24,10] | pres. |
| CLI full · 2t | 10 | 8,360 → 9,491 | +13,42 [+11,97 a +13,91] | pres. | 2.722,8 → 2.067,7 | −24,06 [−24,07 a −24,02] | pres. |
| CLI full · 4t | 10 | 11,854 → 13,701 | +16,02 [+14,35 a +16,61] | pres. | 2.788,0 → 2.125,7 | −23,76 [−23,80 a −23,72] | pres. |
| CLI full · 8t | 10 | 15,698 → 19,364 | +22,45 [+21,77 a +25,52] | pres. | 2.862,4 → 2.211,7 | −22,84 [−22,91 a −22,68] | pres. |
| CLI full · 10t | 10 | 16,763 → 20,639 | +23,42 [+22,74 a +24,80] | pres. | 2.894,7 → 2.240,9 | −22,59 [−22,69 a −22,46] | pres. |
| API core · 1t | 10 | 64,656 → 70,302 | +8,71 [+8,28 a +8,96] | pres. | 3.862,7 → 2.132,4 | −44,80 [−44,80 a −44,79] | pres. |
| API core · 2t | 10 | 120,701 → 134,338 | +11,48 [+9,29 a +13,21] | pres. | 3.870,2 → 2.140,2 | −44,70 [−44,71 a −44,69] | pres. |
| API core · 4t | 10 | 204,410 → 220,860 | +8,18 [+4,56 a +8,78] | pres. | 3.898,6 → 2.157,2 | −44,67 [−44,70 a −44,64] | pres. |
| API core · 8t | 10 | 291,917 → 329,904 | +13,64 [+11,96 a +14,97] | pres. | 3.934,5 → 2.186,8 | −44,41 [−44,48 a −44,36] | pres. |
| API core · 10t | 10 | 311,681 → 369,878 | +18,87 [+15,19 a +22,36] | pres. | 3.934,9 → 2.197,4 | −44,15 [−44,20 a −44,11] | pres. |
| API full · 1t | 10 | 5,586 → 5,746 | +2,51 [+1,01 a +3,29] | pres. | 2.655,8 → 2.014,8 | −24,16 [−24,18 a −24,12] | pres. |
| API full · 2t | 10 | 9,873 → 10,229 | +4,27 [+2,60 a +5,78] | pres. | 2.701,7 → 2.050,5 | −24,12 [−24,16 a −24,05] | pres. |
| API full · 4t | 10 | 14,826 → 15,243 | +2,86 [+2,66 a +4,21] | pres. | 2.768,4 → 2.107,7 | −23,86 [−23,91 a −23,82] | pres. |
| API full · 8t | 10 | 21,736 → 22,379 | +2,88 [+1,03 a +4,58] | pres. | 2.848,8 → 2.196,4 | −22,90 [−23,14 a −22,80] | pres. |
| API full · 10t | 10 | 24,063 → 24,751 | +3,14 [−0,29 a +4,09] | inc. | 2.881,5 → 2.222,6 | −22,76 [−22,95 a −22,58] | pres. |

| Configuração | Ganho A | Ganho B | Eficiência A (%) | Eficiência B (%) | Maior RSS A → B (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| CLI core · 1t | 1,00 | 1,00 | 100,0 | 100,0 | 3.882,0 → 2.148,8 |
| CLI core · 2t | 1,41 | 1,49 | 70,4 | 74,7 | 3.891,4 → 2.157,5 |
| CLI core · 4t | 1,75 | 1,97 | 43,7 | 49,3 | 3.923,8 → 2.177,3 |
| CLI core · 8t | 1,94 | 2,29 | 24,3 | 28,7 | 3.958,0 → 2.212,0 |
| CLI core · 10t | 1,98 | 2,40 | 19,8 | 24,0 | 3.959,5 → 2.220,8 |
| CLI full · 1t | 1,00 | 1,00 | 100,0 | 100,0 | 2.677,8 → 2.032,0 |
| CLI full · 2t | 1,66 | 1,75 | 83,0 | 87,3 | 2.724,2 → 2.069,4 |
| CLI full · 4t | 2,35 | 2,52 | 58,9 | 63,0 | 2.792,4 → 2.127,1 |
| CLI full · 8t | 3,12 | 3,56 | 39,0 | 44,5 | 2.868,9 → 2.213,5 |
| CLI full · 10t | 3,33 | 3,80 | 33,3 | 38,0 | 2.899,2 → 2.244,9 |
| API core · 1t | 1,00 | 1,00 | 100,0 | 100,0 | 3.862,9 → 2.132,6 |
| API core · 2t | 1,87 | 1,91 | 93,3 | 95,5 | 3.871,8 → 2.140,8 |
| API core · 4t | 3,16 | 3,14 | 79,0 | 78,5 | 3.900,7 → 2.159,4 |
| API core · 8t | 4,51 | 4,69 | 56,4 | 58,7 | 3.938,7 → 2.191,6 |
| API core · 10t | 4,82 | 5,26 | 48,2 | 52,6 | 3.937,4 → 2.202,1 |
| API full · 1t | 1,00 | 1,00 | 100,0 | 100,0 | 2.657,3 → 2.017,6 |
| API full · 2t | 1,77 | 1,78 | 88,4 | 89,0 | 2.703,2 → 2.054,1 |
| API full · 4t | 2,65 | 2,65 | 66,3 | 66,3 | 2.770,9 → 2.112,6 |
| API full · 8t | 3,89 | 3,89 | 48,6 | 48,7 | 2.861,9 → 2.202,0 |
| API full · 10t | 4,31 | 4,31 | 43,1 | 43,1 | 2.886,2 → 2.233,2 |

### Reserva proporcional com índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CLI core · 1t | 10 | 73,174 → 97,321 | +36,68 [+30,25 a +37,70] | carga | 4.452,2 → 2.711,4 | −39,09 [−39,11 a −39,00] | carga |
| CLI core · 2t | 10 | 110,395 → 166,015 | +51,49 [+47,66 a +52,23] | pres. | 4.589,9 → 2.848,9 | −37,93 [−37,94 a −37,91] | pres. |
| CLI core · 4t | 10 | 112,794 → 170,170 | +51,15 [+49,76 a +52,15] | pres. | 4.612,8 → 2.866,7 | −37,86 [−37,88 a −37,84] | pres. |
| CLI core · 8t | 10 | 113,556 → 172,789 | +51,97 [+51,51 a +53,06] | pres. | 4.636,3 → 2.889,8 | −37,70 [−37,76 a −37,64] | pres. |
| CLI core · 10t | 10 | 115,600 → 176,445 | +52,59 [+51,89 a +53,04] | pres. | 4.647,2 → 2.898,8 | −37,65 [−37,70 a −37,49] | pres. |
| CLI full · 1t | 10 | 6,858 → 7,269 | +6,06 [+5,45 a +6,26] | pres. | 2.986,7 → 2.849,9 | −4,57 [−4,61 a −4,56] | pres. |
| CLI full · 2t | 10 | 12,104 → 12,914 | +6,68 [+6,09 a +7,19] | pres. | 3.037,7 → 2.893,8 | −4,70 [−4,78 a −4,61] | pres. |
| CLI full · 4t | 10 | 15,965 → 17,653 | +10,55 [+10,46 a +13,37] | pres. | 3.151,3 → 3.034,4 | −3,75 [−3,91 a −3,40] | pres. |
| CLI full · 8t | 10 | 20,898 → 24,140 | +14,35 [+13,25 a +15,45] | pres. | 3.359,7 → 3.174,0 | −5,50 [−5,86 a −4,64] | pres. |
| CLI full · 10t | 10 | 21,499 → 24,553 | +14,43 [+13,98 a +14,98] | pres. | 3.430,3 → 3.268,3 | −5,17 [−5,67 a −4,63] | pres. |
| API core · 1t | 10 | 98,762 → 136,815 | +37,62 [+32,78 a +38,83] | pres. | 4.425,1 → 2.687,9 | −39,26 [−39,27 a −39,25] | pres. |
| API core · 2t | 10 | 132,981 → 199,913 | +50,12 [+47,40 a +52,66] | pres. | 4.565,3 → 2.826,3 | −38,09 [−38,10 a −38,06] | pres. |
| API core · 4t | 10 | 134,121 → 202,196 | +51,36 [+50,30 a +52,18] | pres. | 4.590,7 → 2.844,5 | −38,04 [−38,06 a −37,99] | pres. |
| API core · 8t | 10 | 133,873 → 204,936 | +52,37 [+51,31 a +53,35] | pres. | 4.612,4 → 2.864,5 | −37,89 [−37,94 a −37,84] | pres. |
| API core · 10t | 10 | 136,134 → 206,553 | +51,83 [+51,32 a +52,70] | pres. | 4.623,0 → 2.879,3 | −37,72 [−37,76 a −37,63] | pres. |
| API full · 1t | 10 | 6,990 → 7,331 | +4,85 [+4,70 a +5,12] | pres. | 2.958,4 → 2.818,1 | −4,71 [−4,96 a −4,47] | pres. |
| API full · 2t | 10 | 12,306 → 12,897 | +4,97 [+1,00 a +5,70] | pres. | 3.010,8 → 2.873,2 | −4,57 [−4,81 a −4,28] | pres. |
| API full · 4t | 10 | 16,554 → 17,995 | +8,82 [+7,88 a +9,82] | pres. | 3.122,8 → 3.009,9 | −3,58 [−4,17 a −3,26] | pres. |
| API full · 8t | 10 | 22,582 → 25,132 | +11,30 [+11,05 a +12,31] | pres. | 3.328,0 → 3.218,0 | −3,56 [−4,12 a −2,96] | pres. |
| API full · 10t | 10 | 23,095 → 25,693 | +11,26 [+10,93 a +13,27] | pres. | 3.424,2 → 3.251,5 | −4,77 [−5,60 a −3,24] | pres. |

| Configuração | Ganho A | Ganho B | Eficiência A (%) | Eficiência B (%) | Maior RSS A → B (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| CLI core · 1t † | 1,00 | 1,00 | 100,0 | 100,0 | 4.453,0 → 2.715,2 |
| CLI core · 2t † | 1,51 | 1,71 | 75,4 | 85,3 | 4.591,7 → 2.852,3 |
| CLI core · 4t † | 1,54 | 1,75 | 38,5 | 43,7 | 4.619,2 → 2.870,6 |
| CLI core · 8t † | 1,55 | 1,78 | 19,4 | 22,2 | 4.641,9 → 2.894,9 |
| CLI core · 10t † | 1,58 | 1,81 | 15,8 | 18,1 | 4.653,8 → 2.903,8 |
| CLI full · 1t | 1,00 | 1,00 | 100,0 | 100,0 | 2.990,9 → 2.851,2 |
| CLI full · 2t | 1,76 | 1,78 | 88,2 | 88,8 | 3.038,9 → 2.896,4 |
| CLI full · 4t | 2,33 | 2,43 | 58,2 | 60,7 | 3.156,6 → 3.053,3 |
| CLI full · 8t | 3,05 | 3,32 | 38,1 | 41,5 | 3.374,2 → 3.194,0 |
| CLI full · 10t | 3,13 | 3,38 | 31,3 | 33,8 | 3.470,6 → 3.299,2 |
| API core · 1t | 1,00 | 1,00 | 100,0 | 100,0 | 4.425,9 → 2.688,0 |
| API core · 2t | 1,35 | 1,46 | 67,3 | 73,1 | 4.566,5 → 2.827,3 |
| API core · 4t | 1,36 | 1,48 | 34,0 | 36,9 | 4.597,1 → 2.850,8 |
| API core · 8t | 1,36 | 1,50 | 16,9 | 18,7 | 4.614,6 → 2.868,2 |
| API core · 10t | 1,38 | 1,51 | 13,8 | 15,1 | 4.627,3 → 2.886,6 |
| API full · 1t | 1,00 | 1,00 | 100,0 | 100,0 | 2.959,1 → 2.831,7 |
| API full · 2t | 1,76 | 1,76 | 88,0 | 88,0 | 3.017,3 → 2.888,1 |
| API full · 4t | 2,37 | 2,45 | 59,2 | 61,4 | 3.150,0 → 3.032,6 |
| API full · 8t | 3,23 | 3,43 | 40,4 | 42,9 | 3.372,2 → 3.246,4 |
| API full · 10t | 3,30 | 3,50 | 33,0 | 35,0 | 3.456,0 → 3.308,7 |

### Dependência da ordem e do período de execução

Cada par de números mostra a variação percentual mediana da medida principal. A primeira dupla separa as ordens e a segunda, a metade inicial e final da série. São diagnósticos descritivos. Carga externa é a mediana estimada de outros núcleos ocupados.

| Identificador | AB / BA | Início / fim | Carga externa | Pico de RSS A → B (MiB) |
| --- | ---: | ---: | ---: | ---: |
| `long8-00-cli-core-t4` | +35,60 / +35,89 | +35,89 / +35,39 | 0,27 | 3.923,8 → 2.177,3 |
| `long8-01-cli-full-t4` | +15,58 / +16,14 | +16,04 / +15,58 | 0,16 | 2.792,4 → 2.127,1 |
| `long8-02-api-core-t4` | +7,86 / +8,50 | +8,47 / +6,88 | 0,23 | 3.900,7 → 2.159,4 |
| `long8-03-api-full-t4` | +2,89 / +2,83 | +3,12 / +2,70 | 0,17 | 2.770,9 → 2.112,6 |
| `long8-04-cli-core-t1` | +20,82 / +20,58 | +21,24 / +19,70 | 0,28 | 3.882,0 → 2.148,8 |
| `long8-05-cli-full-t1` | +7,93 / +8,64 | +7,93 / +9,06 | 0,20 | 2.677,8 → 2.032,0 |
| `long8-06-api-core-t1` | +8,73 / +8,70 | +8,53 / +8,74 | 0,17 | 3.862,9 → 2.132,6 |
| `long8-07-api-full-t1` | +3,06 / +2,39 | +2,39 / +2,64 | 0,22 | 2.657,3 → 2.017,6 |
| `long8-08-cli-core-t8` | +41,13 / +42,38 | +41,33 / +41,26 | 0,29 | 3.958,0 → 2.212,0 |
| `long8-09-cli-full-t8` | +22,22 / +22,53 | +22,22 / +22,53 | 0,12 | 2.868,9 → 2.213,5 |
| `long8-10-api-core-t8` | +13,15 / +14,23 | +11,96 / +14,97 | 0,13 | 3.938,7 → 2.191,6 |
| `long8-11-api-full-t8` | +4,58 / +2,03 | +3,72 / +2,03 | 0,26 | 2.861,9 → 2.202,0 |
| `long8-12-cli-core-t2` | +28,88 / +26,76 | +28,88 / +26,89 | 0,25 | 3.891,4 → 2.157,5 |
| `long8-13-cli-full-t2` | +12,12 / +13,82 | +13,82 / +13,01 | 0,18 | 2.724,2 → 2.069,4 |
| `long8-14-api-core-t2` | +11,47 / +11,51 | +11,48 / +11,47 | 0,15 | 3.871,8 → 2.140,8 |
| `long8-15-api-full-t2` | +4,81 / +4,16 | +4,25 / +4,28 | 0,21 | 2.703,2 → 2.054,1 |
| `long8-16-cli-core-t10` | +45,81 / +46,56 | +48,25 / +45,81 | 0,25 | 3.959,5 → 2.220,8 |
| `long8-17-cli-full-t10` | +23,37 / +24,60 | +23,46 / +23,37 | 0,16 | 2.899,2 → 2.244,9 |
| `long8-18-api-core-t10` | +19,44 / +18,31 | +18,31 / +20,75 | 0,19 | 3.937,4 → 2.202,1 |
| `long8-19-api-full-t10` | +3,46 / +2,04 | +3,45 / +2,84 | 0,14 | 2.886,2 → 2.233,2 |
| `pri8-00-cli-core-t4` | +51,90 / +50,20 | +51,77 / +50,20 | 0,23 | 4.619,2 → 2.870,6 |
| `pri8-01-api-core-t4` | +51,37 / +51,34 | +51,37 / +51,34 | 0,15 | 4.597,1 → 2.850,8 |
| `pri8-02-api-full-t4` | +9,13 / +8,06 | +8,87 / +8,76 | 0,22 | 3.150,0 → 3.032,6 |
| `pri8-03-cli-full-t4` | +10,52 / +11,45 | +10,54 / +11,45 | 0,19 | 3.156,6 → 3.053,3 |
| `pri8-04-cli-core-t1` | +36,13 / +37,49 | +36,01 / +37,49 | 2,16 | 4.453,0 → 2.715,2 |
| `pri8-05-api-core-t1` | +38,56 / +37,61 | +37,64 / +37,61 | 0,49 | 4.425,9 → 2.688,0 |
| `pri8-06-api-full-t1` | +4,86 / +4,78 | +4,70 / +5,02 | 0,21 | 2.959,1 → 2.831,7 |
| `pri8-07-cli-full-t1` | +6,08 / +5,77 | +6,26 / +5,48 | 0,20 | 2.990,9 → 2.851,2 |
| `pri8-08-cli-core-t10` | +52,64 / +52,55 | +52,64 / +52,37 | 0,19 | 4.653,8 → 2.903,8 |
| `pri8-09-api-core-t10` | +52,69 / +51,37 | +51,37 / +52,19 | 0,26 | 4.627,3 → 2.886,6 |
| `pri8-10-api-full-t10` | +11,03 / +12,51 | +11,27 / +11,26 | 0,13 | 3.456,0 → 3.308,7 |
| `pri8-11-cli-full-t10` | +14,29 / +14,59 | +14,16 / +14,59 | 0,16 | 3.470,6 → 3.299,2 |
| `pri8-12-cli-core-t2` | +49,32 / +51,76 | +51,76 / +49,32 | 0,25 | 4.591,7 → 2.852,3 |
| `pri8-13-api-core-t2` | +51,31 / +49,59 | +50,65 / +49,59 | 0,28 | 4.566,5 → 2.827,3 |
| `pri8-14-api-full-t2` | +5,04 / +4,90 | +1,00 / +5,04 | 0,34 | 3.017,3 → 2.888,1 |
| `pri8-15-cli-full-t2` | +7,11 / +6,21 | +6,71 / +6,21 | 0,17 | 3.038,9 → 2.896,4 |
| `pri8-16-cli-core-t8` | +51,71 / +52,51 | +51,71 / +53,06 | 0,18 | 4.641,9 → 2.894,9 |
| `pri8-17-api-core-t8` | +53,35 / +51,65 | +52,67 / +52,06 | 0,14 | 4.614,6 → 2.868,2 |
| `pri8-18-api-full-t8` | +11,21 / +11,39 | +11,21 / +11,39 | 0,13 | 3.372,2 → 3.246,4 |
| `pri8-19-cli-full-t8` | +14,61 / +13,72 | +14,94 / +13,65 | 0,16 | 3.374,2 → 3.194,0 |

## Variações da carga e dos recursos

[Medições](sensibilidade/trials.csv) · [Resultados](sensibilidade/results.csv) · [Manifesto](sensibilidade/manifest.json)

Configurações medidas · 15  /  Pares válidos após aquecimento · 150  /  Tentativas descartadas · 0

### Geração do índice

| Configuração | Pares | Tempo A → B (s) | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Construção do índice · 1t | 10 | 0,726 → 0,571 | −21,30 [−21,61 a −20,64] | pres. | 418,8 → 418,6 | −0,04 [−0,05 a −0,04] | pres. |

### Reserva de textos longos sem índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CLI core · 4t | 10 | 31,447 → 41,574 | +32,43 [+31,22 a +34,38] | pres. | 3.931,3 → 2.186,4 | −44,37 [−44,39 a −44,34] | pres. |
| CLI full · 4t | 10 | 9,791 → 11,454 | +16,46 [+15,25 a +18,03] | pres. | 2.799,1 → 2.139,6 | −23,55 [−23,67 a −23,50] | pres. |
| API core · 4t | 10 | 203,079 → 218,183 | +7,46 [+6,86 a +7,84] | pres. | 3.911,5 → 2.170,3 | −44,52 [−44,54 a −44,49] | pres. |
| API full · 4t | 10 | 14,684 → 15,063 | +2,56 [+0,82 a +3,65] | pres. | 2.776,1 → 2.122,0 | −23,58 [−23,62 a −23,52] | pres. |

### Reserva de textos longos sem índice e com inventário compartilhado

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CLI core · 4t | 10 | 31,119 → 41,681 | +34,57 [+32,86 a +38,95] | pres. | 3.931,4 → 2.187,5 | −44,37 [−44,40 a −44,33] | pres. |
| CLI full · 4t | 10 | 9,845 → 11,520 | +16,95 [+16,22 a +17,29] | pres. | 2.799,1 → 2.139,3 | −23,60 [−23,65 a −23,50] | pres. |
| API core · 4t | 10 | 202,632 → 218,884 | +8,09 [+7,81 a +8,45] | pres. | 3.911,5 → 2.171,8 | −44,48 [−44,51 a −44,48] | pres. |
| API full · 4t | 10 | 14,724 → 15,087 | +1,58 [+0,27 a +4,67] | pres. | 2.775,8 → 2.122,0 | −23,55 [−23,67 a −23,49] | pres. |

### Reserva de textos longos com índice e motor reutilizado

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API core · 4t · 2 chamadas | 10 | 208,472 → 227,843 | +9,40 [+8,90 a +10,06] | pres. | 3.901,1 → 2.159,3 | −44,64 [−44,69 a −44,60] | pres. |
| API full · 4t · 2 chamadas | 10 | 14,414 → 14,867 | +3,39 [+2,73 a +4,06] | pres. | 2.782,2 → 2.123,1 | −23,67 [−23,72 a −23,60] | pres. |

### Demais 316 documentos com índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CLI core · 4t | 10 | 478,462 → 648,391 | +34,94 [+33,46 a +36,65] | pres. | 4.094,6 → 2.355,1 | −42,48 [−42,51 a −42,44] | pres. |
| CLI full · 4t | 10 | 29,037 → 30,819 | +5,21 [+4,91 a +5,81] | pres. | 3.013,2 → 2.565,7 | −14,94 [−15,06 a −14,58] | pres. |

### Quatro textos de maior comprimento com índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CLI core · 4t | 10 | 1,428 → 2,172 | +51,91 [+50,30 a +52,80] | pres. | 4.343,2 → 2.600,6 | −40,12 [−40,13 a −40,11] | pres. |
| CLI full · 4t | 10 | 0,354 → 0,418 | +18,54 [+17,70 a +19,18] | pres. | 2.916,0 → 2.557,3 | −12,31 [−12,34 a −12,28] | pres. |

### Dependência da ordem e do período de execução

Cada par de números mostra a variação percentual mediana da medida principal. A primeira dupla separa as ordens e a segunda, a metade inicial e final da série. São diagnósticos descritivos. Carga externa é a mediana estimada de outros núcleos ocupados.

| Identificador | AB / BA | Início / fim | Carga externa | Pico de RSS A → B (MiB) |
| --- | ---: | ---: | ---: | ---: |
| `cost8-00-index-core-t1` | −21,27 / −21,50 | −20,64 / −21,60 | 0,18 | 418,8 → 418,7 |
| `cost8-01-cli-core-t4` | +33,40 / +32,18 | +32,05 / +32,68 | 0,24 | 3.932,3 → 2.188,4 |
| `cost8-02-cli-full-t4` | +15,97 / +17,92 | +16,81 / +15,25 | 0,17 | 2.803,4 → 2.143,5 |
| `cost8-03-api-core-t4` | +7,60 / +7,32 | +7,84 / +7,32 | 0,15 | 3.912,0 → 2.171,6 |
| `cost8-04-api-full-t4` | +1,33 / +2,69 | +2,66 / +2,46 | 0,17 | 2.782,9 → 2.124,7 |
| `cost8-05-cli-core-t4` | +33,18 / +34,79 | +33,18 / +35,88 | 0,25 | 3.933,3 → 2.189,3 |
| `cost8-06-cli-full-t4` | +16,65 / +17,20 | +16,65 / +17,20 | 0,22 | 2.802,8 → 2.140,2 |
| `cost8-07-api-core-t4` | +7,91 / +8,27 | +7,87 / +8,40 | 0,18 | 3.913,4 → 2.172,5 |
| `cost8-08-api-full-t4` | +1,25 / +1,84 | +2,60 / +1,33 | 0,17 | 2.777,5 → 2.123,7 |
| `cost8-09-api-core-t4` | +8,90 / +10,06 | +9,23 / +9,54 | 0,14 | 3.901,9 → 2.161,4 |
| `cost8-10-api-full-t4` | +3,72 / +2,73 | +3,71 / +2,99 | 0,19 | 2.784,8 → 2.126,4 |
| `tail8-00-cli-core-t4` | +34,44 / +35,78 | +34,44 / +36,65 | 0,24 | 4.096,2 → 2.358,7 |
| `tail8-01-cli-full-t4` | +5,43 / +4,98 | +5,02 / +5,40 | 0,18 | 3.026,7 → 2.586,5 |
| `tail8-02-cli-core-t4` | +52,38 / +51,66 | +51,66 / +52,09 | 0,18 | 4.343,8 → 2.602,2 |
| `tail8-03-cli-full-t4` | +18,61 / +18,18 | +18,61 / +18,47 | 0,20 | 2.918,9 → 2.558,0 |

## Repetições por interferência de CPU

[Medições](replica/trials.csv) · [Resultados](replica/results.csv) · [Manifesto](replica/manifest.json) · [Escalabilidade](replica/scaling.csv)

Configurações medidas · 1  /  Pares válidos após aquecimento · 10  /  Tentativas descartadas · 0

### Reserva proporcional com índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| CLI core · 1t | 10 | 85,294 → 117,882 | +38,16 [+37,93 a +38,81] | pres. | 4.451,1 → 2.711,4 | −39,09 [−39,10 a −39,08] | pres. |

| Configuração | Ganho A | Ganho B | Eficiência A (%) | Eficiência B (%) | Maior RSS A → B (MiB) |
| --- | ---: | ---: | ---: | ---: | ---: |
| CLI core · 1t | 1,00 | 1,00 | 100,0 | 100,0 | 4.453,1 → 2.713,4 |

### Dependência da ordem e do período de execução

Cada par de números mostra a variação percentual mediana da medida principal. A primeira dupla separa as ordens e a segunda, a metade inicial e final da série. São diagnósticos descritivos. Carga externa é a mediana estimada de outros núcleos ocupados.

| Identificador | AB / BA | Início / fim | Carga externa | Pico de RSS A → B (MiB) |
| --- | ---: | ---: | ---: | ---: |
| `pri8r-04-cli-core-t1` | +38,27 / +38,03 | +38,27 / +38,05 | 0,21 | 4.453,1 → 2.713,4 |

## Verificação adicional A

[Medições](confirmacao-a/trials.csv) · [Resultados](confirmacao-a/results.csv) · [Manifesto](confirmacao-a/manifest.json)

Configurações medidas · 1  /  Pares válidos após aquecimento · 10  /  Tentativas descartadas · 0

### Reserva de textos longos com índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API full · 10t | 10 | 22,405 → 23,584 | +6,77 [+4,22 a +10,28] | pres. | 2.881,3 → 2.229,2 | −22,60 [−22,89 a −22,18] | pres. |

### Dependência da ordem e do período de execução

Cada par de números mostra a variação percentual mediana da medida principal. A primeira dupla separa as ordens e a segunda, a metade inicial e final da série. São diagnósticos descritivos. Carga externa é a mediana estimada de outros núcleos ocupados.

| Identificador | AB / BA | Início / fim | Carga externa | Pico de RSS A → B (MiB) |
| --- | ---: | ---: | ---: | ---: |
| `repl8a-19-api-full-t10` | +5,81 / +6,78 | +4,22 / +9,47 | 1,28 | 2.893,0 → 2.240,0 |

## Verificação adicional B

[Medições](confirmacao-b/trials.csv) · [Resultados](confirmacao-b/results.csv) · [Manifesto](confirmacao-b/manifest.json)

Configurações medidas · 1  /  Pares válidos após aquecimento · 10  /  Tentativas descartadas · 0

### Reserva de textos longos com índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API full · 10t | 10 | 21,776 → 22,530 | +3,52 [−0,48 a +6,17] | inc. | 2.877,4 → 2.226,6 | −22,60 [−22,80 a −22,36] | pres. |

### Dependência da ordem e do período de execução

Cada par de números mostra a variação percentual mediana da medida principal. A primeira dupla separa as ordens e a segunda, a metade inicial e final da série. São diagnósticos descritivos. Carga externa é a mediana estimada de outros núcleos ocupados.

| Identificador | AB / BA | Início / fim | Carga externa | Pico de RSS A → B (MiB) |
| --- | ---: | ---: | ---: | ---: |
| `repl8b-19-api-full-t10` | +3,79 / +3,24 | +6,08 / +0,45 | 1,43 | 2.881,7 → 2.228,9 |

## Verificação adicional C

[Medições](confirmacao-c/trials.csv) · [Resultados](confirmacao-c/results.csv) · [Manifesto](confirmacao-c/manifest.json)

Configurações medidas · 1  /  Pares válidos após aquecimento · 10  /  Tentativas descartadas · 0

### Reserva de textos longos com índice

| Configuração | Pares | Docs/s A → B | Δ % [IC 95%] | Decisão | RSS A → B (MiB) | Δ RSS % [IC 95%] | Decisão |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| API full · 10t | 10 | 18,618 → 18,048 | −2,74 [−9,12 a +9,39] | inc. | 2.880,9 → 2.222,2 | −22,86 [−23,04 a −22,77] | pres. |

### Dependência da ordem e do período de execução

Cada par de números mostra a variação percentual mediana da medida principal. A primeira dupla separa as ordens e a segunda, a metade inicial e final da série. São diagnósticos descritivos. Carga externa é a mediana estimada de outros núcleos ocupados.

| Identificador | AB / BA | Início / fim | Carga externa | Pico de RSS A → B (MiB) |
| --- | ---: | ---: | ---: | ---: |
| `repl8c-19-api-full-t10` | −3,16 / +9,39 | −2,32 / −3,96 | 1,86 | 2.892,9 → 2.229,8 |
