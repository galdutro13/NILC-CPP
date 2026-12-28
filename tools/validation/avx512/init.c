#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

static int run(const char *exe, int expected, int env) {
  printf("START %s repair=%d\n", exe, env);
  int status = 0;
  pid_t pid = fork();
  if (pid == 0) {
    if (env)
      setenv("NILC_CHOLESKY_REPAIR", "1", 1);
    else
      unsetenv("NILC_CHOLESKY_REPAIR");
    execl(exe, exe, NULL);
    perror("exec");
    _exit(77);
  }
  if (pid < 0 || waitpid(pid, &status, 0) != pid)
    return 1;
  printf("RESULT %s repair=%d status=%d expected=%d\n", exe, env, status,
         expected << 8);
  return !WIFEXITED(status) || WEXITSTATUS(status) != expected;
}
int main() {
  if (getpid() != 1)
    return 3;
  int console = open("/dev/console", O_RDWR);
  if (console < 0)
    return 4;
  for (int i = 0; i < 3; ++i)
    dup2(console, i);
  setbuf(stdout, NULL);
  int avx = !!__builtin_cpu_supports("avx512f");
  printf("NILC guest x86_64 AVX512F=%d BW=%d DQ=%d VL=%d\n", avx,
         !!__builtin_cpu_supports("avx512bw"),
         !!__builtin_cpu_supports("avx512dq"),
         !!__builtin_cpu_supports("avx512vl"));
  int bad = !avx;
  if (avx) {
    for (int flag = 0; flag < 2; flag++) {
      bad += run("/old", 4, flag);
      bad += run("/new", 0, flag);
    }
    bad += run("/cholesky", 0, 0);
    bad += run("/cholesky", 0, 1);
    bad += run("/householder", 0, 0);
    bad += run("/pairs", 0, 0);
  }
  printf("NILC END failures=%d\n", bad);
  for (;;)
    pause();
}
