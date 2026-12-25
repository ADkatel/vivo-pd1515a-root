# Root Method — vivo X6Plus A (PD1515A)

Verified device/build:

- Model: PD1515A (vivo X6Plus A, MSM8939)
- Android: 5.0.2
- Build: `PD1515A_A_1.21.1`
- Fingerprint: `vivo/PD1515A/PD1515A:5.0.2/LRX22G/compiler03081301:user/release-keys`
- Kernel: `3.10.49-perf-g536e3521e`
- SELinux: Permissive
- Boot marker: `androidboot.testmarker=9`

This is a custom init-service root, not Magisk/KernelSU and not a normal SuperSU authorization flow. The SuperSU 2.82 files in the system image are compatibility remnants; the actual su authorization is implemented by this project.

## 1. Boot image

Stock boot values for this build:

| Field | Value |
|---|---:|
| kernel size | 26,098,432 |
| ramdisk size | 4,043,303 |
| page size | 2,048 |
| dt size | 14,831,616 |
| kernel offset | 2,048 |
| ramdisk offset | 26,101,760 |
| total image size | 44,978,432 |
| extra trailer | last 256 bytes |

The boot image ID is a SHA1 over kernel + kernel size, ramdisk + ramdisk size, second + second size, extra + dt size. Recompute it when repacking. Preserve the 256-byte extra trailer.

### 1.1 Kernel su guard patch

Function/file details:

- Kernel base VA: `0xffffffc000080000`
- Guard function VA: `0xffffffc00030e170`
- Kernel file offset: `0x28e170`
- Original first 8 bytes: `fd 7b be a9 e1 05 80 52`
- Patched bytes: `00 00 80 52 c0 03 5f d6` (`mov w0, #0; ret`)

The guard is reached from the exec path (`do_execveat_common` → helper → `0xffffffc00030e170`). It checks the basename for `su` and rejects execution. The patch makes that function return success without using the stack.

`tools/patch_boot_sucheck.py` performs this exact patch and validates the original bytes before writing. It only patches the kernel; the other boot changes below are separate steps.

### 1.2 SELinux

The stock policy was patched offline with SuperSU's `supolicy` tool:

```text
allow init kernel:security setenforce
```

The resulting policy was placed in the ramdisk as `sepolicy`. `init.rc` contains:

```text
setenforce 0
```

Resulting state: `getenforce` → `Permissive`. The current build does not implement a permissive-free (targeted SELinux) variant.

### 1.3 init service

`init.rc` defines a root service that is started after boot completion. The current verified service block is:

```text
service rootdiag /system/bin/sh /data/local/tmp/rootdiag.sh
    disabled
    user root
    group root shell
    seclabel u:r:shell:s0
    oneshot
```

and the trigger:

```text
on property:sys.boot_completed=1
    start rootdiag
```

The `rootdiag` process runs as UID 0 in `u:r:shell:s0`. The `shell` supplementary group is needed so it can create/write files in `/data/local/tmp` despite the directory mode.

The current research image also retains these debug properties in `default.prop`:

```text
ro.secure=0
ro.debuggable=1
```

They were inherited from debugging and are not part of the su authorization mechanism. Remove and re-test them for a cleaner release.

## 2. System image

The system image is based on the stock PD1515A system plus SuperSU 2.82 system-mode files. The important final change is that the normal `su` entry points are replaced by a shell shim:

- `/system/xbin/su`
- `/system/bin/.ext/.su`

`/system/bin/su` remains a symlink to `/system/xbin/su`.

The shim recognizes:

- `-v` → `2.82:SUPERSU`
- `-V` → `282`
- `-c COMMAND` / `--command COMMAND`
- simple line-by-line interactive input

It writes a small shell script to `/data/local/tmp/suqueue/<id>.req`, waits for `.out` and `.rc`, prints the output, and exits with the root command's exit status.

### 2.1 Root service

`/data/local/tmp/rootdiag.sh` is started by init at boot completion. It:

1. writes a small diagnostic header to `/data/local/tmp/rootdiag.txt`;
2. creates `/data/local/tmp/suqueue` and makes it 0777;
3. loops every 50 ms;
4. executes each `suqueue/*.req` with `/system/bin/sh` as UID 0;
5. writes `.out` and `.rc` (world-readable) and removes the request.

The current device script also contains `/data/local/tmp/rootcmd.sh` support as an adb debug channel. That channel is convenient for development and is not needed by the `su` shim.

## 3. Boot-time chain

```text
init.rc
  -> boot_completed
  -> rootdiag service (UID 0, shell domain)
  -> /data/local/tmp/rootdiag.sh
  -> polls suqueue

App
  -> /system/xbin/su (shell shim)
  -> /data/local/tmp/suqueue/*.req
  -> rootdiag executes with UID 0
  -> .out/.rc
  -> app receives output and exit code
```

## 4. SuperSU remnants and why they are not the root authority

SuperSU 2.82 system-mode files remain in the image, including `daemonsu`, `supolicy`, `SuperSU.apk`, and `app_process` symlinks. During research:

- The daemon initially failed to start because vivo's kernel returns `EPERM` when UID 0 binds an abstract Unix socket whose name contains `.` or `su`.
- Patching the daemon's socket names to a 20-character safe name allowed the daemon to stay resident.
- The SuperSU app/daemon authorization loop still stalled: the daemon broadcasts `su_access=2`; the app receiver uses `SuperUser.b` (which invokes `su`) recursively, and the app's own su request also hits the prompt path. This produced repeated broadcasts and ANRs.
- The final image therefore replaces `su` with the custom shim. The SuperSU app can still list apps and may display a "SU binary needs updating" dialog, but it is not in the authorization path.

Do not apply the SuperSU binary update from that dialog on the current image.

## 5. Verification

After reboot:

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

An app was tested with MT Manager 2.9.4: it started a UID 0 `mtio` helper (`/data/data/bin.mt.plus/files/mtio`) and could display root directories. Newer MT Manager 2.26.13 produced an ANR on this Android 5.0 device; 2.9.4 is the working test version.

## 6. Current limitations

- All su requests are auto-granted; there is no app allowlist or user prompt.
- SELinux is Permissive.
- The root service runs in the shell domain, not a dedicated su domain.
- Interactive su does not preserve shell state across lines.
- System partition changes are applied via image flashing, not online rw remount.
- `ro.secure=0` and `ro.debuggable=1` are still present in the research boot image.
- The SuperSU app is not the root authority and may show an update dialog.
- This is a PD1515A-specific build. No other device/build is validated.

## 7. Related material

- [`REVERSE_ENGINEERING.md`](REVERSE_ENGINEERING.md) — detailed kernel/socket/SuperSU findings
- [`INSTALL.md`](INSTALL.md) — manual build/flash/rollback outline
- [`ROADMAP.md`](ROADMAP.md) — generic tooling and portability plan
- [`VERIFY.txt`](VERIFY.txt) — captured verification output
