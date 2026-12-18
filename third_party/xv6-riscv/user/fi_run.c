// FaultLens user-space driver.
//
// Usage:
//   fi_run ping
//   fi_run stats
//   fi_run reset
//   fi_run run <alloc|file|pipe|mixed> <model> <point> <rate> <seed> [iters]
#include "kernel/types.h"
#include "kernel/stat.h"
#include "kernel/fcntl.h"
#include "kernel/fi.h"
#include "user/user.h"

static struct fi_stats st;
// 0 = ok, 1 = sbrk failure changed the break, 2 = fork failure left a child.
static int contract_code;

static int
do_arm(int model, int point, int rate, uint64 seed)
{
  return fi(FI_OP_ARM, FI_MAGIC, (uint64)model, (uint64)point,
            (uint64)rate, seed);
}

static int
do_reset(void)
{
  return fi(FI_OP_RESET, FI_MAGIC, 0, 0, 0, 0);
}

static int
do_stats(void)
{
  return fi(FI_OP_STATS, (uint64)&st, (uint64)sizeof(st), 0, 0, 0);
}

static int
do_hold(int n)
{
  return fi(FI_OP_HOLD, FI_MAGIC, (uint64)n, 0, 0, 0);
}

static int
do_release(void)
{
  return fi(FI_OP_RELEASE, FI_MAGIC, 0, 0, 0, 0);
}

static void
print_summary(void)
{
  long leak;
  const char *outcome;
  int first;

  leak = (long)st.kalloc_pages - (long)st.kalloc_base;
  outcome = "RECOVERED";
  if (leak != 0)
    outcome = "LEAK";
  else if (contract_code != 0)
    outcome = "CONTRACT";

  printf("FI_SUMMARY outcome=%s model=%d point=%d rate=1/%d seed=%ld injections=%ld eps=",
         outcome, st.model, st.point, st.rate, st.seed, st.injections);
  first = 1;
  for (int i = 1; i < EP_MAX; i++) {
    if (st.ep_bitmap & (1UL << i)) {
      if (!first)
        printf(",");
      printf("%d", i);
      first = 0;
    }
  }
  if (first)
    printf("none");
  printf(" leak=%ld contract=%d bget_waits=%ld\n", leak, contract_code,
         st.bget_waits);
}

static void
print_stats(void)
{
  if (do_stats() < 0) {
    printf("FI_STATS_FAIL\n");
    do_reset();
    return;
  }
  // Disarm before printing: the printf write path itself performs a copyin,
  // which must not be faulted after the workload has finished.
  do_reset();

  // One-line human summary for the teaching CLI.  FI_RESULT remains the
  // machine-readable record used by the host campaign runner.
  if (st.model != 0)
    print_summary();

  printf("FI_RESULT {\"model\":%d,\"point\":%d,\"rate\":%d,\"seed\":%ld,"
         "\"seq\":%ld,\"injections\":%ld,\"ep_bitmap\":%ld,"
         "\"kalloc_pages\":%ld,\"kalloc_base\":%ld,\"disk_errors\":%ld,"
         "\"contract_code\":%d,\"bget_waits\":%ld}\n",
         st.model, st.point, st.rate, st.seed, st.seq, st.injections,
         st.ep_bitmap, st.kalloc_pages, st.kalloc_base, st.disk_errors,
         contract_code, st.bget_waits);
}

static void
workload_alloc(int iters)
{
  int total = 0;

  for (int i = 0; i < iters; i++) {
    int pid = fork();
    if (pid == 0)
      exit(0);
    if (pid > 0) {
      if (wait(0) < 0 && contract_code == 0)
        contract_code = 2;
    } else {
      // A failed fork must not leave a waitable child behind.
      if (wait(0) != -1 && contract_code == 0)
        contract_code = 2;
    }

    char *before = sbrk(0);
    char *p = sbrk(4096);
    if (p == SBRK_ERROR) {
      // A failed sbrk must not change the program break.
      if (sbrk(0) != before && contract_code == 0)
        contract_code = 1;
    } else {
      total += 4096;
    }
  }

  if (total > 0)
    sbrk(-total);
}

static void
workload_file(int iters)
{
  for (int i = 0; i < iters; i++) {
    int fd = open("fi_tmp", O_CREATE | O_RDWR);
    if (fd < 0)
      continue;
    write(fd, "x", 1);
    close(fd);

    fd = open("fi_tmp", O_RDONLY);
    if (fd >= 0) {
      char c;
      read(fd, &c, 1);
      close(fd);
    }
    unlink("fi_tmp");
  }
}

static void
workload_exec(int iters)
{
  for (int i = 0; i < iters; i++) {
    int pid = fork();
    if (pid == 0) {
      char *argv[3];
      argv[0] = "echo";
      argv[1] = "x";
      argv[2] = 0;
      exec("echo", argv);
      exit(0);
    }
    if (pid > 0)
      wait(0);
  }
}

static void
workload_pipe(int iters)
{
  for (int i = 0; i < iters; i++) {
    int fds[2];
    if (pipe(fds) < 0)
      continue;
    char c;
    if (write(fds[1], "x", 1) == 1)
      read(fds[0], &c, 1);
    close(fds[0]);
    close(fds[1]);
  }
}

