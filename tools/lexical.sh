source tools/env.sh
NET=nilccppnet
docker exec nilccppdb psql -U cohmetrix -At -F $'\t' -c 'select word,freq from frequencies order by id' > "$D/models/freq.tsv"
docker exec nilccppdb psql -U cohmetrix -At -F $'\t' -c 'select word,pos,count(*) from tep_words group by word,pos' > "$D/models/tep.tsv"
docker exec nilccppdb psql -U cohmetrix -At -F $'\t' -c 'select v.word,h.hyper_levels from (select distinct on (word) word,lemma from delaf_verbs order by word,ctid) v join hypernyms_verbs h on v.lemma=h.word' > "$D/models/hyp.tsv"
ref /code/lexical.py
