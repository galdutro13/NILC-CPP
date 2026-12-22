package edu.stanford.nlp.parser.lexparser;
import edu.stanford.nlp.util.Numberer;
import java.io.*;
import java.util.*;
class LxExport {
 public static void main(String[] args)throws Exception{
  var lexer=Class.forName("edu.stanford.nlp.process.PTBLexer");
  try(var out=new DataOutputStream(new BufferedOutputStream(new FileOutputStream("ptb.bin")))){
   for(var name:new String[]{"ZZ_CMAP","ZZ_ACTION","ZZ_ROWMAP","ZZ_TRANS","ZZ_ATTRIBUTE"}){
    var field=lexer.getDeclaredField(name);field.setAccessible(true);Object buffer=field.get(null);
    int n=java.lang.reflect.Array.getLength(buffer);
    out.writeInt(Integer.reverseBytes(n));
    for(int i=0;i<n;i++)out.writeInt(Integer.reverseBytes(java.lang.reflect.Array.getInt(buffer,i)));
   }
  }
  ParserData data=LexicalizedParser.getParserDataFromSerializedFile(args[0]);
  var parser=new LexicalizedParser(data);
  var dg=(MLEDependencyGrammar)data.dg;
  var states=Numberer.getGlobalNumberer("states");
  var words=Numberer.getGlobalNumberer("words");
  var tags=Numberer.getGlobalNumberer("tags");
  System.err.println(states.total()+" "+words.total()+" "+tags.total()+" "+data.lex.getUnknownWordModel().getClass());
  try(var out=new PrintWriter("lx.model")){
   out.println(dg.smooth_aT_hTWd+" "+dg.smooth_aTW_hTWd+" "+dg.smooth_stop+" "+dg.interp);
   for(int i=0;i<states.total();i++)out.println("S "+i+" "+states.object(i));
   for(var r:data.bg.rules())out.println("B "+r.parent+" "+r.leftChild+" "+r.rightChild+" "+r.score);
   for(var r:data.ug.rules())out.println("U "+r.parent+" "+r.child+" "+r.score);
   for(int w=0;w<words.total();w++){
     String word=(String)words.object(w);
     out.println("W "+w+" "+word);
     for(int j=0;j<tags.total();j++){
       int state=states.number(tags.object(j));
       var tw=new IntTaggedWord(w,j);
       float score=data.lex.score(tw,1);
       if(Float.isFinite(score))out.println("F "+w+" "+state+" "+score);
     }
     for(var it=data.lex.ruleIteratorByWord(w,0);it.hasNext();){
       IntTaggedWord t=it.next();
       int state=states.number(tags.object(t.tag));
       int tag=dg.tagBin(t.tag);
       float a=data.lex.score(t,0),b=data.lex.score(t,1);
       if(!Float.isFinite(a)&&!Float.isFinite(b))continue;
       out.print("T "+w+" "+state+" "+tag+" "+a+" "+b);
       for(boolean dir:new boolean[]{false,true})for(int d:new int[]{0,1,2,6,11})
         out.print(" "+dg.scoreTB(w,tag,-2,-2,dir,d));
       out.println();
     }
   }
   for(var k:dg.argCounter.keySet())
    out.println("C "+k.head.word+" "+k.head.tag+" "+k.arg.word+" "+k.arg.tag+" "+(k.leftHeaded?1:0)+" "+k.distance+" "+dg.argCounter.getCount(k));
  }
 }
}
