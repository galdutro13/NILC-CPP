source tools/env.sh
cmake --build "$D/build" --target parser
NILC_LX=1 "$D/build/parser" "$D/models" < "$D/state/sentences" 2>"$D/data/official.lx"
"$PY" tools/lxcheck.py
