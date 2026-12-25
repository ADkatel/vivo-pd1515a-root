# 路线图

## 当前状态（v0.1 研究快照）

- 在 PD1515A / `PD1515A_A_1.21.1` 上，root 已通过多次重启验证。
- Boot 镜像和自定义 system 镜像是手动构建的。
- 主要脚本已经存在，但完整构建/刷写流程还不是一条命令。
- SELinux 为 Permissive，所有 su 请求自动放行。

## 近期工作

### 同机型一键安装器

目标：用一个脚本完成 PD1515A 已验证镜像的构建和安装。

1. `probe` — 校验 fingerprint、build、内核、boot header 和 stock 镜像哈希。
2. `build_boot.py` — 解析 boot header、patch 内核检查函数、注入 sepolicy 规则、添加 init 服务、重建并校验 id/trailer。
3. `build_system.py` — 从 stock + 可选兼容文件构建自定义 su 的 system 镜像，设置 mode/xattr，运行 e2fsck。
4. `push_rootdiag.py` — 在重启前把 `rootdiag.sh` 推到 `/data/local/tmp`。
5. `flash.ps1` / `flash.sh` — 检查 bootloader、刷 boot/system、重启、运行 probe、显示回滚命令。
6. `rollback` — 恢复 stock boot/system。

每一步都应在设备/build/镜像哈希不匹配时停止。

### 更干净的 root 变体

- 从 stock system 开始，只加入自定义 su shim，移除 SuperSU。
- 移除 boot 中的 `ro.secure=0` 和 `ro.debuggable=1`。
- 生产服务中移除 `/data/local/tmp/rootcmd.sh`。
- 增加白名单或确认机制，避免所有应用自动获得 root。
- 评估一个小型原生 su 客户端，以兼容期待持久交互 shell 的应用。

## 移植性

可复用架构：

- init 在 boot_completed 启动 UID 0 服务；
- `/data/local/tmp/suqueue` 请求/响应协议；
- su shell shim；
- boot 重建与验证流程；
- 在需要时添加针对 `setenforce` 的 sepolicy 规则。

设备/build 专属工作：

- 定位并 patch 内核 `su` 检查；
- boot image header/ramdisk 布局与 extra trailer；
- stock sepolicy 规则；
- `/system` 中的 su 路径；
- 厂商专属的 socket 或挂载限制；
- 刷机前运行 probe。

建议的未来目录结构：

```text
devices/pd1515a/
  device.json       # fingerprint、build、哈希、路径
  kernel.patch       # 偏移/字节/期望原始字节
  sepolicy.patch    # stock policy 规则
  notes.md
tools/
  probe.py
  build_boot.py
  build_system.py
  flash.py
```

一个型号只有在真实完成启动/root/重启验证后才标记为支持。未知 build fingerprint 应直接停止安装器，不执行刷写。

## 已知待解决问题

- SuperSU 应用更新弹窗（兼容性残留）。
- 交互式 su 不保留 cd/变量/后台进程状态。
- 所有 su 自动放行的安全模型。
- 没有验证过在线 `/system` 读写挂载。
- 仓库中还没有通用 boot 镜像解析/重打包器。
- 大镜像的 Release 打包尚未完成。
