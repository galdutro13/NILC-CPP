source tools/env.sh
docker network inspect nilccppnet >/dev/null 2>&1 || docker network create --internal nilccppnet
docker run --name nilccppdb --rm -d --network nilccppnet --network-alias pgs_cohmetrix --cpuset-cpus=0,1 --memory=4g --tmpfs /var/lib/postgresql/data:rw,size=3g -e POSTGRES_USER=cohmetrix -e POSTGRES_PASSWORD=cohmetrix postgres@sha256:ecbbbb0453093dc78b6b392958709fe7a7c631c1e860f0123ef4938c2c5246ea
until docker exec nilccppdb pg_isready -h localhost -U cohmetrix;do sleep 1;done
docker exec -i nilccppdb pg_restore --no-owner --no-acl -U cohmetrix -d cohmetrix < "$S/bundle/tools/postgres/cohmetrix_pt_br" || test "$(docker exec nilccppdb psql -U cohmetrix -Atc 'select count(*) from frequencies')" = 724932
# The original issues LIMIT 1 without ordering for ambiguous forms. Finish
# maintenance before running the oracle to avoid a plan change mid-campaign.
docker exec nilccppdb psql -v ON_ERROR_STOP=1 -U cohmetrix -c 'VACUUM ANALYZE delaf_words, delaf_nouns, delaf_verbs'
