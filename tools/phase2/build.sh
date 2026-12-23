#!/usr/bin/env bash
# Reuse phase 1 dependencies, leave the historical binary alone.
source tools/env.sh
export Q=${Q:-$D/phase2}
mkdir -p "$Q"/{bin,state,out,build}
export NVCC_PREPEND_FLAGS="-I$D/cuda-compat"
cmake -S . -B "$Q/build" -G Ninja -DNILC_TEST_ROOT="$D" -DNETLIB="$D/lapack" \
  -DKENLM="$D/kenlm-0.3.0" -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_CXX_FLAGS_RELEASE="-O3 -DNDEBUG -g1" \
  -DARROW_HOME=$("$PY" -c 'import pyarrow;print(pyarrow.get_library_dirs()[0])') \
  -DNILC_CUDA=ON -DCMAKE_CUDA_COMPILER=/usr/local/cuda-13.1/bin/nvcc \
  -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-13 \
  -DCMAKE_CUDA_FLAGS="-I$D/cuda-compat" "$@"
cmake --build "$Q/build" -j${JOBS:-4}
