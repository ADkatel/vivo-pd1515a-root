# Root 方案 — vivo X6Plus A（PD1515A）

已验证设备/版本：

- 型号：PD1515A（vivo X6Plus A，MSM8939）
- Android：5.0.2
- 版本：`PD1515A_A_1.21.1`
- Fingerprint：`vivo/PD1515A/PD1515A:5.0.2/LRX22G/compiler03081301:user/release-keys`
- 内核：`3.10.49-perf-g536e3521e`
- SELinux：Permissive
- boot 标记：`androidboot.testmarker=9`

这是一个自定义 init 服务型 root，不是 Magisk/KernelSU，也不是 SuperSU 的正常授权流程。系统镜像里的 SuperSU 2.82 文件是兼容残留；真正的 su 授权由本项目实现。

## 1. Boot 镜像

该 build 的 stock boot 参数：

| 字段 | 值 |
|---|---:|
| kernel size | 26,098,432 |
| ramdisk size | 4,043,303 |
| page size | 2,048 |
| dt size | 14,831,616 |
| kernel offset | 2,048 |
| ramdisk offset | 26,101,760 |
| 镜像总长度 | 44,978,432 |
| extra trailer | 末尾 256 字节 |

Boot image id 的计算方式是：kernel + kernel size、ramdisk + ramdisk size、second + second size、extra + dt size 依次做 SHA1。重新打包时必须重算，并保留末尾 256 字节 extra trailer。

### 1.1 内核 su 检查补丁

函数与偏移：

- 内核 ELF 基址 VA：`0xffffffc000080000`
- Guard 函数 VA：`0xffffffc00030e170`
- 内核镜像内文件偏移：`0x28e170`
- 原始前 8 字节：`fd 7b be a9 e1 05 80 52`
- 补丁字节：`00 00 80 52 c0 03 5f d6`（`mov w0, #0; ret`）

该函数从 exec 路径到达（`do_execveat_common` → helper → `0xffffffc00030e170`）。它检查可执行文件名是否为 `su`，匹配后拒绝执行。补丁让函数直接返回成功，不触碰栈。

`tools/patch_boot_sucheck.py` 执行这个精确补丁，并在写入前校验原始字节。它只修改内核；下面的其他 boot 修改是独立步骤。

### 1.2 SELinux

Stock 策略通过 SuperSU 的 `supolicy` 离线修改，加入规则：

```text
allow init kernel:security setenforce
```

修改后的策略作为 ramdisk 中的 `sepolicy`；`init.rc` 中包含：

```text
setenforce 0
```

最终状态：`getenforce` → `Permissive`。当前 build 没有做非 permissive（目标化 SELinux）版本。

### 1.3 init 服务

`init.rc` 定义 root 服务，并在启动完成后启动：

```text
service rootdiag /system/bin/sh /data/local/tmp/rootdiag.sh
    disabled
    user root
    group root shell
    seclabel u:r:shell:s0
    oneshot
```

触发器：

```text
on property:sys.boot_completed=1
    start rootdiag
```

`rootdiag` 以 UID 0、`u:r:shell:s0` 运行。需要 `shell` 附加组才能在 `/data/local/tmp`（0771）中创建和写入文件。

当前研究镜像还保留了 `default.prop` 中的调试属性：

```text
ro.secure=0
ro.debuggable=1
```

这些是调试遗留，不属于 su 授权机制。正式版本建议移除后重新测试。

## 2. System 镜像

System 镜像基于 stock PD1515A system，加上 SuperSU 2.82 system 模式文件。最终的权限入口是替换普通 `su`：

- `/system/xbin/su`
- `/system/bin/.ext/.su`

`/system/bin/su` 仍是指向 `/system/xbin/su` 的符号链接。

shim 识别：

- `-v` → `2.82:SUPERSU`
- `-V` → `282`
- `-c COMMAND` / `--command COMMAND`
- 简单的逐行交互输入

