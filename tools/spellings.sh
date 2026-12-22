source tools/env.sh
cp="$S/bundle/tools/stanford-parser-2010-11-30/stanford-parser.jar"
java -XX:ActiveProcessorCount=2 -cp "$cp" tools/Spellings.java "$D/models/ptb-spellings.tsv"
