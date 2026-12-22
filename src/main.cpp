#include <sstream>
#include <cmath>
#include "nilc/engine.hpp"
#include <arrow/api.h>
#include <arrow/io/api.h>
#include <filesystem>
#include <iostream>
#include <omp.h>
#include <parquet/arrow/reader.h>
#include <parquet/arrow/writer.h>
using namespace std;
using namespace arrow;
template <class T> T get(arrow::Result<T> r) {
  if (!r.ok())
    throw runtime_error(r.status().ToString());
  return move(r).ValueOrDie();
}
void check(Status s) {
  if (!s.ok())
    throw runtime_error(s.ToString());
}
int main(int argc, char **argv) try {
  double start = omp_get_wtime();
  std::map<string, string> args;
  for (int i = 2; i + 1 < argc; i += 2)
    args[argv[i]] = argv[i + 1];
  if (argc < 2 || string(argv[1]) != "extract" || !args.contains("--input") ||
      !args.contains("--output") || !args.contains("--models"))
    throw runtime_error(
        "extract --input FILE --output FILE --models DIR [--threads N]");
  int threads = args.contains("--threads") ? stoi(args["--threads"]) : 8;
  if (threads < 1 || threads > 32)
    throw runtime_error("threads");
  omp_set_num_threads(threads);
  vector<int> devices;
  if(args.contains("--devices")){
    istringstream input(args["--devices"]);string s;
    while(getline(input,s,',')){
      int d=stoi(s);if(d<0||to_string(d)!=s)throw invalid_argument("device");
      devices.push_back(d);
    }
    if(devices.empty())throw invalid_argument("devices");
  }
  auto profile=args.contains("--profile")?args["--profile"]:"full";
  if(profile!="full"&&profile!="core")throw invalid_argument("profile");
  nilc::Engine engine(args["--models"],devices,profile=="full"?nilc::Profile::full:nilc::Profile::core);
  auto file = get(io::ReadableFile::Open(args["--input"]));
  auto reader = get(parquet::arrow::OpenFile(file, default_memory_pool()));
  reader->set_batch_size(128);
  shared_ptr<Schema> sch;
  check(reader->GetSchema(&sch));
  vector<int> indices;
  for (auto key : {"document_id", "text"}) {
    auto idx = sch->GetFieldIndex(key);
    if (idx < 0 || sch->field(idx)->type()->id() != Type::STRING)
      throw runtime_error(key);
    indices.push_back(idx);
  }
  vector<int> groups;
  for (int i = 0; i < reader->num_row_groups(); i++)
    groups.push_back(i);
  auto stream = get(reader->GetRecordBatchReader(groups, indices));
  auto path = args["--output"];
  if (filesystem::exists(path))
    throw runtime_error("Output exists");
  auto out = get(io::FileOutputStream::Open(path + ".tmp"));
  unique_ptr<parquet::arrow::FileWriter> writer;
  long count = 0;
  while (auto batch = get(stream->Next())) {
    auto text = static_pointer_cast<StringArray>(batch->column(1));
    if (text->null_count() || batch->column(0)->null_count())
      throw runtime_error("null input");
    vector<string> texts;
    for (int i = 0; i < text->length(); i++)
      texts.push_back(text->GetString(i));
    auto results = engine.process_batch(texts);
    if (results.empty())
      continue;
    vector<shared_ptr<Array>> arrays{batch->column(0)};
    FieldVector fields{sch->field(indices[0])};
    for (auto &[name, v] : results.front()) {
      DoubleBuilder values;
      for (auto &r : results)
        if(isnan(r.at(name))&&(name.ends_with("_min")||name.ends_with("_max")))check(values.AppendNull());else check(values.Append(r.at(name)));
      arrays.push_back(get(values.Finish()));
      fields.push_back(field(name, float64()));
    }
    auto schema = arrow::schema(fields);
    if (!writer)
      writer = get(parquet::arrow::FileWriter::Open(
          *schema, default_memory_pool(), out));
    check(writer->WriteRecordBatch(
        *RecordBatch::Make(schema, results.size(), arrays)));
    count += results.size();
  }
  if (!writer)
    throw runtime_error("empty input");
  check(writer->Close());
  check(out->Close());
  filesystem::rename(path + ".tmp", path);
  double s = omp_get_wtime() - start;
  cout << count << " " << s << " " << count / s << "\n";
} catch (exception &e) {
  cerr << e.what() << "\n";
  return 1;
}
