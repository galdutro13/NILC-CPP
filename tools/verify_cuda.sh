source tools/env.sh
for gpu in 0 1 2 3;do
  read -r mem util < <(nvidia-smi -i "$gpu" --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits |tr -d ',')
  if ((mem>512 || util>0));then exit 77;fi
done
file=$(bash tools/bench.sh holdout full 28 --devices 0,1,2,3 --audit 1)
"$PY" - "$file" <<'PY'
import sys,os,pathlib,pyarrow.parquet as pq,pyarrow.compute as pc
a=pq.read_table(sys.argv[1])
b=pq.read_table((pathlib.Path(os.environ['D'])/'state/holdout.release.out').read_text().strip())
assert a.schema==b.schema and a.num_rows==b.num_rows==5000
for k in a.column_names:
 x,y=a[k],b[k]
 if x.equals(y):continue
 assert pc.is_null(x).equals(pc.is_null(y)),k
 assert pc.all(pc.or_(pc.equal(x,y),pc.and_(pc.is_nan(x),pc.is_nan(y)))).as_py(),k
print(pathlib.Path(sys.argv[1]).stem,'CPU CUDA parity',a.num_rows,a.num_columns-4)
PY
