#include <future>
#include <unistd.h>
#include <set>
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
  if (argc == 2 && string_view(argv[1]) == "--help") {
    cout << R"(nilc-cpp index --models DIR --output FILE
nilc-cpp extract --input FILE --output FILE --models DIR
  [--profile core|full]   core has 145 metrics, full has 152 (default)
  [--index FILE]          optional index prepared from the same models
  [--threads N]           OpenMP workers (default 8)
  [--devices 0,1]         visible CUDA devices (default CPU only)
  [--batch-size N]        1 to 8192 documents (core 8192, full 2048)
  [--prefetch 0|1]        overlap Parquet I/O (core 1, full 0)
  [--span-solver adaptive|reference]  reference solves every LSA prefix
  [--experimental-obliques mesoclisis|infinitive|both]  opt-in, default off
  [--audit 0|1]           LX diagnostics for full only
Input must be Parquet with non-null UTF-8 document_id and text columns.
Output must be a new path. Rows keep the original order.
)";
    return 0;
  }
  double start = omp_get_wtime();
  std::map<string, string> args;
  const set<string> allowed = {"--input",      "--output",     "--threads",
                               "--models",     "--profile",    "--devices",
                               "--batch-size", "--prefetch",   "--audit",
                               "--index",      "--span-solver",
                               "--experimental-obliques"};
  if (argc % 2)
    throw invalid_argument("missing option value");
  for (int i = 2; i + 1 < argc; i += 2) {
    if (!allowed.contains(argv[i]) || args.contains(argv[i]))
      throw invalid_argument(argv[i]);
    args[argv[i]] = argv[i + 1];
  }
  if (argc >= 2 && string(argv[1]) == "index") {
    if (args.size() != 2 || !args.contains("--models") ||
        !args.contains("--output"))
      throw invalid_argument("index --models DIR --output FILE");
    nilc::prepare_index(args.at("--models"), args.at("--output"));
    return 0;
  }
  if (argc < 2 || string(argv[1]) != "extract" || !args.contains("--input") ||
      !args.contains("--output") || !args.contains("--models"))
    throw runtime_error(
        "extract --input FILE --output FILE --models DIR [--threads N]");
  auto integer = [&](const string &key, int fallback) {
    if (!args.contains(key))
      return fallback;
    const auto &value = args.at(key);
    int result = stoi(value);
    if (to_string(result) != value)
      throw invalid_argument(key);
    return result;
  };
  int threads = integer("--threads", 8);
  if (threads < 1 || threads > omp_get_thread_limit() || threads > 1024)
    throw runtime_error("threads");
  omp_set_num_threads(threads);
  vector<int> devices;
  if (args.contains("--devices")) {
    istringstream input(args["--devices"]);
    string s;
    while (getline(input, s, ',')) {
      int d = stoi(s);
      if (d < 0 || to_string(d) != s)
        throw invalid_argument("device");
      devices.push_back(d);
    }
    if (devices.empty() || args["--devices"].ends_with(",") ||
        set<int>(devices.begin(), devices.end()).size() != devices.size())
      throw invalid_argument("devices");
  }
  auto profile = args.contains("--profile") ? args["--profile"] : "full";
  if (profile != "full" && profile != "core")
    throw invalid_argument("profile");
  int batchSize = integer("--batch-size", profile == "core" ? 8192 : 2048);
  if (batchSize < 1 || batchSize > 8192)
    throw invalid_argument("batch size");

  int audit = integer("--audit", 0);
  if (audit != 0 && (audit != 1 || profile != "full"))
    throw invalid_argument("audit requires full");
  int prefetch = integer("--prefetch", profile == "core" ? 1 : 0);
  if (prefetch != 0 && prefetch != 1)
    throw invalid_argument("prefetch");
  auto solver =
      args.contains("--span-solver") ? args.at("--span-solver") : "adaptive";
  if (solver != "adaptive" && solver != "reference")
    throw invalid_argument("span solver");
  auto experiment = nilc::ExperimentalObliques::off;
  if (args.contains("--experimental-obliques")) {
    const auto &mode = args.at("--experimental-obliques");
    if (mode == "mesoclisis")
      experiment = nilc::ExperimentalObliques::mesoclisis;
    else if (mode == "infinitive")
      experiment = nilc::ExperimentalObliques::infinitive;
    else if (mode == "both")
      experiment = nilc::ExperimentalObliques::both;
    else
      throw invalid_argument("experimental obliques");
    cerr << "experimental oblique_pronouns_ratio: " << mode << "\n";
  }
  nilc::Engine engine(args["--models"], devices,
                      profile == "full" ? nilc::Profile::full
                                        : nilc::Profile::core,
                      args["--index"],
                      solver == "reference" ? nilc::SpanSolver::reference
                                            : nilc::SpanSolver::adaptive,
                      experiment);
  auto file = get(io::ReadableFile::Open(args["--input"]));
  auto reader = get(parquet::arrow::OpenFile(file, default_memory_pool()));
  reader->set_batch_size(batchSize);
  double ready = omp_get_wtime();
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
  struct Pending {
    string name;
    ~Pending() {
      error_code ec;
      filesystem::remove(name, ec);
    }
  } pending{path + ".tmp." + to_string(getpid())};
  auto out = get(io::FileOutputStream::Open(pending.name));
  unique_ptr<parquet::arrow::FileWriter> writer;
  long count = 0;
  auto next = [&]() {
    return async(prefetch ? launch::async : launch::deferred,
                 [&] { return get(stream->Next()); });
  };
  auto current = next();
  double work = 0;
  future<void> writing;
  while (auto batch = current.get()) {
    current = next();
    auto text = static_pointer_cast<StringArray>(batch->column(1));
    if (text->null_count() || batch->column(0)->null_count())
      throw runtime_error("null input");
    vector<string_view> texts;
    texts.reserve(text->length());
    for (int64_t i = 0; i < text->length(); i++)
      texts.push_back(text->GetView(i));
    if (texts.empty())
      continue;
    double begin = omp_get_wtime();
    vector<nilc::Diagnostics> diagnostics;
    auto results = engine.process_dense(
        texts, profile == "full" ? &diagnostics : nullptr);
    for (size_t i = 0; i < diagnostics.size(); ++i) {
      const auto &d = diagnostics[i];
      if (d.lx_omitted || d.lx_incomplete || d.dep_incomplete)
        cerr << "syntax error row " << count + i + 1
             << " lx_limit=" << d.lx_omitted
             << " lx_incomplete=" << d.lx_incomplete
             << " dep_incomplete=" << d.dep_incomplete << "\n";
    }
    work += omp_get_wtime() - begin;
    if (writing.valid())
      writing.get();
    // Only one writer may touch the Parquet stream. Retain the ID column
    // and the compact matrix while the next group is being processed.
    auto write = [&, ids = batch->column(0), results = move(results),
                  diagnostics = move(diagnostics)] {
      vector<shared_ptr<Array>> arrays{ids};
      FieldVector fields{sch->field(indices[0])};
      size_t cols = results.names.size();
      for (size_t k = 0; k < cols; k++) {
        const auto &name = results.names[k];
        bool nullable = name.ends_with("_min") || name.ends_with("_max") ||
                        name == "lsa_span_mean" || name == "lsa_span_std";
        DoubleBuilder values;
        check(values.Reserve(results.rows));
        for (size_t j = 0; j < results.rows; j++) {
          auto x = results.values[j * cols + k];
          if ((nullable && isnan(x)) || nilc::is_query_error(x) ||
              nilc::is_syntax_error(x) || nilc::is_missing(x))
            values.UnsafeAppendNull();
          else
            values.UnsafeAppend(x);
        }
        arrays.push_back(get(values.Finish()));
        fields.push_back(field(name, float64()));
      }
      if (audit) {
        auto append = [&](const char *name, auto member) {
          UInt32Builder values;
          for (const auto &info : diagnostics)
            check(values.Append(info.*member));
          arrays.push_back(get(values.Finish()));
          fields.push_back(field(name, uint32()));
        };
        append("lx_max_tokens", &nilc::Diagnostics::lx_max_tokens);
        append("lx_omitted", &nilc::Diagnostics::lx_omitted);
        append("lx_trees", &nilc::Diagnostics::lx_trees);
      }
      auto schema = arrow::schema(fields);
      if (!writer) {
        parquet::WriterProperties::Builder properties;
        if (getenv("NILC_PLAIN"))
          properties.disable_dictionary();
        writer = get(parquet::arrow::FileWriter::Open(
            *schema, default_memory_pool(), out, properties.build()));
      }
      check(writer->WriteRecordBatch(
          *RecordBatch::Make(schema, results.rows, arrays)));
    };
    if (prefetch)
      writing = async(launch::async, move(write));
    else
      write();
    count += texts.size();
    if (getenv("NILC_TIMING"))
      cerr << "progress " << count << " " << omp_get_wtime() - start << "\n";
  }
  if (writing.valid())
    writing.get();
  if (!writer)
    throw runtime_error("empty input");
  check(writer->Close());
  check(out->Close());
  filesystem::create_hard_link(pending.name, path);
  double s = omp_get_wtime() - start;
  if (getenv("NILC_TIMING"))
    cerr << "startup=" << ready - start << " batch_work=" << work
         << " other=" << s - work - (ready - start) << "\n";
  cout << count << " " << s << " " << count / s << "\n";
} catch (exception &e) {
  cerr << e.what() << "\n";
  return 1;
}
