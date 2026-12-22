source tools/env.sh
cmake -S . -B "$D/cpu" -G Ninja -DNETLIB="$D/lapack" -DKENLM="$D/kenlm-0.3.0" -DCMAKE_BUILD_TYPE=Release -DARROW_HOME=$("$PY" -c 'import pyarrow;print(pyarrow.get_library_dirs()[0])') -DNILC_CUDA=OFF
cmake --build "$D/cpu" -j4
export NILC_CLI="$D/cpu/nilc-cpp"
"$PY" tests/integration.py
