# vivo X6Plus A (PD1515A) Root — Android 5.0.2 / MSM8939

中文 | [English](README.en.md)

**实验性、设备专用的 root 研究与工具。**

本项目针对 vivo X6Plus A（PD1515A，Android 5.0.2，Linux 3.10.49）使用修改后的 boot 镜像、由 init 启动的 UID 0 服务，以及自定义 `su` shim。它不是 Magisk/KernelSU，也不是通用的一键 root 工具。目前只在一个设备/版本上验证；使用前请先读限制。

## 状态

| 项目 | 值 |
|---|---|
| 设备 | vivo X6Plus A（PD1515A，MSM8939） |
| Android | 5.0.2 |
| 版本 | `PD1515A_A_1.21.1` |
| Fingerprint | `vivo/PD1515A/PD1515A:5.0.2/LRX22G/compiler03081301:user/release-keys` |
| 内核 | `3.10.49-perf-g536e3521e` |
| 已验证 root 镜像标记 | `androidboot.testmarker=9` |
| Bootloader | 已解锁 |
| SELinux | Permissive |
| `su -c id` | `uid=0(root) gid=0(root) groups=2000(shell) context=u:r:shell:s0` |

**适用范围：** PD1515A、上述 build/内核，以及匹配的 stock boot/system 固件。其他型号、其他 build 和其他 vivo 固件版本都需要重新探测和内核分析。

## 工作方式

```text
已解锁 bootloader
  -> 修改 boot 镜像
       内核：绕过 vivo 的 su 文件名拦截
       sepolicy：加入 allow init kernel:security setenforce
       init.rc：在 sys.boot_completed 后启动 UID 0 服务
  -> 修改 system 镜像
       /system/xbin/su 与 /system/bin/.ext/.su = 自定义 shell shim
  -> 应用调用 su
       shim 把请求写入 /data/local/tmp/suqueue
       init 启动的 UID 0 服务执行请求
       shim 返回 stdout/stderr 和退出码
```

boot 中运行的服务脚本是 `/data/local/tmp/rootdiag.sh`，shim 是 [`tools/custom_su.sh`](tools/custom_su.sh)。准确的修改步骤见 [`docs/ROOT_METHOD.zh-CN.md`](docs/ROOT_METHOD.zh-CN.md)，逆向分析见 [`docs/REVERSE_ENGINEERING.zh-CN.md`](docs/REVERSE_ENGINEERING.zh-CN.md)。

## 仓库内容

- [`docs/ROOT_METHOD.zh-CN.md`](docs/ROOT_METHOD.zh-CN.md) — boot/system 修改细节与启动链
- [`docs/REVERSE_ENGINEERING.zh-CN.md`](docs/REVERSE_ENGINEERING.zh-CN.md) — 内核 su 检查、抽象 socket 限制、SuperSU 死锁分析
- [`docs/INSTALL.zh-CN.md`](docs/INSTALL.zh-CN.md) — 手动构建、刷写、验证与回滚说明
- [`docs/ROADMAP.zh-CN.md`](docs/ROADMAP.zh-CN.md) — 一键安装器和移植计划
- [`docs/VERIFY.zh-CN.txt`](docs/VERIFY.zh-CN.txt) — 验证命令与输出
- [`tools/custom_su.sh`](tools/custom_su.sh) — su 入口 shim
- [`tools/rootdiag.sh`](tools/rootdiag.sh) — init 启动的 root 请求服务
- [`tools/probe.py`](tools/probe.py) — 通过 ADB 检查设备/build/root 状态
- [`tools/patch_boot_sucheck.py`](tools/patch_boot_sucheck.py) — 已验证 build 的内核 su 检查补丁
- [`tools/patch_supersu_socket.py`](tools/patch_supersu_socket.py) — 研究中使用的 SuperSU socket 名补丁
- [`tools/build_bind_test.py`](tools/build_bind_test.py) — ARM64 抽象 socket bind 测试程序
- [`docs/images/mt_manager_root.png`](docs/images/mt_manager_root.png) — MT 管理器 2.9.4 使用 UID 0 helper 的截图

