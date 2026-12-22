source tools/env.sh
g++ -std=c++23 -Isrc -O3 -march=native -ffp-contract=off tests/parser.cpp -o "$D/build/parser" -licuuc
NILC_LX=1 "$D/build/parser" "$D/models" < "$D/state/sentences" 2>"$D/data/official.lx"
"$PY" tools/lxcheck.py
