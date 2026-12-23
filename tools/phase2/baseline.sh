#!/usr/bin/env bash
# Rebuild the original CLI from its pinned Git tree in a separate work area.
# Never modify the current checkout or replace the frozen binary.
set -eo pipefail
source tools/env.sh
export Q=${Q:-$D/phase2}
revision=c5ac1684b2584c2fe7d85ee14d5cec5bba1c8f31
root="$Q/baseline-build"
script="$PWD/tools/phase2/build.sh"
mkdir -p "$Q/bin" "$Q/state"
if [[ -e $Q/bin/baseline ]]; then
    echo "Using existing binary. Check its digest against the campaign." >&2
    sha256sum "$Q/bin/baseline"
    exit 0
fi
git rev-parse --verify "$revision^{commit}" >/dev/null
mkdir -p "$root"
if [[ ! -d "$root/src" ]]; then
    tmp=$(mktemp -d "$root/.src.XXXXXXXX")
    git archive "$revision" CMakeLists.txt include src tests tools | tar -x -C "$tmp"
    mv -T "$tmp" "$root/src"
fi
(
    cd "$root/src"
    Q="$root" bash "$script" -DBUILD_TESTING=OFF \
      -DCMAKE_CXX_FLAGS_RELEASE="-O3 -DNDEBUG" "$@"
)
ln "$root/build/nilc-cpp" "$Q/bin/baseline"
sha256sum "$Q/bin/baseline"
