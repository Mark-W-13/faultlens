# Campaign summary

- total runs: 12

| strategy | runs | unique EPs | recovered | panic | leak | contract | fs_corrupt | injections |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| random | 12 | 6 | 12 | 0 | 0 | 0 | 0 | 62 |

- **random** covered: kalloc_fail, allocproc_trapframe, allocproc_pagetable, fork_uvmcopy, uvmalloc, fork_alloc
