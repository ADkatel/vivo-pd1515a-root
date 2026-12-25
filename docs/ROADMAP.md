# Roadmap

## Current state (v0.1 research snapshot)

- Root works on PD1515A / `PD1515A_A_1.21.1` after several reboots.
- Boot image and custom system image have been built manually.
- Main scripts are present, but the full build/flash flow is not yet one command.
- SELinux is Permissive and su requests are auto-granted.

## Near-term work

### Same-device one-click installer

Target: a single script that builds and installs the verified PD1515A images.

1. `probe` — verify fingerprint, build, kernel, boot header and stock image hashes.
2. `build_boot.py` — parse boot header, patch kernel guard, inject sepolicy rule, add init service, rebuild and verify id/trailer.
3. `build_system.py` — construct the custom-su system image from stock + optional compatibility files, set modes/xattrs, run e2fsck.
4. `push_rootdiag.py` — push `rootdiag.sh` to `/data/local/tmp` before reboot.
5. `flash.ps1` / `flash.sh` — bootloader check, flash boot/system, reboot, run probe, show rollback command.
6. `rollback` — restore stock boot/system.

Every step should stop if the device/build/image hash is not the expected one.

### Cleaner root variant

- Start from stock system, add the custom su shim, and drop SuperSU entirely.
- Remove `ro.secure=0` and `ro.debuggable=1` from the boot image.
- Remove `/data/local/tmp/rootcmd.sh` from the production service.
- Add an allowlist or confirmation mode so su is not automatically granted to every app.
- Evaluate a small native su client for compatibility with apps that expect a persistent interactive shell.

## Portability

Reusable architecture:

- init-started UID 0 service after boot completion;
- `/data/local/tmp/suqueue` request/response protocol;
- su shell shim;
- boot rebuild and verification flow;
- targeted sepolicy allow for `setenforce` when needed.

Device/build-specific work:

- locating and patching the kernel `su` guard;
- boot image header/ramdisk layout and extra trailer;
- stock sepolicy rules;
- `/system` su paths;
- vendor-specific socket or mount restrictions;
- running a probe before flashing.

Suggested future layout:

```text
devices/pd1515a/
  device.json       # fingerprint, build, hashes, paths
  kernel.patch       # offset/bytes/expected original bytes
  sepolicy.patch    # stock policy rule
  notes.md
tools/
  probe.py
  build_boot.py
  build_system.py
  flash.py
```

A model is marked supported only after a real boot/root/reboot test. Unknown build fingerprints should stop the installer instead of attempting a flash.

## Known issues to resolve

- SuperSU app update dialog (compatibility artifact).
- Interactive su shell state (cd/variables/background jobs) is not persistent.
- Auto-grant security model.
- No tested online `/system` read-write remount.
- No generalized boot-image parser/repacker in the repository yet.
- No release packaging for the large images.
