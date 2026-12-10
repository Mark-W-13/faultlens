// FaultLens kernel-side fault injector.
//
// Design notes:
// - A single global lock protects the injector state. Hooks are short and do
//   not allocate, so the lock is held only for a few instructions.
// - The PRNG is deterministic (xorshift64*), so a (seed, workload, config)
//   triple reproduces the same injection sequence on a single-hart run.
// - fi_should_fail() is called very often (every kalloc, every copyin/out
//   call). When the injector is not armed it returns immediately without
//   taking the lock.
#include "types.h"
#include "param.h"
#include "memlayout.h"
#include "spinlock.h"
#include "sleeplock.h"
#include "riscv.h"
#include "defs.h"
#include "fs.h"
#include "buf.h"
#include "fi.h"

#define FI_DEFAULT_MAX_INJ 100000

static struct {
  struct spinlock lock;
  int ready;
  int suspend;
  int model;
  int point;
  int rate;
  int max_inj;
  uint64 seed;
  uint64 rng;
  uint64 seq;
  uint64 injections;
  uint64 ep_bitmap;
  uint64 ep_hits[EP_MAX];
  uint64 kalloc_pages;
  uint64 kalloc_base;
  uint64 disk_errors;
  uint64 bget_waits;
  struct fi_point_stat points[FI_PT_MAX];
} fi;

// Test-only buffer hold set: hold NBUF buffers to force natural cache
// exhaustion, then release them and verify that a waiter makes progress.
static struct buf *fi_held[NBUF];
static int fi_nheld;

static int
fi_point_model(int pt)
{
  switch (pt) {
  case FI_PT_KALLOC:
  case FI_PT_ALLOCPROC_TRAPFRAME:
  case FI_PT_ALLOCPROC_PAGETABLE:
  case FI_PT_FORK_UVMCOPY:
  case FI_PT_EXEC_LOADSEG:
  case FI_PT_PIPEALLOC:
  case FI_PT_FILEALLOC:
  case FI_PT_OPEN_NAMEI:
  case FI_PT_BGET_NOBUF:
    return FI_MODEL_ALLOC;
  case FI_PT_COPYIN:
  case FI_PT_COPYOUT:
    return FI_MODEL_COPY;
  case FI_PT_DISK:
    return FI_MODEL_DISK;
  default:
    return FI_MODEL_NONE;
  }
}

// xorshift64*; caller must hold fi.lock.
static uint64
fi_rng_locked(void)
{
  uint64 x = fi.rng;
  if (x == 0)
    x = 0x9e3779b97f4a7c15UL;
  x ^= x >> 12;
  x ^= x << 25;
  x ^= x >> 27;
  fi.rng = x;
  return x * 0x2545f4914f6cdd1dUL;
}

void
fi_init(void)
{
  memset(&fi, 0, sizeof(fi));
  initlock(&fi.lock, "fi");
  fi.ready = 1;
  fi.rng = 0x9e3779b97f4a7c15UL;
}

int
fi_arm(int model, int point, int rate, uint64 seed)
{
#if !FI_ENABLE
  (void)model;
  (void)point;
  (void)rate;
  (void)seed;
  return 0;
#else
  if (model < FI_MODEL_ALLOC || model > FI_MODEL_DISK)
    return 0;
  if (point < 0 || point >= FI_PT_MAX)
    return 0;
  if (point != FI_PT_ANY && fi_point_model(point) != model)
    return 0;
  if (rate <= 0)
    rate = 1;

  acquire(&fi.lock);
  fi.model = model;
  fi.point = point;
  fi.rate = rate;
  fi.max_inj = FI_DEFAULT_MAX_INJ;
  fi.seed = seed;
  fi.rng = seed ? seed : 0x9e3779b97f4a7c15UL;
  fi.seq = 0;
  fi.injections = 0;
  fi.ep_bitmap = 0;
  memset(fi.ep_hits, 0, sizeof(fi.ep_hits));
  memset(fi.points, 0, sizeof(fi.points));
  fi.disk_errors = 0;
  fi.bget_waits = 0;
  fi.kalloc_base = fi.kalloc_pages;
  release(&fi.lock);
  return 1;
#endif
}

void
fi_reset(void)
{
  acquire(&fi.lock);
  fi.model = FI_MODEL_NONE;
  fi.point = FI_PT_ANY;
  fi.rate = 1;
  fi.max_inj = 0;
  fi.seed = 0;
  fi.rng = 0x9e3779b97f4a7c15UL;
  fi.seq = 0;
  fi.injections = 0;
  fi.ep_bitmap = 0;
  memset(fi.ep_hits, 0, sizeof(fi.ep_hits));
  memset(fi.points, 0, sizeof(fi.points));
  fi.disk_errors = 0;
  fi.bget_waits = 0;
  fi.kalloc_base = fi.kalloc_pages;
  release(&fi.lock);
}

