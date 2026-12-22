package edu.stanford.nlp.parser.lexparser;
import edu.stanford.nlp.util.Numberer;
import edu.stanford.nlp.ling.Word;
import java.util.*;
class LxTrace{
 public static void main(String[] args)throws Exception{
  var data=LexicalizedParser.getParserDataFromSerializedFile(args[0]);
  var parser=new LexicalizedParser(data);
  var words=new ArrayList<Word>();
  for(int i=1;i<args.length;i++)words.add(new Word(args[i]));
  parser.parse(words);
  System.out.println(parser.getBestParse());
  var b=(BiLexPCFGParser)parser.bparser;
  System.out.println("score "+b.getBestScore());
  for(int i=0;i<words.size();i++){
   System.out.print(words.get(i)+" ");
   for(int j=0;j<224;j++){
    float x=parser.pparser.iScore[i][i+1][j];
    if(Float.isFinite(x)&&!Numberer.getGlobalNumberer("states").object(j).toString().contains("^"))
     System.out.print(j+"="+x+" ");
   }
   System.out.println();
  }
 }
}
