# Campaign summary

- total runs: 96

| strategy | runs | unique EPs | recovered | panic | leak | contract | fs_corrupt | injections |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| random | 32 | 14 | 28 | 4 | 0 | 0 | 0 | 90 |
| coverage | 32 | 14 | 27 | 5 | 0 | 0 | 0 | 98 |
| ucb | 32 | 14 | 28 | 4 | 0 | 0 | 0 | 136 |

- **random** covered: kalloc_fail, allocproc_trapframe, allocproc_pagetable, fork_uvmcopy, exec_loadseg, pipealloc, filealloc, open_namei, copyin_partial, copyout_partial, disk_status, bget_nobuf, uvmalloc, fork_alloc
- **coverage** covered: kalloc_fail, allocproc_trapframe, allocproc_pagetable, fork_uvmcopy, exec_loadseg, pipealloc, filealloc, open_namei, copyin_partial, copyout_partial, disk_status, bget_nobuf, uvmalloc, fork_alloc
- **ucb** covered: kalloc_fail, allocproc_trapframe, allocproc_pagetable, fork_uvmcopy, exec_loadseg, pipealloc, filealloc, open_namei, copyin_partial, copyout_partial, disk_status, bget_nobuf, uvmalloc, fork_alloc
