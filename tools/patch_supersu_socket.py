import sys

new = b"abcdefghijklmnopqrst"
offsets = [0x136B8, 0x136F0, 0x13730, 0x13758]
for src, dst in zip(sys.argv[1::2], sys.argv[2::2]):
    b = bytearray(open(src, "rb").read())
    for o in offsets:
        if b[o:o + 20] != b"eu.chainfire.supersu":
            raise SystemExit(f"{src}: offset {o:#x} does not contain expected socket name")
        b[o:o + 20] = new
    open(dst, "wb").write(b)
    print("patched", src, "->", dst)
