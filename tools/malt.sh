source tools/env.sh
t=$S/bundle/tools
m=$t/maltparser-1.8.1
cp="$t/apache-opennlp-1.5.3/lib/*:$m/malt.jar:$m/lib/*:$D/build"
javac -cp "$cp" -d "$D/build" tools/MaltExport.java
cd "$D/models"
java -XX:ActiveProcessorCount=2 -cp "$cp" MaltExport "$t/pt_br_universal-pos-maxent.bin" "$m/ptmalt.linear-1.8.1.mco"
unzip -p "$m/ptmalt.linear-1.8.1.mco" '*/symboltables.sym' > malt.sym
