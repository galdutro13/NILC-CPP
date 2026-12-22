source tools/env.sh
ref /code/export.py
docker exec nilccppdb psql -U cohmetrix -At -F $'\t' -c "select word,pos,lemma from delaf_words order by word,pos,ctid" > "$D/models/delaf.tsv"
