import text_metrics as tm,sys,json,os
from text_metrics.resource_pool import rp
from nltk.parse.malt import MaltParser
from text_metrics.conf import config
os.environ['MALT_PARSER'] = config['MALT_WORKING_DIR'] + '/malt.jar'
parser=MaltParser(parser_dirname=config['MALT_WORKING_DIR'],model_filename=config['MALT_MCO'],additional_java_args=config['MALT_JAVA_ARGS'])
for line in sys.stdin:
 key,raw=json.loads(line)
 rp._unpinned_cache.clear()
 tokens=rp.tokens(tm.Text(raw))
 if not tokens:continue
 tagged=rp.dep_parser().tagger.tag_sents(tokens)
 for graph in parser.parse_tagged_sents(tagged):
  g=list(graph)[0]
  for i in sorted(g.nodes):
   row=g.nodes[i]
   if i:print(row['word'],row['tag'],row['head'],row['rel'],flush=True)
