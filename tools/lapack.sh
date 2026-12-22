source tools/env.sh
mkdir -p "$D/lapack"
for lib in blas lapack; do
 docker run --rm --network none --entrypoint cat "$IMG" "/usr/lib/x86_64-linux-gnu/$lib/lib$lib.so.3.12.0" > "$D/lapack/lib$lib.so.3"
done
