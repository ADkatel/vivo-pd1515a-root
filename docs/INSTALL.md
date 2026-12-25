# Install / rollback outline

This is a manual outline for the verified PD1515A build. It is **not a one-click installer yet**. Keep stock boot and system images for rollback.

## Requirements

- PD1515A with unlocked bootloader
- Matching stock boot/system images for build `PD1515A_A_1.21.1`
- `adb` and `fastboot`
- Python 3
- e2fsprogs `debugfs` / `e2fsck` for the system image
- `magiskboot` (or another compatible Android boot unpack/repack tool)
- SuperSU 2.82 `supolicy` if reproducing the current SELinux change
- Existing root state for the current device, or a clean installation design

## 1. Verify the device

```text
adb shell getprop ro.build.fingerprint
adb shell getprop ro.build.display.id
adb shell getprop ro.boot.testmarker
```

Expected fingerprint:

```text
vivo/PD1515A/PD1515A:5.0.2/LRX22G/compiler03081301:user/release-keys
```

Do not use these steps on another device or build without redoing the analysis.

## 2. Boot image

The verified boot uses:

- kernel guard patch at kernel-image file offset `0x28e170` (boot-image offset `0x28e970`)
- SELinux policy with `allow init kernel:security setenforce`
- `setenforce 0` in `init.rc`
- root service `rootdiag` starting at `sys.boot_completed=1`
- `default.prop` debug properties (`ro.secure=0`, `ro.debuggable=1`) in the research image

Kernel patch only:

```text
python tools/patch_boot_sucheck.py \
  --stock-boot stock_boot.img \
  --out boot_sucheck_patch.img
```

The script validates the original 8 bytes at kernel-image offset `0x28e170` (boot-image offset `0x28e970`) before patching.

The remaining boot modifications are documented in [`ROOT_METHOD.md`](ROOT_METHOD.md). The final verified boot image has SHA256:

```text
B79BC3E3517BB8AA6F2686E9D14EE1EAE65A21D877354093D7C97B1BEB313924
```

It is not stored in this repository.

## 3. System image

Current verified image construction (research snapshot):

1. Start from the matching stock system image.
2. Include SuperSU 2.82 system-mode files used during the research (`daemonsu`, `supolicy`, `SuperSU.apk`, `app_process` symlinks, `.ext` layout).
3. Optional research step: patch SuperSU's native binary socket names with `tools/patch_supersu_socket.py`.
4. Replace `/system/xbin/su` and `/system/bin/.ext/.su` with `tools/custom_su.sh` (mode 0755, uid/gid 0, label `u:object_r:system_file:s0`).
5. Keep `/system/bin/su` as the symlink to `/system/xbin/su`.
6. Run `e2fsck -fy` on the rebuilt image and verify file hashes, modes, and xattrs.

The verified custom-su system image has SHA256:

```text
7C7E54AE38583D244D064002E2B59F2398F8D84E31E5E96375C647CC6A353A6E
```

It is 3 GB and is not stored in this repository. The SuperSU files are only a compatibility layer; a cleaner stock-system + custom-su variant may be possible in future work.

## 4. Device-side root service

Push the service script before the reboot that starts the root service:

```text
adb push tools/rootdiag.sh /data/local/tmp/rootdiag.sh
adb shell chmod 0755 /data/local/tmp/rootdiag.sh
```

The current `rootdiag.sh` also includes a `/data/local/tmp/rootcmd.sh` debug channel. That channel is not required by the su chain.

## 5. Flash and boot

Using the matching boot and system images:

```text
adb reboot bootloader
fastboot flash boot boot_permissive_policy.img
fastboot flash system system_rooted2_customsu.img
fastboot reboot
```

Wait for `sys.boot_completed=1`, then verify:

```text
adb shell su -c id
adb shell getenforce
adb shell su -v
adb shell su -V
```

## 6. Rollback

Restore stock boot and stock system from the same firmware build:

```text
adb reboot bootloader
fastboot flash boot stock_boot.img
fastboot flash system stock_system.img
fastboot reboot
```

This removes the init root service and custom su. Keep backups of both stock images and record their hashes before flashing.

## 7. Cleanup for a production variant

Before a cleaner public release:

- remove `ro.secure=0` / `ro.debuggable=1`;
- remove the `/data/local/tmp/rootcmd.sh` debug channel;
- decide whether to keep SuperSU at all;
- add an authorization allowlist if auto-grant is not intended;
- verify interactive shell behavior for root apps that keep a persistent `su` session.
