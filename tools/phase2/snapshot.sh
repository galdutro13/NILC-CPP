#!/usr/bin/env bash
# Prepare a separate copy of the resources for the original after VACUUM.
# Keep the phase-one resources and the reference database untouched here.
set -eo pipefail
source tools/env.sh
export Q=${Q:-$D/phase2}
out=$Q/models-vacuum
mkdir "$out"
for file in "$D"/models/*; do
  case "${file##*/}" in delaf.tsv|hyp.tsv|nouns.tsv|freq.tsv|core.idx) continue;; esac
  ln -s "$file" "$out/"
done
query() {
  docker exec "${NILC_DB:-nilccppdb}" psql -v ON_ERROR_STOP=1 -U cohmetrix -At -F $'\t' -c "$1"
}
query "$(cat tools/frequencies.sql)" > "$out/freq.tsv"
# Both paths must apply exactly the same policy, independently of heap order.
bash tools/delaf.sh "$out" all "${NILC_LEMMA_POLICY:-preferred}"
(cd "$out" && sha256sum delaf.tsv hyp.tsv nouns.tsv freq.tsv)
