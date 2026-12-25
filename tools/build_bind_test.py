import struct
import sys
from keystone import Ks, KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN

out = sys.argv[1]
name = sys.argv[2].encode()
CODE_VA = 0x400080
SOCK_VA = 0x400200
ks = Ks(KS_ARCH_ARM64, KS_MODE_LITTLE_ENDIAN)
insns = [
    ("mov x0, #1", CODE_VA),          # AF_UNIX
    ("mov x1, #1", CODE_VA + 4),      # SOCK_STREAM
    ("mov x2, xzr", CODE_VA + 8),
    ("mov x8, #198", CODE_VA + 12),   # __NR_socket
    ("svc #0", CODE_VA + 16),
    ("mov x19, x0", CODE_VA + 20),
    ("adr x1, .+0x168", CODE_VA + 24),# 0x400200
    ("mov x2, #%d" % (3 + len(name)), CODE_VA + 28),
    ("mov x0, x19", CODE_VA + 32),
    ("mov x8, #200", CODE_VA + 36),   # __NR_bind
    ("svc #0", CODE_VA + 40),
    ("mov x8, #93", CODE_VA + 44),    # exit
    ("svc #0", CODE_VA + 48),
]
code = bytearray()
for text, addr in insns:
    enc, n = ks.asm(text, addr=addr)
    if n != 1:
        raise SystemExit("failed: " + text)
    code += bytes(enc)
size = 0x300
buf = bytearray(size)
buf[0:16] = b"\x7fELF" + bytes([2, 1, 1, 0]) + b"\x00" * 8
struct.pack_into("<H", buf, 16, 2)
struct.pack_into("<H", buf, 18, 183)
struct.pack_into("<I", buf, 20, 1)
struct.pack_into("<Q", buf, 24, CODE_VA)
struct.pack_into("<Q", buf, 32, 64)
struct.pack_into("<I", buf, 48, 0)
struct.pack_into("<H", buf, 52, 64)
struct.pack_into("<H", buf, 54, 56)
struct.pack_into("<H", buf, 56, 1)
struct.pack_into("<H", buf, 58, 64)
struct.pack_into("<H", buf, 60, 0)
struct.pack_into("<H", buf, 62, 0)
struct.pack_into("<I", buf, 64, 1)
struct.pack_into("<I", buf, 68, 5)
struct.pack_into("<Q", buf, 72, 0)
struct.pack_into("<Q", buf, 80, 0x400000)
struct.pack_into("<Q", buf, 88, 0x400000)
struct.pack_into("<Q", buf, 96, size)
struct.pack_into("<Q", buf, 104, size)
struct.pack_into("<Q", buf, 112, 0x1000)
buf[CODE_VA - 0x400000:CODE_VA - 0x400000 + len(code)] = code
so = SOCK_VA - 0x400000
buf[so:so + 2] = struct.pack("<H", 1)
buf[so + 2] = 0
buf[so + 3:so + 3 + len(name)] = name
open(out, "wb").write(buf)
print("wrote", out, name.decode(), "addrlen", 3 + len(name))
