#include <unicode/unistr.h>
#include <bits/stdc++.h>
using namespace std;
using Result=map<string,double>;
struct Mean{double n{},sum{};void add(double x){sum+=x;n++;}double value(){return n?sum/n:0;}};
double avg(const vector<double>& v){return 0;} double deviation(const vector<double>& v){return 0;}
#include "lx.hpp"
int main(int argc,char** argv){
 LX parser;parser.load(argv[1]);
 string line;
 while(getline(cin,line)){
  istringstream s(line);string w;vector<string> tokens;
  while(s>>w)tokens.push_back(w);
  Syntax x;x.add(parser.parse(tokens));
 }
}
