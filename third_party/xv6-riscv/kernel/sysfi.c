// FaultLens system call: configuration and statistics.
#include "types.h"
#include "param.h"
#include "memlayout.h"
#include "spinlock.h"
#include "riscv.h"
#include "proc.h"
#include "defs.h"
#include "fi.h"

static uint64
sys_fi_body(void)
{
  int op;
  uint64 magic;
  int model, point, rate;
  uint64 seed;
  uint64 ubuf;
  int max;
  int n;
  struct fi_stats st;
  struct proc *p = myproc();

  argint(0, &op);

  switch (op) {
  case FI_OP_PING:
    return 1;

  case FI_OP_ARM:
    argaddr(1, &magic);
    argint(2, &model);
    argint(3, &point);
    argint(4, &rate);
    argaddr(5, &seed);
    if (magic != FI_MAGIC)
      return -1;
    if (!fi_arm(model, point, rate, seed))
      return -1;
    return 0;

  case FI_OP_RESET:
    argaddr(1, &magic);
    if (magic != FI_MAGIC)
      return -1;
    fi_reset();
    return 0;

  case FI_OP_HOLD:
    argaddr(1, &magic);
    argint(2, &n);
    if (magic != FI_MAGIC)
      return -1;
    return fi_buf_hold(n);

  case FI_OP_RELEASE:
    argaddr(1, &magic);
    if (magic != FI_MAGIC)
      return -1;
    fi_buf_release();
    return 0;

  case FI_OP_STATS:
    argaddr(1, &ubuf);
    argint(2, &max);
    fi_get_stats(&st);
    if (max > 0 && max < (int)sizeof(st))
      return -1;
    if (copyout(p->pagetable, p->sz, ubuf, (char *)&st, sizeof(st)) < 0)
      return -1;
    return sizeof(st);

  default:
    return -1;
  }
}

// Control syscalls must not inject faults into their own argument fetch or
// statistics copyout; otherwise an F2 campaign could not read its results.
uint64
sys_fi(void)
{
  uint64 ret;

  fi_suspend();
  ret = sys_fi_body();
  fi_resume();
  return ret;
}
