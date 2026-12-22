source tools/env.sh
docker exec nilccppdb psql -U cohmetrix -At -F $'\t' -c 'select word,morf from delaf_nouns order by word,lemma,pos,morf' > "$D/models/nouns.tsv"
ref /code/semantic.py
