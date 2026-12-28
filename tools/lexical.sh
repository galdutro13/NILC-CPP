source tools/env.sh
NET=nilccppnet
docker exec -i nilccppdb psql -X -v ON_ERROR_STOP=1 -U cohmetrix -At -F $'\t' < tools/frequencies.sql > "$D/models/freq.tsv"
docker exec nilccppdb psql -U cohmetrix -At -F $'\t' -c 'select word,pos,count(*) from tep_words group by word,pos' > "$D/models/tep.tsv"
bash tools/delaf.sh "$D/models" hyp
ref /code/lexical.py
