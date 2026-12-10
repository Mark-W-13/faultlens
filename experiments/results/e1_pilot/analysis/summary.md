# Campaign summary

- total runs: 24

| strategy | runs | unique EPs | recovered | panic | leak | contract | fs_corrupt | injections |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| random | 12 | 12 | 11 | 1 | 0 | 0 | 0 | 62 |
| coverage | 12 | 13 | 10 | 2 | 0 | 0 | 0 | 25 |

- **random** covered: kalloc_fail, allocproc_trapframe, allocproc_pagetable, fork_uvmcopy, exec_loadseg, pipealloc, filealloc, open_namei, copyin_partial, disk_status, uvmalloc, fork_alloc
- **coverage** covered: kalloc_fail, allocproc_trapframe, allocproc_pagetable, fork_uvmcopy, exec_loadseg, pipealloc, filealloc, open_namei, copyin_partial, copyout_partial, disk_status, bget_nobuf, fork_alloc
