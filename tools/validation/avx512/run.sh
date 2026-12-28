#!/usr/bin/env bash
# Run from the repository root. The output directory must be new.
set -euo pipefail
umask 077
test "$#" = 1
test -n "$COMPILER" && test -n "$EMULATOR" || exit 2
case $1 in /*) work=$1;; *) echo 'Supply an absolute output path.' >&2; exit 2;; esac
setup=$PWD/tools/validation/avx512
candidate=${NILC_AVX_REVISION:-96b2be6bb7e4dba94a945152cf5938bf66cfe719}
[[ $candidate =~ ^[0-9a-f]{40}$ ]] || { echo 'Supply a full commit ID.' >&2; exit 2; }
git rev-parse --verify "$candidate^{commit}" >/dev/null
mkdir "$work"
mkdir "$work"/{guest,results,sources}
echo "$candidate" >"$work/revision"
for rev in 9982d77cf2c366c6fd95d9073779aee178b00011 "$candidate"; do
  dest="$work/sources/$(git rev-parse --short=7 "$rev" | cut -c1-7)"
  mkdir "$dest"
  git archive "$rev" -- src tests include | tar xf - -C "$dest"
done
# Reuse the two synthetic vectors, keeping the original SIMD implementation.
python3 - "$work/sources/repeat.cpp" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, "tools/validation")
import cholesky_lanes
prefix = '#define main check_grid\n#include "cholesky.cpp"\n#undef main\n'
control = cholesky_lanes.CONTROL.replace("if (int rc = check_grid(argc, argv)) return rc;", "")
if "check_grid" in control:
    raise ValueError("test harness changed")
Path(sys.argv[1]).write_text(prefix + control)
PY
docker run --rm --platform linux/amd64 --network none --cpus=1 --memory=1200m --memory-swap=1200m \
  -e CANDIDATE="${candidate:0:7}" \
  -v "$work/sources:/src:ro" -v "$setup:/setup:ro" -v "$work/guest:/out" \
  "$COMPILER" bash -ec '
  set -eu
  g++ --version
  gcc -O2 -static /setup/init.c -o /out/init
  for job in new old cholesky householder pairs; do
    rev=$CANDIDATE
    if [[ $job = old ]]; then rev=9982d77; fi
    cd "/src/$rev"
    case "$job" in new|old) f=/src/repeat.cpp;; *) f=tests/$job.cpp;; esac
    g++ -O3 -DNDEBUG -march=icelake-client -ffp-contract=off -fopenmp-simd \
      -std=gnu++23 -static -Isrc -Itests -Iinclude "$f" -o "/out/$job"
    objdump -d -M intel "/out/$job" | grep -c zmm
  done
  cd /out
  sha256sum init old new cholesky householder pairs >checksums
  cat checksums'
docker run --rm --network none --cpus=1 --memory=760m --memory-swap=760m \
  -v "$work/results:/out" -v "$setup:/setup:ro" -v "$work/guest:/tests:ro" \
  "$EMULATOR" timeout 6400 bash /setup/guest.sh
python3 - "$work/results/console.log" <<'PY'
from pathlib import Path
import sys
lines = Path(sys.argv[1]).read_text(errors="replace").splitlines()
scores = [s for s in lines if s.startswith("multiple ")]
expected = [f"multiple {k} score {score}" for score in ("1.0000000171142713", "1") for k in (1, 2)]
if scores != expected * 2 or "NILC END failures=0" not in lines:
    raise ValueError("guest controls disagree")
print("Verified both modes and all eight controls")
PY