int
fi_should_fail(int pt)
{
  int pm;
  uint64 r;

#if !FI_ENABLE
  (void)pt;
  return 0;
#endif

  if (!fi.ready || fi.suspend || fi.model == FI_MODEL_NONE)
    return 0;
  if (pt <= 0 || pt >= FI_PT_MAX)
    return 0;
  pm = fi_point_model(pt);
  if (pm != fi.model)
    return 0;
  if (fi.point != FI_PT_ANY && fi.point != pt)
    return 0;

  acquire(&fi.lock);
  if (fi.max_inj > 0 && fi.injections >= (uint64)fi.max_inj) {
    release(&fi.lock);
    return 0;
  }
  fi.points[pt].calls++;
  r = fi_rng_locked();
  if ((r % (uint64)fi.rate) != 0) {
    release(&fi.lock);
    return 0;
  }
  fi.injections++;
  fi.seq++;
  fi.points[pt].injections++;
  fi.points[pt].last_seq = fi.seq;
  release(&fi.lock);
  return 1;
}

uint64
fi_random_below(uint64 n)
{
  uint64 r;
  if (n == 0)
    return 0;
  acquire(&fi.lock);
  r = fi_rng_locked();
  release(&fi.lock);
  return r % n;
}

// Decide whether a copyin/copyout call should fail partway, and where.
// Returns 1 and sets *fail_at to the number of bytes to copy before failing.
int
fi_copy_should_fail(int is_out, uint64 len, uint64 *fail_at)
{
  uint64 at;

  if (len == 0)
    return 0;
  if (!fi_should_fail(is_out ? FI_PT_COPYOUT : FI_PT_COPYIN))
    return 0;

  at = fi_random_below(len);
  // Prefer a genuinely partial failure when the buffer is large enough.
  if (len > 2 && at == 0)
    at = 1;
  *fail_at = at;
  return 1;
}

void
fi_suspend(void)
{
  if (!fi.ready)
    return;
  acquire(&fi.lock);
  fi.suspend = 1;
  release(&fi.lock);
}

void
fi_resume(void)
{
  if (!fi.ready)
    return;
  acquire(&fi.lock);
  fi.suspend = 0;
  release(&fi.lock);
}

void
fi_hit(int ep)
{
#if !FI_ENABLE
  (void)ep;
  return;
#else
  if (!fi.ready || ep <= 0 || ep >= EP_MAX)
    return;
  acquire(&fi.lock);
  fi.ep_bitmap |= (1UL << ep);
  fi.ep_hits[ep]++;
  release(&fi.lock);
#endif
}

void
fi_disk_error(void)
{
#if !FI_ENABLE
  return;
#endif
  if (!fi.ready)
    return;
  acquire(&fi.lock);
  fi.disk_errors++;
  release(&fi.lock);
  fi_hit(EP_DISK_STATUS);
}

void
fi_bget_wait(void)
{
  if (!fi.ready)
    return;
  acquire(&fi.lock);
  fi.bget_waits++;
  release(&fi.lock);
}

// Test-only: hold n distinct buffers to force the cache-empty path.
int
fi_buf_hold(int n)
{
#if !FI_ENABLE
  (void)n;
  return -1;
#endif
  if (!fi.ready || n <= 0 || n > NBUF)
    return -1;
  while (fi_nheld < n && fi_nheld < NBUF) {
    struct buf *b = bread(0, 1000 + fi_nheld);
    if (b == 0)
      break;
    fi_held[fi_nheld++] = b;
  }
  return fi_nheld;
}

void
fi_buf_release(void)
{
  while (fi_nheld > 0) {
    struct buf *b = fi_held[--fi_nheld];
    fi_held[fi_nheld] = 0;
    brelse(b);
  }
}

void
fi_kalloc_account(int delta)
{
#if !FI_ENABLE
  (void)delta;
  return;
#endif
  if (!fi.ready)
    return;
  acquire(&fi.lock);
  if (delta > 0)
    fi.kalloc_pages++;
  else if (fi.kalloc_pages > 0)
    fi.kalloc_pages--;
  release(&fi.lock);
}

void
fi_get_stats(struct fi_stats *out)
{
  if (out == 0)
    return;
  memset(out, 0, sizeof(*out));
  acquire(&fi.lock);
  out->version = FI_STATS_VERSION;
  out->seed = fi.seed;
  out->rng = fi.rng;
  out->model = fi.model;
  out->point = fi.point;
  out->rate = fi.rate;
  out->max_inj = fi.max_inj;
  out->seq = fi.seq;
  out->injections = fi.injections;
  out->ep_bitmap = fi.ep_bitmap;
  memmove(out->ep_hits, fi.ep_hits, sizeof(fi.ep_hits));
  out->kalloc_pages = fi.kalloc_pages;
  out->kalloc_base = fi.kalloc_base;
  out->disk_errors = fi.disk_errors;
  out->bget_waits = fi.bget_waits;
  memmove(out->points, fi.points, sizeof(fi.points));
  release(&fi.lock);
}
