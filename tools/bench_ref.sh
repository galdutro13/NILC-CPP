source tools/env.sh
f=$1
workers=$2
tag="$f.full.$workers.$(date +%s)"
/usr/bin/time -f '%e %M %U %S' -o "$D/state/$tag.time" bash tools/oracle.sh "$f" full "$workers" "$tag"
printf '%s %s %s ' "$tag" "$workers" "$(wc -l < "$D/data/$tag.ref")" >> reports/reference.txt
cat "$D/state/$tag.time" >> reports/reference.txt
