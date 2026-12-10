# src/user

FaultLens 用户态测试程序。

- `fi_run.c`：布防故障、执行 workload、读取统计、输出 JSON。
- 后续 workload：`alloc`（fork/exec）、`file`（open/read/write/unlink）、`pipe`、`mixed`。

## 输出协议

`fi_run` 在串口输出一行 JSON，以 `FI_RESULT ` 开头，便于 host runner 解析：

```
FI_RESULT {"run_id":"...","seed":123,"model":1,"point":1,"injected":20,"ep":["EP_KALLOC_FAIL"],"outcome":"RECOVERED"}
```

不要在该行前后混入其他调试输出；调试信息用 `FI_DEBUG` 前缀。
