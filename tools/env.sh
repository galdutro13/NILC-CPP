set -eu
umask 077
export D=${D:-/scratch/user/gregassagraf/nilc-cpp}
export S=${S:-/scratch/user/gregassagraf/poc_mestrado/nilc_metrix_comparison}
export P=${P:-$(realpath ../poc_mestrado)}
export N=$S/nilc
export IMG=sidleal/nilcmetrix@sha256:b0d2e46834ee8fb56200648aa69f881f1e63f9cc7168de22617cd566bf456f65
export PY=${PY:-$P/.venv/bin/python}
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p "$D"/{state,build,data,models}
ref(){
 docker run --rm ${RUNNAME:+--name "$RUNNAME"} -i --network "${NET:-none}" --cpuset-cpus="${NILC_REF_CPUS:-2-29}" --memory=76g --memory-swap=76g -e OPENBLAS_NUM_THREADS=1 -e OMP_NUM_THREADS=1 -e PYTHONWARNINGS=ignore -e PYTHONHASHSEED=42 -e PYTHONPATH=/opt/text_metrics -e PYTHONDONTWRITEBYTECODE=1 -v "$N/text_metrics:/opt/text_metrics/text_metrics:ro" -v "$PWD/tools:/code:ro" -v "$D:/work" --entrypoint python3 "$IMG" "$@"
}
