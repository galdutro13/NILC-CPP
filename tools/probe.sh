source tools/env.sh
tag=$1
mode=$2
if [[ $mode == prepare ]];then
 "$PY" - "$tag" <<'PY'
import os,json,sys,pathlib
d=pathlib.Path(os.environ['D'])
with (d/'state'/(sys.argv[1]+'.in')).open('w') as f:
 for _,sentences,trees in map(json.loads,(d/'data'/(sys.argv[1]+'.trees')).open()):
  for s in sentences:
   print(*s,file=f)
PY
 exit
fi
shift 2
/usr/bin/time -f "$tag $mode %e %U %S %M" -a -o "$D/state/probe.log" taskset -c 2-29 env NILC_LX=1 "$@" "$D/build/parser" "$D/models" < "$D/state/$tag.in" 2>"$D/state/$tag.$mode.lx"
if [[ $mode != control ]];then cmp "$D/state/$tag."{control,$mode}.lx;fi
tail -1 "$D/state/probe.log"
