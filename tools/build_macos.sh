#!/usr/bin/env bash
# Run in a Python environment with PyArrow 21, CMake and Ninja.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ $(uname -s) != Darwin || $(uname -m) != arm64 ]]; then
  echo 'Run from an arm64 shell on macOS.' >&2
  exit 1
fi
export D=${D:-"$PWD/build"}
mkdir -p "$D"/{state,data}
D=$(cd "$D" && pwd)
build=${BUILD_DIR:-"$D/mac"}
py=${PY:-python3}
arrow=$("$py" -c 'import platform, pyarrow as pa
if platform.machine() != "arm64" or pa.__version__.split(".")[0] != "21":
    raise SystemExit("Expected arm64 Python and pyarrow 21")
print(pa.get_library_dirs()[0])')
kenlm=${KENLM:-"$D/kenlm-0.3.0"}
if [[ -z ${KENLM:-} && ! -f "$kenlm/lm/model.hh" ]]; then
  tmp=$(mktemp -d "$D/kenlm.XXXXXXXX")
  trap 'rm -rf "$tmp"' EXIT
  curl -fsSL https://files.pythonhosted.org/packages/source/k/kenlm/kenlm-0.3.0.tar.gz -o "$tmp/src.tar.gz"
  (cd "$tmp" && echo 'c4628bb9fb63c8a6f9240035b8b037385cfc404cb72e933cf48878291edac1e8  src.tar.gz' | shasum -a 256 -c -)
  tar -xf "$tmp/src.tar.gz" -C "$tmp"
  [[ ! -e "$kenlm" ]] || { echo "Incomplete KenLM tree: $kenlm" >&2; exit 1; }
  mv "$tmp/kenlm-0.3.0" "$kenlm"
fi
prefix=$(brew --prefix)
cmake -S . -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_OSX_ARCHITECTURES=arm64 \
  -DCMAKE_PREFIX_PATH="$prefix/opt/libomp;$prefix/opt/icu4c;$prefix" \
  -DNETLIB="$prefix/opt/lapack/lib" -DKENLM="$kenlm" -DARROW_HOME="$arrow" \
  -DNILC_TEST_ROOT="$D" -DPython3_EXECUTABLE="$(command -v "$py")" "$@"
cmake --build "$build" --parallel "${JOBS:-4}"
