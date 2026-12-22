// Instrument the standalone parser only. Each row includes setup, CKY inside,
// PCFG outside, dependency scores, agenda and reconstruction respectively.
struct ParserTimer {
  using Clock = chrono::steady_clock;
  Clock::time_point start = Clock::now();
  bool active = getenv("NILC_LX_PROFILE");
  array<double, 6> elapsed{};
  int positions = 0;
  int stage = 0;
  void advance(int next) {
    if (!active)
      return;
    auto now = Clock::now();
    elapsed[stage] += chrono::duration<double>(now - start).count();
    start = now;
    stage = next;
  }
  ~ParserTimer() {
    if (!active)
      return;
    advance(0);
    cerr << positions;
    for (double value : elapsed)
      cerr << " " << value;
    cerr << "\n";
  }
};
#define NILC_PARSER_TIMER
