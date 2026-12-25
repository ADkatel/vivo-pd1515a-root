# 逆向分析记录 — PD1515A / Android 5.0.2 / 内核 3.10.49

本文记录促使本项目采用自定义 root 方案的设备专属发现。所有分析都在本地设备和 stock 镜像上进行。

## 1. 内核 `su` 执行检查

Boot 内核为 `3.10.49-perf-g536e3521e`（AArch64）。分析使用了从内核恢复的 kallsyms；若干相关函数是 static，没有 kallsyms 符号名。

内核 ELF 基址：

```text
0xffffffc000080000
```

相关地址：

| 地址/偏移 | 含义 |
|---|---|
| `0xffffffc0002f295c` | `do_execveat_common` |
| `0xffffffc0002f29a4` | `do_execveat_common` 内调用点 |
| `0xffffffc0003121f4` | 被 `do_execveat_common` 调用的 helper |
| `0xffffffc00031226c` | `0xffffffc0003121f4` 内调用点 |
| `0xffffffc00030e170` | 检查函数；内核镜像偏移 `0x28e170` |
| `0xffffffc00030df88` | 检查函数调用的挂载/策略 helper |

`0xffffffc00030e170` 的观察行为：

1. 用 `strrchr(path, '/')` 取可执行路径的 basename。
2. 检查 basename 是否恰好为 `su`（含 NUL 共 3 字节）。
3. 调用 `0xffffffc00030df88`。
4. 如果该调用返回非零，检查函数返回失败。
5. 调用方最终返回 `-EACCES`，exec 路径将其体现为 `-EPERM`。

该 build 在文件打开后还有一次检查（`0xffffffc000312290`），但其返回值当时被忽略。真正生效的拦截是前面的检查。

对 `0xffffffc00030e170` 前两条指令的补丁：

```text
原始：fd 7b be a9 e1 05 80 52
补丁：00 00 80 52 c0 03 5f d6   ; mov w0, #0; ret
```

这样检查函数直接返回成功。这是一个粗暴的绕过：禁用了该项 su 文件名检查，而不是增加 Vivo 专用白名单。补丁绑定此 build，并在写入前校验原始字节。

研究阶段用裸 syscall `execve` 测试（`build_syscall_exec.py`）验证：补丁前 `/data/local/tmp/su` 返回 `EPERM`，控制程序正常执行；补丁后同一文件可以执行。

## 2. 抽象 socket 名称限制

测试 SuperSU 2.82 system 模式时发现第二处 vivo 限制。daemon 绑定抽象 Unix socket 失败：

```text
bind(4, {sa_family=AF_UNIX, sun_path=@"eu.chainfire.supersu"}, 23) = -1 EPERM
```

此时进程已经是 UID 0，SELinux 也是 Permissive，因此不是常规 SELinux 拒绝。

我们用 Keystone 写了一个小型 ARM64 测试程序（`tools/build_bind_test.py`），分别以 UID 0 和 shell（UID 2000）尝试绑定候选的抽象 socket 名。结果：

| 名称 | UID 0 结果 | Shell UID 2000 结果 |
|---|---|---|
| `eu.chainfire.supersu` | `EPERM` | 成功 |
| `test.socket` | `EPERM` | 成功 |
| `supersu` | `EPERM` | — |
| `suuuu` | `EPERM` | — |
| `a.b` | `EPERM` | — |
| `magisk.sock` | `EPERM` | — |
| `abcdefg` | 成功 | — |
| `magisk` | 成功 | — |
| `xxxx` | 成功 | — |
| `abcdefghijklmnopqrst`（20 字符） | 成功 | — |
| `abcdefghijklmnopqrst:mount` | 成功 | — |
| `abcdefghijklmnopqrst:reverse:0:0` | 成功 | — |
| `abcdefghijklmnopqrst:mount:reverse:0:0` | 成功 | — |

在已测试的样本中观察到的规律：对 UID 0，包含 `.` 或子串 `su` 的抽象名称会返回 `EPERM`；不含这些模式的名称可以成功绑定，包括 20 字节名称和带冒号后缀的名称。相同名称在 shell UID 2000 下没有该限制。该限制没有做穷举，但足以定位 SuperSU 的问题。

SuperSU 原生 `su`/`daemonsu` 二进制中有四个 socket 名字符串：

| 文件偏移 | 长度 | 字符串 |
|---|---:|---|
| `0x136b8` | 20 | `eu.chainfire.supersu` |
| `0x136f0` | 26 | `eu.chainfire.supersu:mount` |
| `0x13730` | 34 | `eu.chainfire.supersu:reverse:%d:%d` |
| `0x13758` | 40 | `eu.chainfire.supersu:mount:reverse:%d:%d` |

`tools/patch_supersu_socket.py` 将每个字符串的前 20 字节换成 `abcdefghijklmnopqrst`，保留后缀和长度。补丁后 daemon 成功绑定 socket，并以 `daemonsu:master`、`daemonsu:mount:master` 驻留。

## 3. SuperSU 授权卡死

socket 补丁后 daemon 能启动，但 app 授权路径在该设备上不工作：

- daemon 的请求处理函数会检查 `/data/data/eu.chainfire.supersu/requests/<su_code>`。
- 文件不存在时，它通过 `/system/bin/am broadcast ... eu.chainfire.supersu.NativeAccess ... --ei su_access 2 ...` 发起提示，并大约每 11 秒重试。
- SuperSU 应用的 `NativeAccessReceiver` 使用 `SuperUser.b(...)` 执行日志/响应工作，而 `SuperUser.b` 会再执行 `su`；应用自己的 su 请求同样被分发为 `su_access=2`（例如 `su_appname=eu.chainfire.supersu`、`su_cmd=INTERACTIVE`）。
- 这形成递归提示/ANR。直接来自 `ADB shell` 的 su 请求也一直等待。
- 在跟踪到的运行中，daemon 没有读取应用 `supersu.cfg` 中的默认访问设置；广播始终是 `su_access=2`。

最后强制停止应用以清除 ANR，最终方案也不再使用 SuperSU 的授权路径。补丁后的 `daemonsu` 二进制和 SuperSU 应用只保留为兼容层。

## 4. Magisk 相关尝试

项目早期尝试过 Magisk v16.0、v25.2 和 Magisk-suu；修改后的 boot 镜像在该设备上反复 bootloop，最终回滚到 stock boot。最终 root 路径没有使用 Magisk。厂商内核对 su/挂载/socket 的限制以及 Android 5.0 的 init 环境，使自定义 init 服务路线更适合这台设备。

## 5. 挂载策略

SuperSU daemon 启动时尝试 remount `/system`，返回 `EPERM`。最终 root 路径没有逆向或绕过该 vivo 挂载检查；所有 system 修改都是离线重建镜像完成的。当前验证流程不包含在线 `/system` 读写挂载。

## 6. 产物与工具

- 内核补丁脚本：`tools/patch_boot_sucheck.py`
- 抽象 bind 测试生成器：`tools/build_bind_test.py`（需要 `keystone-engine`）
- SuperSU socket 补丁：`tools/patch_supersu_socket.py`
- root 服务：`tools/rootdiag.sh`
- su shim：`tools/custom_su.sh`
- 方法说明：[`ROOT_METHOD.zh-CN.md`](ROOT_METHOD.zh-CN.md)
