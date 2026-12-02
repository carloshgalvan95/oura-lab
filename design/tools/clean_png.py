"""Strip PNG metadata so only IHDR, pHYs, IDAT and IEND remain.

Usage: python3 tools/clean_png.py file.png [more.png ...]   (rewrites in place)
       python3 tools/clean_png.py --check file.png ...      (only lists chunks)
pHYs is written as 144 dpi (2x of 72) so viewers treat the file as @2x.
"""
import io, struct, sys, zlib
from PIL import Image

ALLOWED = {b"IHDR", b"pHYs", b"IDAT", b"IEND"}

def chunks(data):
    pos, out = 8, []
    while pos < len(data):
        n = struct.unpack(">I", data[pos:pos + 4])[0]
        out.append((data[pos + 4:pos + 8], data[pos + 8:pos + 8 + n]))
        pos += 12 + n
    return out

def clean(path, dpi=144):
    im = Image.open(path)
    im.load()
    if im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGBA" if "A" in im.getbands() or im.mode == "P" else "RGB")
    if im.mode == "RGBA" and im.getchannel("A").getextrema() == (255, 255):
        im = im.convert("RGB")
    buf = io.BytesIO()
    im.save(buf, format="PNG", optimize=True, dpi=(dpi, dpi))
    data = buf.getvalue()
    kept = [c for c in chunks(data) if c[0] in ALLOWED]
    out = data[:8]
    for t, d in kept:
        out += struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(out)
    return [c[0].decode() for c in kept]

def check(path):
    with open(path, "rb") as f:
        return [c[0].decode() for c in chunks(f.read())]

if __name__ == "__main__":
    args = sys.argv[1:]
    only_check = "--check" in args
    bad = 0
    for p in [a for a in args if a != "--check"]:
        names = check(p) if only_check else clean(p)
        extra = sorted(set(names) - {"IHDR", "pHYs", "IDAT", "IEND"})
        if extra or "pHYs" not in names:
            bad += 1
            print("NOT CLEAN", p, names)
    print(f"{len([a for a in args if a != '--check'])} files, {bad} not clean")
    sys.exit(1 if bad else 0)
