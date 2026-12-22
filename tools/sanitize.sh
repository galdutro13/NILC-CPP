source tools/env.sh
export ASAN_OPTIONS=detect_leaks=1:halt_on_error=1
export UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1
g++ -O1 -std=c++23 -march=native -ffp-contract=off -fopenmp-simd -fno-omit-frame-pointer -fsanitize=address,undefined -Isrc tests/parser.cpp -licuuc -o "$D/build/parser-check"
NILC_LX=1 "$D/build/parser-check" "$D/models" < "$D/state/sentences" 2>"$D/state/asan-official.lx"
cmp "$D/data/official.lx" "$D/state/asan-official.lx"
"$D/build/parser-check" "$D/models" < "$D/state/stress"
