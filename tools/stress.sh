source tools/env.sh
python3 - <<'PY' > "$D/state/stress"
import os
s=open(os.environ['D']+'/state/sentences').read().split()
for n in [60,120,200,300]:print(*s[:n])
PY
for mode in scalar packed packed scalar;do
 unset NILC_SCALAR_CKY
 if test "$mode" = scalar;then export NILC_SCALAR_CKY=1;fi
 /usr/bin/time -f "$mode %e %U %S %M" -a -o "$D/state/cky.log" env NILC_LX=1 taskset -c 2-29 "$D/build/parser" "$D/models" < "$D/state/stress" 2>"$D/state/$mode.lx"
done
cmp "$D/state/"{scalar,packed}.lx
tail -4 "$D/state/cky.log"
