source tools/env.sh
cuda=/usr/local/cuda-13.1
# Local header copy only. glibc declares rsqrt and rsqrtf noexcept.
mkdir -p "$D/cuda-compat"
cp -rL "$cuda/include/." "$D/cuda-compat/"
sed -i -E '/^extern .* rsqrtf?\((double|float) x\);$/s/;$/ noexcept;/' "$D/cuda-compat/crt/math_functions.h"
export NVCC_PREPEND_FLAGS="-I$D/cuda-compat"
bash tools/build.sh -DNILC_CUDA=ON -DCMAKE_CUDA_COMPILER="$cuda/bin/nvcc" -DCMAKE_CUDA_HOST_COMPILER=/usr/bin/g++-13 -DCMAKE_CUDA_FLAGS="-I$D/cuda-compat"