英文版文档：[README.en.md](README.en.md)；原有英文技术文档仍在 `docs/` 下。

**未包含：** stock/厂商固件、3 GB system 镜像、boot 镜像、SuperSU APK/二进制以及设备专属日志。这些文件要么是第三方内容，要么体积过大，不适合普通 Git 托管。当前 boot 镜像 SHA256 为 `B79BC3E3517BB8AA6F2686E9D14EE1EAE65A21D877354093D7C97B1BEB313924`；自定义 su 的 system 镜像 SHA256 为 `7C7E54AE38583D244D064002E2B59F2398F8D84E31E5E96375C647CC6A353A6E`。请将它们保存在私有本地存储中。

## 在运行中的设备上验证

```text
adb shell getprop ro.build.fingerprint
adb shell getprop ro.boot.testmarker
adb shell getenforce
adb shell su -c id
adb shell su -v
adb shell su -V
```

预期输出：

```text
vivo/PD1515A/PD1515A:5.0.2/LRX22G/compiler03081301:user/release-keys
9
Permissive
uid=0(root) gid=0(root) groups=2000(shell) context=u:r:shell:s0
2.82:SUPERSU
282
```

Python 探测脚本封装了这些检查：

```text
python tools/probe.py
```

## 重要限制

1. **所有 su 请求自动放行。** `/data/local/tmp/suqueue` 为 0777 目录，没有白名单，也没有确认弹窗。任何能写入该目录的进程都可以请求 UID 0。
2. **SELinux 为 Permissive。** root 服务运行在 `u:r:shell:s0`，不是专门的 `su` 域。部分依赖 SELinux 策略或挂载命名空间的 root 操作可能和 Magisk/SuperSU 行为不同。
3. **交互式 su 不是持久 shell。** 每一行都会由新的 root shell 执行；`cd`、变量和后台进程不会跨行保留。已验证的是 `su -c ...` 路径。
4. **SuperSU 仅作为兼容 UI。** SuperSU 2.82 可以显示 root 列表，但可能提示“SU 二进制需要更新”。**不要点继续更新**：它可能覆盖当前的自定义 su shim。实际授权路径是 init 启动的服务。
5. **system 分区离线修改。** 当前方案没有实现在线 `/system` 读写挂载；system 的修改通过重建并刷写镜像完成。
6. **OTA 会覆盖 root。** 保留 stock boot/system 以便回滚。
7. 当前研究用 boot 镜像仍保留 `ro.secure=0`、`ro.debuggable=1` 调试属性。作为正式版本前建议移除后再测试。

## 相关项目

这些项目针对相关的 vivo 内核限制，但架构不同和/或 Android 版本较新：

- [4accccc/vivo-Magisk-suu](https://github.com/4accccc/vivo-Magisk-suu) 及其后续 [vivo-4x-kernel-patch](https://github.com/4accccc/vivo-4x-kernel-patch)
- [Nevoraa/Magisk-suu](https://github.com/Nevoraa/Magisk-suu)
- [qiurigao/Magisk_vivo_suu](https://github.com/qiurigao/Magisk_vivo_suu)
- [ShionKanagawa/PD1619_archive](https://github.com/ShionKanagawa/PD1619_archive)（vivo X9 Plus）
- [wuxianlin/build_magisk_vivo](https://github.com/wuxianlin/build_magisk_vivo)
- [topjohnwu/Magisk#5148](https://github.com/topjohnwu/Magisk/issues/5148) — vivo/iQOO 内核限制

目前没有发现专门针对 PD1515A root 的现有 GitHub 仓库，本项目不是从其他仓库 fork 的。

## 许可证

本仓库中的原创脚本和文档采用 MIT License；见 [`LICENSE`](LICENSE)。第三方名称、工具、固件和 APK 归各自所有者，不包含在本仓库内。
