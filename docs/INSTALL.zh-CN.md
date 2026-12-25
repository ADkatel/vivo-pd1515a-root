# 安装 / 回滚说明

这是已验证 PD1515A build 的手动流程概要。目前还不是一键安装器。请保留 stock boot/system 镜像用于回滚。

## 前置条件

- 已解锁 bootloader 的 PD1515A
- 版本 `PD1515A_A_1.21.1` 对应的 stock boot/system 镜像
- `adb` 和 `fastboot`
- Python 3
- 用于 system 镜像的 e2fsprogs `debugfs` / `e2fsck`
- `magiskboot`（或其他兼容的 Android boot 解包/重打包工具）
- 如果要复现当前 SELinux 修改，需要 SuperSU 2.82 的 `supolicy`
- 当前设备已有 root，或按照本文档重新设计干净安装流程

## 1. 校验设备

```text
adb shell getprop ro.build.fingerprint
adb shell getprop ro.build.display.id
adb shell getprop ro.boot.testmarker
```

预期 fingerprint：

```text
vivo/PD1515A/PD1515A:5.0.2/LRX22G/compiler03081301:user/release-keys
```

在其他设备或 build 上使用这些步骤前，需要重新分析。

## 2. Boot 镜像

已验证 boot 使用：

- 内核检查函数补丁：内核镜像偏移 `0x28e170`（boot 镜像偏移 `0x28e970`）
- SELinux 策略加入 `allow init kernel:security setenforce`
- `init.rc` 中加入 `setenforce 0`
- root 服务 `rootdiag` 在 `sys.boot_completed=1` 启动
- 研究镜像的 `default.prop` 含调试属性 `ro.secure=0`、`ro.debuggable=1`

仅内核补丁：

```text
python tools/patch_boot_sucheck.py \
  --stock-boot stock_boot.img \
  --out boot_sucheck_patch.img
```

脚本会在补丁前校验 `0x28e170` 处的原始 8 字节。

其余 boot 修改见 [`ROOT_METHOD.zh-CN.md`](ROOT_METHOD.zh-CN.md)。最终已验证 boot 的 SHA256：

```text
B79BC3E3517BB8AA6F2686E9D14EE1EAE65A21D877354093D7C97B1BEB313924
```

该镜像不存放在本仓库中。

## 3. System 镜像

当前已验证镜像的构建方式（研究快照）：

1. 从匹配的 stock system 镜像开始。
2. 加入研究过程中使用的 SuperSU 2.82 system 模式文件（`daemonsu`、`supolicy`、`SuperSU.apk`、`app_process` 符号链接、`.ext` 布局）。
3. 可选研究步骤：用 `tools/patch_supersu_socket.py` 修改 SuperSU 原生二进制中的 socket 名。
4. 将 `/system/xbin/su` 与 `/system/bin/.ext/.su` 替换为 `tools/custom_su.sh`（mode 0755、uid/gid 0、xattr `u:object_r:system_file:s0`）。
5. `/system/bin/su` 保持为指向 `/system/xbin/su` 的符号链接。
6. 用 `e2fsck -fy` 检查重建后的镜像，并验证文件哈希、权限和 xattr。

已验证的自定义 su system 镜像 SHA256：

```text
7C7E54AE38583D244D064002E2B59F2398F8D84E31E5E96375C647CC6A353A6E
```

该镜像 3 GB，不存放在本仓库中。SuperSU 文件只是兼容层；后续可以研究 stock system + 自定义 su 的干净版本。

## 4. 设备端 root 服务

在启动 root 服务的那次重启前推送脚本：

```text
adb push tools/rootdiag.sh /data/local/tmp/rootdiag.sh
adb shell chmod 0755 /data/local/tmp/rootdiag.sh
```

当前 `rootdiag.sh` 还包含 `/data/local/tmp/rootcmd.sh` 调试通道；su 链路不需要该通道。

## 5. 刷写与启动

使用匹配的 boot 和 system 镜像：

```text
adb reboot bootloader
fastboot flash boot boot_permissive_policy.img
fastboot flash system system_rooted2_customsu.img
fastboot reboot
```

等待 `sys.boot_completed=1`，然后验证：

```text
adb shell su -c id
adb shell getenforce
adb shell su -v
adb shell su -V
```

## 6. 回滚

恢复同一版本固件的 stock boot 和 stock system：

```text
adb reboot bootloader
fastboot flash boot stock_boot.img
fastboot flash system stock_system.img
fastboot reboot
```

这会移除 init root 服务和自定义 su。请保留两个 stock 镜像及其哈希。

## 7. 生产变体清理

在干净版本中建议：

- 移除 `ro.secure=0` / `ro.debuggable=1`；
- 移除 `/data/local/tmp/rootcmd.sh` 调试通道；
- 决定是否保留 SuperSU；
- 如果需要限制授权，加入白名单；
- 重新验证依赖持久交互 shell 的 root 应用。
