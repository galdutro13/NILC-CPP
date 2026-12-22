source tools/env.sh
python3 - <<'PY' > "$D/state/sentences"
import json,os
for k,t,l in map(json.loads,open(os.environ["D"]+'/data/official.trees')):
 for x in t: print(*x)
PY
cd "$S/bundle/tools"
java -XX:ActiveProcessorCount=3 -Xmx500m -cp stanford-parser-2010-11-30/stanford-parser.jar edu.stanford.nlp.parser.lexparser.LexicalizedParser -verbose -sentences newline -outputFormat oneline -uwModel edu.stanford.nlp.parser.lexparser.BaseUnknownWordModel lxparser/cintil.ser.gz "$D/state/sentences" >"$D/state/lxverbose" 2>&1
