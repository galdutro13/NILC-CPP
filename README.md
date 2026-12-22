# NILC-CPP

Implementação incremental em C++23 das métricas locais do NILC-Metrix. A referência é o perfil `no_palavras_metrics` do checkout 5416e430747530e0054a45259329a306d37c8b69. O catálogo em reports/catalog.csv separa as 152 métricas locais das 48 dependentes do PALAVRAS. O perfil compilado está em tools/profile. Não usar resultados parciais como substituto integral.

## Ambiente desta campanha

Executar da raiz em Linux x86-64. Ajustar D (scratch privado), S (checkout nilc e bundle) e P (PoC com .venv) em variáveis de ambiente. O build usa CMake, Ninja, GCC 15, OpenMP, ICU, PCRE2, json-c e as bibliotecas nativas Arrow/Parquet 21 do PyArrow. Recompilar na máquina de destino devido a -march=native. O executável não invoca Python nem banco. Não versionar textos, resultados individuais ou modelos.

```bash
source tools/env.sh
bash tools/build.sh
# Preparação offline, uma única vez, com imagens Docker locais
bash tools/db.sh
bash tools/resources.sh
bash tools/lexical.sh
"$PY" tools/sample.py
bash tools/oracle.sh official
bash tools/oracle.sh dev "$(cat tools/profile)" 12
bash tools/test.sh official dev
docker stop nilccppdb
```

Para extração, o Parquet deve ter document_id e text UTF-8 não nulos. Use um caminho novo por partição. A ordem é preservada e a saída só é publicada após fechar o Parquet. A API está em include/nilc/engine.hpp. O modo NILC_TRACE grava tokens em stderr e deve ficar restrito ao scratch privado com um único thread.

```bash
source tools/env.sh
"$D/build/nilc-cpp" extract --models "$D/models" --input "$D/data/dev.parquet" --output "$D/data/example.parquet" --threads 16
```

## Protocolo

1. Congelar versões, dados e referência. Validar as 12 entradas oficiais pareadas. Registrar erros da referência em separado.
2. Comparar intermediários, depois todas as saídas por documento e métrica. Igualdade após arredondamento oficial a cinco casas. Nenhum epsilon adicional. NaN deve coincidir com NaN. Onde a chamada isolada levanta ValueError em extremos vazios, registrar nulo no Parquet e contabilizar à parte.
3. Expandir a cobertura por dependência. Usar dev e edge no diagnóstico. Confirm passou a ser conjunto de regressão após diagnóstico de Unicode. Reservar reserve para teste independente.
4. Medir paralelismo, lotes, memória e E/S com a mesma carga e perfil. Validar CUDA separadamente em dispositivos livres. Não extrapolar desempenho de um subconjunto para o perfil integral.
5. Registrar cada marco em reports/progress.tsv, resultados agregados em reports e artefatos privados em D. Verificar hashes em reports/folds.txt antes de retomar. A primeira coluna do diário é UTC, a segunda é o tempo acumulado em segundos. Ao retomar após pausa, ajustar D/state/start para o instante atual menos o tempo já debitado. Limite de 172800 s.
