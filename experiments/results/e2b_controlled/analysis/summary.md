# Campaign summary

- total runs: 48

| strategy | runs | unique EPs | recovered | panic | leak | contract | fs_corrupt | injections |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| random | 24 | 13 | 21 | 3 | 0 | 0 | 0 | 118 |
| coverage | 24 | 14 | 21 | 3 | 0 | 0 | 0 | 73 |

- **random** covered: kalloc_fail, allocproc_trapframe, allocproc_pagetable, fork_uvmcopy, exec_loadseg, pipealloc, filealloc, open_namei, copyin_partial, disk_status, bget_nobuf, uvmalloc, fork_alloc
- **coverage** covered: kalloc_fail, allocproc_trapframe, allocproc_pagetable, fork_uvmcopy, exec_loadseg, pipealloc, filealloc, open_namei, copyin_partial, copyout_partial, disk_status, bget_nobuf, uvmalloc, fork_alloc
