source tools/env.sh
bash tools/spellings.sh
t=$S/bundle/tools
cp="$t/stanford-parser-2010-11-30/stanford-parser.jar:$D/build"
javac -cp "$cp" -d "$D/build" tools/LxExport.java
cd "$D/models"
java -XX:ActiveProcessorCount=2 -cp "$cp" edu.stanford.nlp.parser.lexparser.LxExport "$t/lxparser/cintil.ser.gz"
