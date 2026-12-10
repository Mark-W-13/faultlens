// FaultLens public fault-injection interface.
//
// This header is shared by the kernel and by user-space test programs.
// Keep it free of kernel-only types (spinlock, proc, ...).
#ifndef FI_H
#define FI_H

#include "types.h"

// Compile-time switch. The build system may pass -DFI_ENABLE=0 to produce
// a baseline build whose hooks are compiled out.
#ifndef FI_ENABLE
#define FI_ENABLE 1
#endif

// Disk-error hardening: retry transient I/O errors instead of panicking on
// the first one. Build with -DFI_DISK_HARDEN=0 to reproduce the baseline.
#ifndef FI_DISK_HARDEN
#define FI_DISK_HARDEN 1
#endif

#define FI_DISK_MAX_RETRY 3

// Buffer-cache exhaustion hardening: wait for a buffer instead of panicking.
// Build with -DFI_BGET_WAIT=0 to reproduce the original panic path.
#ifndef FI_BGET_WAIT
#define FI_BGET_WAIT 1
#endif

// Magic token required by fi_arm/fi_reset. It is not a security boundary
// against a privileged attacker; it keeps accidental calls from arming the
// injector. The real boundary is the compile-time FI_ENABLE switch.
#define FI_MAGIC 0x46494c454e53UL // "FILENS"

#define FI_STATS_VERSION 1

// Fault models.
enum fi_model {
  FI_MODEL_NONE = 0,
  FI_MODEL_ALLOC = 1, // memory allocation failure
  FI_MODEL_COPY = 2,  // partial user copy failure
  FI_MODEL_DISK = 3,  // block I/O error
};

// Fault points. FI_PT_ANY means "any point belonging to the armed model".
enum fi_point {
  FI_PT_ANY = 0,
  FI_PT_KALLOC = 1,
  FI_PT_ALLOCPROC_TRAPFRAME = 2,
  FI_PT_ALLOCPROC_PAGETABLE = 3,
  FI_PT_FORK_UVMCOPY = 4,
  FI_PT_EXEC_LOADSEG = 5,
  FI_PT_PIPEALLOC = 6,
  FI_PT_FILEALLOC = 7,
  FI_PT_OPEN_NAMEI = 8,
  FI_PT_COPYIN = 9,
  FI_PT_COPYOUT = 10,
  FI_PT_DISK = 11,
  FI_PT_BGET_NOBUF = 12,
  FI_PT_MAX = 16,
};

// Error-path identifiers. Each fault point is associated with one or more
// error handling branches; fi_hit() records that the branch actually ran.
enum fi_ep {
  EP_NONE = 0,
  EP_KALLOC_FAIL = 1,
  EP_ALLOCPROC_TRAPFRAME = 2,
  EP_ALLOCPROC_PAGETABLE = 3,
  EP_FORK_UVMCOPY = 4,
  EP_EXEC_LOADSEG = 5,
  EP_PIPEALLOC = 6,
  EP_FILEALLOC = 7,
  EP_OPEN_NAMEI = 8,
  EP_COPYIN_PARTIAL = 9,
  EP_COPYOUT_PARTIAL = 10,
  EP_DISK_STATUS = 11,
  EP_BGET_NOBUF = 12,
  EP_SYSCALL_CONTRACT = 13,
  EP_UVMALLOC = 14,
  EP_FORK_ALLOC = 15,
  EP_MAX = 32,
};

// System call operations for sys_fi.
enum fi_op {
  FI_OP_ARM = 0,
  FI_OP_STATS = 1,
  FI_OP_RESET = 2,
  FI_OP_PING = 3,
  FI_OP_HOLD = 4,   // test-only: hold n buffers to exhaust the cache
  FI_OP_RELEASE = 5 // test-only: release held buffers
};

struct fi_point_stat {
  uint64 calls;      // how many times this point was reached
  uint64 injections; // how many times a failure was injected here
  uint64 hits;       // error-path hits attributed to this point
  uint64 last_seq;   // last injection sequence number
};

struct fi_stats {
  uint64 version;
  uint64 seed;
  uint64 rng;
  int model;
  int point;
  int rate;
  int max_inj;
  uint64 seq;
  uint64 injections;
  uint64 ep_bitmap;
  uint64 ep_hits[EP_MAX];
  uint64 kalloc_pages;
  uint64 kalloc_base;
  uint64 disk_errors;
  uint64 bget_waits;
  struct fi_point_stat points[FI_PT_MAX];
};

#endif // FI_H
