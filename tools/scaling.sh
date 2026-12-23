source tools/env.sh
# Short trials include startup. Keep them separate from long throughput trials.
test -s "$D/data/validation.ref"
test "$(wc -l < "$D/data/validation.ref")" -eq 5000
"$PY" tools/scale.py scaleCore --size 5000 --repeat 3 --profiles core --batches 2048 --prefetch 0
"$PY" tools/scale.py scaleFull --size 256 --repeat 3 --profiles full --threads 1 2 4 8 12 16 28 --batches 2048 --prefetch 0
"$PY" tools/scale.py longFull --size 5000 --repeat 3 --profiles full --threads 12 16 28 --batches 2048 --prefetch 0
