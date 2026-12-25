# vivo X6Plus A (PD1515A) Root — Android 5.0.2 / MSM8939

[中文](README.md) | English

**English:** Experimental, device-specific root research and tooling for the vivo X6Plus A (PD1515A) on Android 5.0.2 / Linux 3.10.49. It uses a patched boot image, an init-started UID 0 service, and a custom `su` shim. It is **not Magisk/KernelSU** and is **not a generic one-click root toolkit**. Verified on one device/build; read the limitations before using it.

## Status

| Item | Value |
|---|---|
| Device | vivo X6Plus A (PD1515A, MSM8939) |
| Android | 5.0.2 |
| Build | `PD1515A_A_1.21.1` |
| Fingerprint | `vivo/PD1515A/PD1515A:5.0.2/LRX22G/compiler03081301:user/release-keys` |
| Kernel | `3.10.49-perf-g536e3521e` |
| Verified root image marker | `androidboot.testmarker=9` |
| Bootloader | unlocked |
| SELinux | Permissive |
| `su -c id` | `uid=0(root) gid=0(root) groups=2000(shell) context=u:r:shell:s0` |

**Scope:** PD1515A, the exact build/kernel above, and the matching stock boot/system firmware. Other models, other builds, and other vivo firmware revisions need a new probe and kernel analysis.

## How it works

```text
unlocked bootloader
  -> modified boot image
       kernel: bypass vivo su-filename guard
       sepolicy: allow init kernel:security setenforce
       init.rc: start a UID 0 service after sys.boot_completed
  -> modified system image
       /system/xbin/su + /system/bin/.ext/.su = custom shell shim
  -> app runs su
       shim writes request to /data/local/tmp/suqueue
       init-started UID 0 service executes request
       shim returns stdout/stderr and exit status
```

The boot service is `/data/local/tmp/rootdiag.sh`; the shim is [`tools/custom_su.sh`](tools/custom_su.sh). See [`docs/ROOT_METHOD.md`](docs/ROOT_METHOD.md) for the exact patches and [`docs/REVERSE_ENGINEERING.md`](docs/REVERSE_ENGINEERING.md) for the reverse-engineering findings.

## What this repository contains

- `docs/ROOT_METHOD.md` — boot/system patch details and boot flow
- `docs/REVERSE_ENGINEERING.md` — kernel su guard, abstract-socket name guard, SuperSU prompt-loop analysis
- `docs/INSTALL.md` — manual build, flash, verify, and rollback outline
- `docs/ROADMAP.md` — one-click installer and portability plan
- `tools/custom_su.sh` — su entry-point shim
- `tools/rootdiag.sh` — init-started root request service
- `tools/probe.py` — check device/build/root state over ADB
- `tools/patch_boot_sucheck.py` — kernel `su` guard patch for the verified build
- `tools/patch_supersu_socket.py` — SuperSU socket-name patch from the research
- `tools/build_bind_test.py` — small ARM64 abstract-socket bind test
- `docs/VERIFY.txt` — verification commands and output
- `docs/images/mt_manager_root.png` — MT Manager 2.9.4 running with a UID 0 helper

**Not included:** stock/vendor firmware, the 3 GB system image, the boot image, SuperSU APK/binaries, and device-specific logs. These are either proprietary or too large for normal Git hosting. The current boot image has SHA256 `B79BC3E3517BB8AA6F2686E9D14EE1EAE65A21D877354093D7C97B1BEB313924`; the custom-su system image has SHA256 `7C7E54AE38583D244D064002E2B59F2398F8D84E31E5E96375C647CC6A353A6E`. Keep them under private local storage.

## Verify a running device

```text
adb shell getprop ro.build.fingerprint
adb shell getprop ro.boot.testmarker
adb shell getenforce
adb shell su -c id
adb shell su -v
adb shell su -V
```

Expected:

```text
vivo/PD1515A/PD1515A:5.0.2/LRX22G/compiler03081301:user/release-keys
9
Permissive
uid=0(root) gid=0(root) groups=2000(shell) context=u:r:shell:s0
2.82:SUPERSU
282
```

The Python probe wraps these checks:

```text
python tools/probe.py
```

## Important limitations

1. **All su requests are auto-granted.** `/data/local/tmp/suqueue` is world-writable and there is no allowlist or dialog. Any process that can write there can request UID 0.
2. **SELinux is Permissive.** The root service runs in `u:r:shell:s0`, not in a dedicated `su` domain. Some root operations that depend on SELinux policy or mount namespaces may behave differently from Magisk/SuperSU.
3. **Interactive su is not a persistent shell.** Each line is executed by a new root shell; `cd`, variables, and background jobs do not persist across lines. `su -c ...` is the supported path.
4. **SuperSU is only a compatibility UI.** The SuperSU 2.82 app can display the root list, but it may ask to update its SU binary. **Do not accept that update**: it may try to replace the custom su shim. The real authorization path is the init-started service.
5. **System partition is modified offline.** Remounting `/system` read-write was not made part of this solution; system changes are applied by rebuilding and flashing the system image.
6. **OTA updates will overwrite root.** Keep stock boot/system images for rollback.
7. The current research boot image retains `ro.secure=0` and `ro.debuggable=1` debug properties. Remove them and re-test before treating a build as production.

## Related projects

These projects address related vivo kernel restrictions, but are different architectures and/or newer Android versions:

- [4accccc/vivo-Magisk-suu](https://github.com/4accccc/vivo-Magisk-suu) and the [vivo-4x-kernel-patch](https://github.com/4accccc/vivo-4x-kernel-patch) successor
- [Nevoraa/Magisk-suu](https://github.com/Nevoraa/Magisk-suu)
- [qiurigao/Magisk_vivo_suu](https://github.com/qiurigao/Magisk_vivo_suu)
- [ShionKanagawa/PD1619_archive](https://github.com/ShionKanagawa/PD1619_archive) (vivo X9 Plus)
- [wuxianlin/build_magisk_vivo](https://github.com/wuxianlin/build_magisk_vivo)
- [topjohnwu/Magisk#5148](https://github.com/topjohnwu/Magisk/issues/5148) — vivo/iQOO kernel restrictions

There is no existing GitHub repository dedicated to PD1515A root that this project is forked from.

## License

Original scripts and documentation in this repository are released under the MIT License; see [`LICENSE`](LICENSE). Third-party names, tools, firmware, and APKs remain the property of their respective owners and are not included.
