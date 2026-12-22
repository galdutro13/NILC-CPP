import opennlp.model.*;
import opennlp.tools.postag.*;
import java.io.*;
import java.util.*;
import java.util.zip.*;
class MaltExport {
 static Object field(Object o,String key)throws Exception{
  var f=o.getClass().getDeclaredField(key);f.setAccessible(true);return f.get(o);
 }
 static Object read(ZipFile file,String suffix)throws Exception{
  var entry=file.stream().filter(e->e.getName().endsWith(suffix)).findFirst().get();
  try(var input=new ObjectInputStream(file.getInputStream(entry))){return input.readObject();}
 }
 public static void main(String[] args)throws Exception{
  var model=new POSModel(new File(args[0]));
  var params=model.getPosModel().getDataStructures();
  var features=(IndexHashTable<String>)params[1];
  var tags=(String[])params[2];
  var ctx=(Context[])params[0];
  System.out.println(Arrays.toString(tags)+" "+params[3]+" "+params[4]);
  var gen=model.getFactory().getPOSContextGenerator();
  String[] words={"O","senhor","foi","para","São","Paulo","."};
  var labels=new POSTaggerME(model).tag(words);
  for(int i=0;i<words.length;i++)System.out.println(labels[i]+Arrays.toString(gen.getContext(i,words,labels,null)));
  try(var f=new PrintWriter("univ.tsv")){
   f.println(String.join(" ",tags));
   for(String s:features.toArray(new String[features.size()])){
    var c=ctx[features.get(s)];
    f.print(s+"\t");
    for(int i=0;i<c.getOutcomes().length;i++)f.print(c.getOutcomes()[i]+" "+c.getParameters()[i]+" ");
    f.println();
   }
  }
  try(var zip=new ZipFile(args[1]);var f=new PrintWriter("malt.tsv")){
   var classifier=read(zip,".moo");
   var map=(Map<Long,Integer>)field(read(zip,".map"),"map");
   var weights=(double[][])field(classifier,"w");
   int[] order=(int[])field(classifier,"labels");
   for(int i:order)f.print(i+" ");f.println();
   for(var row:map.entrySet()){
    int id=row.getValue()-1;
    if(id<0||id>=weights.length||weights[id]==null)continue;
    long key=row.getKey();
    f.print((key>>>48)+" "+(key&0xffffffffffffL)+" "+id);
    for(double w:weights[id])f.print(" "+w);
    f.println();
   }
  }
 }
}
