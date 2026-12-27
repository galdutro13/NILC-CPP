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
  docker exec nilccppdb psql -v ON_ERROR_STOP=1 -U cohmetrix -At -F $'\t' -c "$1"
}
query "$(cat tools/frequencies.sql)" > "$out/freq.tsv"
query 'select word,pos,lemma from delaf_words order by word,lemma,pos' > "$out/delaf.tsv"
query 'select word,morf from delaf_nouns order by word,lemma,pos,morf' > "$out/nouns.tsv"
query 'select v.word,h.hyper_levels from (select distinct on (word) word,lemma from delaf_verbs order by word,tense,pos,lemma,person) v join hypernyms_verbs h on v.lemma=h.word order by v.word' > "$out/hyp.tsv"
# Test the actual LIMIT 1 access path against the captured order for all
# ambiguous keys. Restore/analyze conditions and PostgreSQL versions matter.
check_first() {
  local table=$1 group=$2 predicate=$3 item=$4 sort=$5
  local row
  row=$(query "with cases as (select $group from $table group by $group having count(distinct $item)>1)
    select count(*),sum(length(got.payload)),count(*) filter(where got.x is distinct from wanted.x)
    from cases a
    cross join lateral (select t.$item as x,row(t.*)::text as payload from $table t where $predicate limit 1) got
    cross join lateral (select t.$item as x from $table t where $predicate order by $sort limit 1) wanted")
  echo "$table ($group)" "$(cut -f1,3 <<<"$row")"
  test "${row##*$'\t'}" = 0
}
check_first delaf_words word 't.word=a.word' lemma 't.lemma,t.pos'
check_first delaf_words word,pos 't.word=a.word and t.pos=a.pos' lemma t.lemma
check_first delaf_nouns word 't.word=a.word' morf 't.lemma,t.pos,t.morf'
check_first delaf_verbs word 't.word=a.word' lemma 't.tense,t.pos,t.lemma,t.person'
(cd "$out" && sha256sum delaf.tsv hyp.tsv nouns.tsv)
