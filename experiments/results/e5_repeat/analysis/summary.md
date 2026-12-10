# Campaign summary

- total runs: 6

| strategy | runs | unique EPs | recovered | panic | leak | contract | fs_corrupt | injections |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| random | 6 | 5 | 6 | 0 | 0 | 0 | 0 | 48 |

- **random** covered: kalloc_fail, allocproc_pagetable, fork_uvmcopy, uvmalloc, fork_alloc
