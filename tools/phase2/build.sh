#!/usr/bin/env bash
# Reuse phase 1 resources, without touching the historical build directory.
set -eo pipefail
source tools/env.sh
export Q=${Q:-$D/phase2}
mkdir -p "$Q"/{bin,state,out,build}
cuda=${NILC_CUDA:-ON}
nvcc=${CUDACXX:-/usr/local/cuda-13.1/bin/nvcc}
host=${CUDAHOSTCXX:-/usr/bin/g++-13}
for arg in "$@"; do
  case "$arg" in
    -DNILC_CUDA=*) cuda=${arg#*=} ;;
    -DCMAKE_CUDA_COMPILER=*) nvcc=${arg#*=} ;;
    -DCMAKE_CUDA_HOST_COMPILER=*) host=${arg#*=} ;;
  esac
done
options=("-DNILC_CUDA=$cuda")
if [[ $cuda == ON ]]; then
  [[ -x "$nvcc" && -x "$host" ]] || {
    echo 'Set CUDACXX and CUDAHOSTCXX to absolute compiler paths or pass -DNILC_CUDA=OFF.' >&2
    exit 1
  }
  options+=("-DCMAKE_CUDA_COMPILER=$nvcc" "-DCMAKE_CUDA_HOST_COMPILER=$host")
  # CUDA 13.1 and recent glibc can disagree on the exception specifier
  # for rsqrt. Only adjust a private copy of the CUDA headers.
  headers="$(dirname "$(dirname "$(realpath "$nvcc")")")/include"
  math=/usr/include/x86_64-linux-gnu/bits/mathcalls.h
  if [[ -f "$math" && -f "$headers/crt/math_functions.h" ]] &&
     grep -q '(rsqrt,' "$math" &&
     grep -Eq '^extern .* rsqrtf?\((double|float) x\);$' "$headers/crt/math_functions.h"; then
    compat="$Q/build/cuda-compat"
    if [[ ! -e "$compat/crt/math_functions.h" ]]; then
      mkdir -p "$compat"
      cp -rL "$headers/." "$compat/"
      sed -i -E '/^extern .* rsqrtf?\((double|float) x\);$/s/;$/ noexcept;/' "$compat/crt/math_functions.h"
    fi
    export NVCC_PREPEND_FLAGS="-I$compat ${NVCC_PREPEND_FLAGS:-}"
    options+=("-DCMAKE_CUDA_FLAGS=-I$compat")
  fi
elif [[ $cuda != OFF ]]; then
  echo 'Use NILC_CUDA=ON or OFF.' >&2
  exit 1
fi
arrow=$("$PY" -c 'import pyarrow as pa; print(pa.get_library_dirs()[0])')
for file in "$arrow"/lib{arrow,parquet}.so.2100 "$D/lapack"/lib{lapack,blas}.so.3 "$D/kenlm-0.3.0/lm/model.hh"; do
  [[ -f "$file" ]] || { echo "Missing dependency $file" >&2; exit 1; }
done
cmake -S . -B "$Q/build" -G Ninja -DNILC_TEST_ROOT="$D" -DNETLIB="$D/lapack" \
  -DKENLM="$D/kenlm-0.3.0" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_CXX_FLAGS_RELEASE="-O3 -DNDEBUG -g1" -DARROW_HOME="$arrow" \
  "${options[@]}" "$@"
cmake --build "$Q/build" -j"${JOBS:-4}"