static void
workload_mixed(int iters)
{
  workload_alloc(iters / 2 > 0 ? iters / 2 : 1);
  workload_exec(iters / 2 > 0 ? iters / 2 : 1);
  workload_file(iters);
  workload_pipe(iters);
}

// Test-only: hold n buffers, fork a child that needs a buffer, wait until it
// blocks, then release.  Success requires bget_waits > 0 (the wait path ran).
static void
holdtest(int n)
{
  if (do_hold(n) < 0) {
    printf("FI_HOLDTEST FAIL hold\n");
    return;
  }

  int pid = fork();
  if (pid == 0) {
    int fd = open("fi_tmp", O_CREATE | O_RDWR);
    int ok = 0;
    if (fd >= 0) {
      write(fd, "x", 1);
      close(fd);
      unlink("fi_tmp");
      ok = 1;
    }
    exit(ok ? 0 : 1);
  }
  if (pid < 0) {
    do_release();
    printf("FI_HOLDTEST FAIL fork\n");
    return;
  }

  // Give the child time to reach bget and sleep on the empty cache.
  pause(50);
  do_release();

  int xstate = -1;
  wait(&xstate);
  do_stats();
  printf("FI_HOLDTEST %s waits=%ld\n", xstate == 0 ? "OK" : "FAIL",
         st.bget_waits);
  do_reset();
}

static void
run_workload(char *workload, int iters)
{
  if (strcmp(workload, "alloc") == 0)
    workload_alloc(iters);
  else if (strcmp(workload, "exec") == 0)
    workload_exec(iters);
  else if (strcmp(workload, "file") == 0)
    workload_file(iters);
  else if (strcmp(workload, "pipe") == 0)
    workload_pipe(iters);
  else if (strcmp(workload, "mixed") == 0)
    workload_mixed(iters);
  else {
    printf("FI_UNKNOWN_WORKLOAD %s\n", workload);
    exit(1);
  }
}

int
main(int argc, char **argv)
{
  if (argc < 2) {
    printf("usage: fi_run ping|stats|reset|baseline|holdtest|run ...\n");
    exit(1);
  }

  if (strcmp(argv[1], "ping") == 0) {
    printf("FI_PING %d\n", fi(FI_OP_PING, 0, 0, 0, 0, 0));
    exit(0);
  }

  // Negative test: an incorrect magic token must not arm/reset the injector.
  if (strcmp(argv[1], "badarm") == 0) {
    int r = fi(FI_OP_ARM, 0xdead, 1, 1, 1, 1);
    printf("FI_AUTH arm=%d\n", r);
    exit(r == -1 ? 0 : 1);
  }
  if (strcmp(argv[1], "badreset") == 0) {
    int r = fi(FI_OP_RESET, 0xdead, 0, 0, 0, 0);
    printf("FI_AUTH reset=%d\n", r);
    exit(r == -1 ? 0 : 1);
  }

  if (strcmp(argv[1], "baseline") == 0 && argc >= 4) {
    char *w = argv[2];
    int it = atoi(argv[3]);
    if (do_reset() < 0) {
      printf("FI_RESET_FAIL\n");
      exit(1);
    }
    printf("FI_BASELINE workload=%s iters=%d\n", w, it);
    int t0 = uptime();
    run_workload(w, it);
    int t1 = uptime();
    printf("FI_TIME %d\n", t1 - t0);
    print_stats();
    exit(0);
  }

  if (strcmp(argv[1], "holdtest") == 0 && argc >= 3) {
    int n = atoi(argv[2]);
    printf("FI_HOLDTEST_START n=%d\n", n);
    holdtest(n);
    exit(0);
  }

  if (strcmp(argv[1], "stats") == 0) {
    print_stats();
    exit(0);
  }

  if (strcmp(argv[1], "reset") == 0) {
    if (do_reset() < 0) {
      printf("FI_RESET_FAIL\n");
      exit(1);
    }
    printf("FI_RESET_OK\n");
    exit(0);
  }

  if (strcmp(argv[1], "run") != 0 || argc < 7) {
    printf("usage: fi_run run <alloc|exec|file|pipe|mixed> <model> <point> <rate=1/N> <seed> [iters]\n");
    exit(1);
  }

  char *workload = argv[2];
  int model = atoi(argv[3]);
  int point = atoi(argv[4]);
  int rate = atoi(argv[5]);
  uint64 seed = (uint64)atoi(argv[6]);
  int iters = argc > 7 ? atoi(argv[7]) : 16;

  printf("FI_ARMED workload=%s model=%d point=%d rate=%d seed=%ld iters=%d\n",
         workload, model, point, rate, seed, iters);

  if (do_reset() < 0) {
    printf("FI_RESET_FAIL\n");
    exit(1);
  }
  if (do_arm(model, point, rate, seed) < 0) {
    printf("FI_ARM_FAIL\n");
    exit(1);
  }

  run_workload(workload, iters);

  print_stats();
  exit(0);
}
