# Reverse-engineering notes — PD1515A / Android 5.0.2 / kernel 3.10.49

This document records the device-specific findings that made the custom root method necessary. All analysis was performed on a local device and its stock images.

## 1. Kernel `su` execution guard

The boot kernel is `3.10.49-perf-g536e3521e` (AArch64). Recovered kallsyms were used for analysis; several relevant functions are static and have no names in kallsyms.

Kernel ELF base VA:

```text
0xffffffc000080000
```

Relevant addresses:

| Address / offset | Meaning |
|---|---|
| `0xffffffc0002f295c` | `do_execveat_common` |
| `0xffffffc0002f29a4` | call site inside `do_execveat_common` |
| `0xffffffc0003121f4` | helper called by `do_execveat_common` |
| `0xffffffc00031226c` | call site inside `0xffffffc0003121f4` |
| `0xffffffc00030e170` | guard function; kernel file offset `0x28e170` |
| `0xffffffc00030df88` | mount/policy helper called by the guard |

Observed behavior of `0xffffffc00030e170`:

1. It finds the basename of the executable path with `strrchr(path, '/')`.
2. It checks that the basename is exactly `su` (three bytes including the NUL).
3. It calls `0xffffffc00030df88`.
4. If that call returns nonzero, the guard returns failure.
5. The caller eventually returns `-EACCES`, which the exec path exposes as `-EPERM`.

The existing AArch64 code checked the name after the file was opened as well (`0xffffffc000312290`), but the return value of that later check was ignored in the tested build. The effective blocker was the earlier guard.

Patch applied to the first two instructions at `0xffffffc00030e170`:

```text
original: fd 7b be a9 e1 05 80 52
patched:  00 00 80 52 c0 03 5f d6   ; mov w0, #0; ret
```

This makes the guard return success. It is a blunt bypass: it disables this su-name check rather than adding a Vivo-specific exemption. The patch is build-specific and validates the original bytes before writing.

A bare-syscall `execve` test (`tools/build_syscall_exec.py` in the research workspace) confirmed that before the patch `/data/local/tmp/su` returned `EPERM` while a control binary executed normally, and that the same file executed after the patch.

## 2. Abstract-socket name guard

A second vivo restriction was found while testing SuperSU 2.82 system mode. The daemon failed to bind its abstract Unix socket:

```text
bind(4, {sa_family=AF_UNIX, sun_path=@"eu.chainfire.supersu"}, 23) = -1 EPERM
```

The process was already UID 0. SELinux was Permissive at that point, so the failure was not a normal SELinux denial.

A small ARM64 test program was built with Keystone (`tools/build_bind_test.py`) to bind candidate abstract-socket names as UID 0 and as shell (UID 2000). Results:

| Name | UID 0 result | Shell UID 2000 result |
|---|---|---|
| `eu.chainfire.supersu` | `EPERM` | success |
| `test.socket` | `EPERM` | success |
| `supersu` | `EPERM` | — |
| `suuuu` | `EPERM` | — |
| `a.b` | `EPERM` | — |
| `magisk.sock` | `EPERM` | — |
| `abcdefg` | success | — |
| `magisk` | success | — |
| `xxxx` | success | — |
| `abcdefghijklmnopqrst` (20 chars) | success | — |
| `abcdefghijklmnopqrst:mount` | success | — |
| `abcdefghijklmnopqrst:reverse:0:0` | success | — |
| `abcdefghijklmnopqrst:mount:reverse:0:0` | success | — |

The observed rule in the tested cases: for UID 0, abstract names containing `.` or the substring `su` were rejected with `EPERM`; names without those patterns succeeded, including the 20-byte name and colon-suffixed names. The shell UID was not restricted for the same names. This was not exhaustively characterized, but it was sufficient for the SuperSU test.

SuperSU's native `su`/`daemonsu` binary uses four socket-name strings:

| File offset | Length | String |
|---|---:|---|
| `0x136b8` | 20 | `eu.chainfire.supersu` |
| `0x136f0` | 26 | `eu.chainfire.supersu:mount` |
| `0x13730` | 34 | `eu.chainfire.supersu:reverse:%d:%d` |
| `0x13758` | 40 | `eu.chainfire.supersu:mount:reverse:%d:%d` |

`tools/patch_supersu_socket.py` replaces the first 20 bytes of each with `abcdefghijklmnopqrst`, preserving the suffix and length. After this patch the patched daemon bound its sockets and stayed resident as `daemonsu:master` and `daemonsu:mount:master`.

## 3. SuperSU authorization loop

After the socket patch, SuperSU daemon started, but the app authorization path did not work on this device:

- The daemon's request handler checked `/data/data/eu.chainfire.supersu/requests/<su_code>`.
- If the file was absent, it launched `/system/bin/am broadcast ... eu.chainfire.supersu.NativeAccess ... --ei su_access 2 ...` and retried every ~11 seconds.
- The SuperSU app's `NativeAccessReceiver` uses `SuperUser.b(...)`, which executes `su` for logging/response work. Its own su request was also dispatched as `su_access=2` (for example, `su_appname=eu.chainfire.supersu`, `su_cmd=INTERACTIVE`).
- That produced a self-referential prompt/ANR loop. Direct `su` requests from `ADB shell` also remained pending.
- The daemon did not read the default access setting from the app's `supersu.cfg` in the traced runs; the broadcast remained `su_access=2`.

The app was force-stopped to clear the ANR and the final solution stopped using the SuperSU authorization path. The patched `daemonsu` binary and SuperSU app remain only as compatibility layers.

## 4. Magisk-related attempts

Magisk v16.0, v25.2, and Magisk-suu builds were attempted earlier in the project; modifications to boot images resulted in repeated bootloops on this device and were rolled back to stock boot. The final root path does not use Magisk. The vendor kernel's `su`/mount/socket restrictions and the Android 5.0 init environment made the custom init-service route more practical for this unit.

## 5. Mount policy

The SuperSU daemon's attempts to remount `/system` returned `EPERM` during startup. This project did not reverse or bypass the vivo mount-check function for the final root path. All system changes are made by rebuilding the system image offline. An online read-write `/system` remount is not part of the verified flow.

## 6. Artifacts and tooling

- Kernel patch script: `tools/patch_boot_sucheck.py`
- Abstract bind test builder: `tools/build_bind_test.py` (needs `keystone-engine`)
- SuperSU socket patch: `tools/patch_supersu_socket.py`
- Root service: `tools/rootdiag.sh`
- Su shim: `tools/custom_su.sh`
- Method summary: [`ROOT_METHOD.md`](ROOT_METHOD.md)