它把一个小 shell 脚本写到 `/data/local/tmp/suqueue/<id>.req`，等待 `.out` 和 `.rc`，打印输出，并以 root 命令的退出码退出。

### 2.1 Root 服务

`/data/local/tmp/rootdiag.sh` 由 init 在启动完成时启动。它：

1. 向 `/data/local/tmp/rootdiag.txt` 写入诊断头；
2. 创建 `/data/local/tmp/suqueue` 并设为 0777；
3. 每 50 ms 循环一次；
4. 以 UID 0 用 `/system/bin/sh` 执行每个 `suqueue/*.req`；
5. 写回 `.out`、`.rc`（0666），并删除请求。

设备上的当前脚本还包含 `/data/local/tmp/rootcmd.sh`，作为 ADB 调试通道。该通道不影响 su shim，正式版本可以移除。

## 3. 启动后的调用链

```text
init.rc
  -> sys.boot_completed
  -> rootdiag 服务（UID 0，shell 域）
  -> /data/local/tmp/rootdiag.sh
  -> 轮询 suqueue

应用
  -> /system/xbin/su（shell shim）
  -> /data/local/tmp/suqueue/*.req
  -> rootdiag 以 UID 0 执行
  -> .out/.rc
  -> 应用拿到输出和退出码
```

## 4. SuperSU 残留及为何不是授权主体

镜像里仍保留 SuperSU 2.82 system 模式文件，包括 `daemonsu`、`supolicy`、`SuperSU.apk`、`app_process` 符号链接。研究过程中：

- 由于 vivo 内核对 UID 0 绑定含 `.` 或 `su` 的抽象 Unix socket 返回 `EPERM`，SuperSU daemon 初始启动失败。
- 把 daemon 的 socket 名改成 20 字符安全名后，daemon 可以驻留。
- SuperSU 应用/daemon 的授权链路仍然卡住：daemon 广播 `su_access=2`，应用 Receiver 又通过 `SuperUser.b`（内部再调用 su）写回响应，应用自己的 su 请求也进入提示路径，最终反复广播并 ANR。
- 所以最终镜像把 `su` 换成自定义 shim。SuperSU 应用仍可显示应用列表，也可能弹出“SU 二进制文件需要更新”的提示，但它已不在授权路径上。

**不要在当前镜像上点击 SuperSU 的二进制更新。**

## 5. 验证

重启后：

```text
su -c id
uid=0(root) gid=0(root) groups=2000(shell) context=u:r:shell:s0

getenforce
Permissive

su -v
2.82:SUPERSU

su -V
282
```

用 MT 管理器 2.9.4 做应用侧测试：它启动的 `mtio` helper（`/data/data/bin.mt.plus/files/mtio`）为 UID 0，文件管理器能显示根目录。更新的 MT 管理器 2.26.13 在该 Android 5.0 设备上出现 ANR；2.9.4 是已验证可用的测试版本。

## 6. 当前限制

- 所有 su 请求自动放行，没有白名单，没有确认弹窗。
- SELinux 为 Permissive。
- root 服务运行在 shell 域，不是专门的 su 域。
- 交互式 su 不保留 shell 状态。
- system 分区通过离线重建镜像修改，没有实现在线 rw remount。
- 研究用 boot 仍保留 `ro.secure=0`、`ro.debuggable=1`。
- SuperSU 应用不是 root 授权主体，可能显示更新提示。
- 这是 PD1515A 专用 build；其他设备/版本未验证。

## 7. 相关文档

- [`REVERSE_ENGINEERING.zh-CN.md`](REVERSE_ENGINEERING.zh-CN.md) — 内核/socket/SuperSU 详细分析
- [`INSTALL.zh-CN.md`](INSTALL.zh-CN.md) — 手动构建、刷写、回滚步骤
- [`ROADMAP.zh-CN.md`](ROADMAP.zh-CN.md) — 通用工具与移植计划
- [`VERIFY.zh-CN.txt`](VERIFY.zh-CN.txt) — 验证输出
