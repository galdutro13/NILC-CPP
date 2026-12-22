set -o pipefail
source tools/env.sh
IFS=, read -ra devices <<< "$1"
for device in "${devices[@]}"; do
 [[ $device =~ ^[0-9]+$ ]]
 usage=$(nvidia-smi -i "$device" --query-gpu=memory.used,utilization.gpu --format=csv,noheader,nounits)
 IFS=, read -r mem util <<< "$usage"
 if (( mem>512 || util>0 ));then echo "GPU $device busy";exit 77;fi
done
output=$(bash tools/bench.sh "$2" "${3:-full}" "${4:-8}" --devices "$1" --prefetch 1)
"$PY" tools/metrics.py "${5:-$2}.ref" "$(basename "$output")" "$2-gpu-${1//,/-}"
