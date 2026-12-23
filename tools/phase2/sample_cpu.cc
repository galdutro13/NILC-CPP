// Optional Linux/x86-64 sampler for our own benchmark process. Build as
// an LD_PRELOAD library. CPU-time samples are diagnostic only.
#include <atomic>
#include <cstdint>
#include <cstdlib>
#include <fcntl.h>
#include <fstream>
#include <signal.h>
#include <sys/time.h>
#include <ucontext.h>
#include <unistd.h>
namespace {
constexpr size_t capacity = 1 << 23;
std::atomic_uint used{};
static_assert(std::atomic_uint::is_always_lock_free);
uintptr_t samples[capacity];
void sample(int, siginfo_t *, void *raw) {
  unsigned n = used.fetch_add(1, std::memory_order_relaxed);
  if (n < capacity)
    samples[n] = static_cast<ucontext_t *>(raw)->uc_mcontext.gregs[REG_RIP];
}
struct Run {
  const char *path = std::getenv("NILC_SAMPLE");
  Run() {
    if (!path)
      return;
    struct sigaction sa{};
    sa.sa_flags = SA_SIGINFO | SA_RESTART;
    sa.sa_sigaction = sample;
    sigemptyset(&sa.sa_mask);
    struct itimerval timer{{0, 1000}, {0, 1000}};
    if (sigaction(SIGPROF, &sa, nullptr) ||
        setitimer(ITIMER_PROF, &timer, nullptr))
      std::abort();
  }
  ~Run() {
    if (!path)
      return;
    struct itimerval timer{};
    setitimer(ITIMER_PROF, &timer, nullptr);
    unsigned n = std::min<unsigned>(capacity, used);
    std::ofstream(path, std::ios::binary)
        .write(reinterpret_cast<char *>(samples), n * sizeof(uintptr_t));
    std::ofstream(std::string(path) + ".maps")
        << std::ifstream("/proc/self/maps").rdbuf();
  }
};
Run active;
} // namespace
