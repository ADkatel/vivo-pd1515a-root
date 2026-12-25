#!/usr/bin/env python3
"""Patch the PD1515A kernel su-name guard inside a stock boot image.

This script only patches the kernel and recomputes the boot image ID.
The verified root build also needs the sepolicy/init changes described in
docs/ROOT_METHOD.md; it is not a complete boot builder.
"""

import argparse
import hashlib
import struct
import sys


DEFAULT_FUNC_VA = 0xFFFFFFC00030E170
DEFAULT_KERNEL_BASE_VA = 0xFFFFFFC000080000
DEFAULT_ORIGINAL = bytes.fromhex("fd7bbea9e1058052")
PATCH = bytes.fromhex("00008052c0035fd6")  # mov w0, #0; ret


def parse_args():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stock-boot", required=True, help="stock boot image")
    p.add_argument("--out", required=True, help="output boot image")
    p.add_argument("--function-va", type=lambda x: int(x, 0), default=DEFAULT_FUNC_VA)
    p.add_argument("--kernel-base-va", type=lambda x: int(x, 0), default=DEFAULT_KERNEL_BASE_VA)
    p.add_argument(
        "--expected-original",
        default=DEFAULT_ORIGINAL.hex(),
        help="expected original 8 bytes at the function address, hex",
    )
    return p.parse_args()


def main():
    args = parse_args()
    expected = bytes.fromhex(args.expected_original)
    if len(expected) != 8:
        print("expected-original must be 8 bytes (16 hex characters)", file=sys.stderr)
        return 2

    b = bytearray(open(args.stock_boot, "rb").read())
    if b[:8] != b"ANDROID!":
        print("not an Android boot image (missing ANDROID! magic)", file=sys.stderr)
        return 2

    page_size = struct.unpack_from("<I", b, 36)[0]
    kernel_size = struct.unpack_from("<I", b, 8)[0]
    ramdisk_size = struct.unpack_from("<I", b, 16)[0]
    second_size = struct.unpack_from("<I", b, 24)[0]
    dt_size = struct.unpack_from("<I", b, 40)[0]

    def align(n):
        return (n + page_size - 1) // page_size * page_size

    kernel_off = page_size
    ramdisk_off = kernel_off + align(kernel_size)
    second_off = ramdisk_off + align(ramdisk_size)
    extra_off = second_off + align(second_size)

    func_off = args.function_va - args.kernel_base_va
    if func_off < 0 or func_off + 8 > kernel_size:
        print("function address is outside the kernel", file=sys.stderr)
        return 2
    file_off = kernel_off + func_off
    original = bytes(b[file_off:file_off + 8])
    if original != expected:
        print(
            "kernel guard mismatch at file offset %#x: got %s, expected %s"
            % (file_off, original.hex(), expected.hex()),
            file=sys.stderr,
        )
        print("refusing to patch an unknown build", file=sys.stderr)
        return 2

    b[file_off:file_off + 8] = PATCH

    h = hashlib.sha1()
    h.update(b[kernel_off:kernel_off + kernel_size])
    h.update(struct.pack("<I", kernel_size))
    h.update(b[ramdisk_off:ramdisk_off + ramdisk_size])
    h.update(struct.pack("<I", ramdisk_size))
    h.update(b[second_off:second_off + second_size])
    h.update(struct.pack("<I", second_size))
    h.update(b[extra_off:extra_off + dt_size])
    h.update(struct.pack("<I", dt_size))
    b[576:608] = b"\x00" * 32
    b[576:596] = h.digest()

    open(args.out, "wb").write(b)
    print("patched file offset", hex(file_off))
    print("new boot id", h.hexdigest())
    print("wrote", args.out, "size", len(b))
    return 0


if __name__ == "__main__":
    sys.exit(main())
