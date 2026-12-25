#!/usr/bin/env python3
"""Probe a connected PD1515A over ADB and report whether the verified root state is present."""

import os
import subprocess
import sys


EXPECTED_FINGERPRINT = (
    "vivo/PD1515A/PD1515A:5.0.2/LRX22G/compiler03081301:user/release-keys"
)
ADB = os.environ.get("ADB", "adb")


def run(args, timeout=20):
    return subprocess.run(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )


def adb_shell(command):
    return run([ADB, "shell", command])


def value(command):
    p = adb_shell(command)
    return p.stdout.strip(), p.returncode


def main():
    try:
        devices = run([ADB, "devices"])
    except FileNotFoundError:
        print("ADB not found. Put adb in PATH or set the ADB environment variable.")
        return 2
    except Exception as exc:
        print("ADB error:", exc)
        return 2

    if devices.returncode != 0:
        print(devices.stderr.strip())
        return 2

    lines = [line for line in devices.stdout.splitlines() if line.strip()]
    online = [line for line in lines[1:] if line.split()[-1] == "device"]
    if not online:
        print("No online ADB device found.")
        print(devices.stdout.strip())
        return 2

    fingerprint, _ = value("getprop ro.build.fingerprint")
    display_id, _ = value("getprop ro.build.display.id")
    marker, _ = value("getprop ro.boot.testmarker")
    selinux, _ = value("getenforce")
    su_id = adb_shell("su -c id")
    su_v = adb_shell("su -v")

    print("fingerprint:", fingerprint)
    print("display_id:", display_id)
    print("boot_marker:", marker)
    print("selinux:", selinux)
    print("su -c id:", su_id.stdout.strip())
    print("su -v:", su_v.stdout.strip())

    ok = True
    if fingerprint != EXPECTED_FINGERPRINT:
        print("UNSUPPORTED: fingerprint does not match the verified PD1515A build.")
        ok = False
    if selinux != "Permissive":
        print("WARN: SELinux is not Permissive; the current root-flow assumptions may not hold.")
    if marker != "9":
        print("WARN: boot marker is not 9; the running boot image may differ from the verified one.")
    if su_id.returncode != 0 or "uid=0(root)" not in su_id.stdout:
        print("FAIL: su -c id did not return a root shell.")
        ok = False
    else:
        print("ROOT: su -c id succeeded.")

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
