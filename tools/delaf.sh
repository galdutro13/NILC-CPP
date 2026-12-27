#!/usr/bin/env bash
# One export policy for the application and the phase-two snapshot.
# Usage: bash tools/delaf.sh DIR [all|delaf|nouns|hyp] [preferred|binary]
set -euo pipefail
umask 077
out=$1
mode=${3:-preferred}
db=${NILC_DB:-nilccppdb}
test "$mode" = preferred || test "$mode" = binary
mkdir -p "$out"
stage=$(mktemp -d "$out/.delaf.XXXXXX")
trap 'rm -rf "$stage"' EXIT

# Use byte order for the fallback and all remaining morphological ties.
# Rank within a POS only. If the preference is absent, use the first lemma.
query() {
  {
    echo 'CREATE TEMPORARY TABLE prefs (word text, pos text, lemma text, PRIMARY KEY(word,pos));'
    echo 'COPY prefs FROM STDIN;'
    if [ "$mode" = preferred ]; then
      cat tools/lemma-choices.tsv
    fi
    echo '\.'
    echo 'ANALYZE prefs;'
    cat
  } | docker exec -i "$db" psql -X -q -v ON_ERROR_STOP=1 -U cohmetrix -At -F $'\t'
}

export_part() {
  local part=$1
  {
    printf '#nilc-%s-v2\t%s\n' "$part" "$mode"
    case "$part" in
      delaf)
        query <<'SQL'
SELECT d.word,d.pos,d.lemma,
  (row_number() OVER (
    PARTITION BY d.word COLLATE "C",d.pos COLLATE "C"
    ORDER BY (p.lemma IS NOT NULL) DESC,d.lemma COLLATE "C") = 1)::int
FROM delaf_words d LEFT JOIN prefs p USING(word,pos,lemma)
ORDER BY d.word COLLATE "C",d.pos COLLATE "C",d.lemma COLLATE "C";
SQL
        ;;
      nouns)
        query <<'SQL'
SELECT DISTINCT ON (d.word COLLATE "C") d.word,d.morf
FROM delaf_nouns d LEFT JOIN prefs p USING(word,pos,lemma)
ORDER BY d.word COLLATE "C",(p.lemma IS NOT NULL) DESC,
  d.lemma COLLATE "C",d.pos COLLATE "C",d.morf COLLATE "C";
SQL
        ;;
      hyp)
        # A missing Wordnet.Br entry must not promote the next DELAF lemma.
        query <<'SQL'
WITH verbs AS (
  SELECT DISTINCT ON (d.word COLLATE "C") d.word,d.lemma
  FROM delaf_verbs d LEFT JOIN prefs p USING(word,pos,lemma)
  ORDER BY d.word COLLATE "C",(p.lemma IS NOT NULL) DESC,
    d.lemma COLLATE "C",d.pos COLLATE "C",d.tense COLLATE "C",d.person COLLATE "C"
)
SELECT v.word,h.hyper_levels FROM verbs v
JOIN hypernyms_verbs h ON h.word = v.lemma ORDER BY v.word COLLATE "C";
SQL
        ;;
      *) exit 2;;
    esac
  } > "$stage/$part.tsv"
  test "$(wc -l < "$stage/$part.tsv")" -gt 1
}

case ${2:-all} in
  all) for part in delaf nouns hyp; do export_part "$part"; done;;
  *) export_part "$2";;
esac
for table in "$stage"/*.tsv; do mv "$table" "$out/"; done
