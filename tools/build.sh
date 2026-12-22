source tools/env.sh
cmake -B "$D/build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DARROW_HOME=$("$PY" -c 'import pyarrow;print(pyarrow.get_library_dirs()[0])') "$@"
cmake --build "$D/build" -j4
