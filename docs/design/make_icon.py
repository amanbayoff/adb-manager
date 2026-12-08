"""Build icon.ico (exe, installer) and icon.png (window) from docs/design/icon.png. Standard library only.

Run from the repo root:  python docs/design/make_icon.py
The source is an RGB square with black corners; corners outside the rounded frame become transparent.
"""
import os
import struct
import sys
import zlib

INSET, RADIUS = 21, 282  # rounded frame in the 1254 px source (measured)
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)
WINDOW = 64


def read_png(path):
    """8-bit RGB/RGBA, non-interlaced PNG -> (w, h, channels, rows of bytes)."""
    data = open(path, "rb").read()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    pos, idat = 8, b""
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            w, h, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", body)
            assert depth == 8 and color in (2, 6) and not interlace, "unsupported PNG"
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    ch = 3 if color == 2 else 4
    raw, stride, rows, prev = zlib.decompress(idat), w * ch, [], bytearray(w * ch)
    for y in range(h):
        f, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = line[i - ch] if i >= ch else 0
            b, c = prev[i], prev[i - ch] if i >= ch else 0
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(line)
        prev = line
    return w, h, ch, rows


def inside(x, y, size):
    """Point (pixel centre) inside the rounded frame of a size x size image."""
    lo, hi = INSET + RADIUS, size - INSET - RADIUS
    dx, dy = max(lo - x, 0, x - hi), max(lo - y, 0, y - hi)
    return x >= INSET and y >= INSET and x <= size - INSET and y <= size - INSET and dx * dx + dy * dy <= RADIUS * RADIUS


def rgba(w, ch, rows):
    """Source as RGBA rows, corners cut to transparent."""
    out = []
    for y, line in enumerate(rows):
        r = bytearray()
        for x in range(w):
            px = line[x * ch:x * ch + 3]
            r += px + bytes([255 if inside(x + 0.5, y + 0.5, w) else 0])
        out.append(r)
    return out


def resize(rows, w, size):
    """Area average (alpha-weighted colours) to size x size."""
    out, k = [], w / size
    for ty in range(size):
        y0, y1 = int(ty * k), max(int((ty + 1) * k), int(ty * k) + 1)
        line = bytearray()
        for tx in range(size):
            x0, x1 = int(tx * k), max(int((tx + 1) * k), int(tx * k) + 1)
            s, n = [0, 0, 0, 0], 0
            for y in range(y0, y1):
                row = rows[y]
                for x in range(x0, x1):
                    a = row[x * 4 + 3]
                    s[0] += row[x * 4] * a
                    s[1] += row[x * 4 + 1] * a
                    s[2] += row[x * 4 + 2] * a
                    s[3] += a
                    n += 1
            line += bytes([s[0] // s[3], s[1] // s[3], s[2] // s[3]] if s[3] else [0, 0, 0]) + bytes([s[3] // n])
        out.append(line)
    return out


def png(rows, size):
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    raw = b"".join(b"\0" + bytes(r) for r in rows)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def ico(images):
    """images: [(size, png bytes)] -> ICO with PNG entries (Windows Vista+)."""
    head, body, off = struct.pack("<HHH", 0, 1, len(images)), b"", 6 + 16 * len(images)
    for size, data in images:
        head += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), off + len(body))
        body += data
    return head + body


def main(root="."):
    w, h, ch, rows = read_png(os.path.join(root, "docs", "design", "icon.png"))
    assert w == h, "square icon expected"
    src = rgba(w, ch, rows)
    pngs = {s: png(resize(src, w, s), s) for s in ICO_SIZES}
    open(os.path.join(root, "icon.ico"), "wb").write(ico(sorted(pngs.items())))
    open(os.path.join(root, "icon.png"), "wb").write(pngs[WINDOW])


if __name__ == "__main__":
    main(*sys.argv[1:])
