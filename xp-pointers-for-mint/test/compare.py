"""Check pointers captured from a real X server (capture.py's dump) against XP's.

usage: compare.py [--no-shadow] USER32 CAPTURE.json...

The reference is drawn here from user32.dll on its own (the generator's drawing is not used,
only its name table): each pixel gathers its shadow from the AND mask, where the generator
scatters it. XP's shadow: black, the AND mask moved 3 right and 1 down, blurred 1-2-3-2-1 both
ways, opacity sum / 255 (measured exactly on a real XP; shots.py checks it against your
screenshots). Inverting pixels: black with a 1px white ring (X can't invert). At scale n every
pixel is n×n and the hotspot n times as far in. Pixels are compared exactly, placed by the
hotspot, in premultiplied ARGB as X holds them.
"""
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(1, str(ROOT.parent / "shared/tools"))
from gen_pointers import POINTERS  # noqa: E402   (names only)
from pe import PE  # noqa: E402

KERNEL = {-2: 1, -1: 2, 0: 3, 1: 2, 2: 1}
SHIFT = (3, 1)
WIDGETS = {"entry": 101, "link": 114}


def load(user32):
    """{group: (and mask, xor bits, hotspot)} as {(x, y)} sets."""
    res = PE(user32).resources()
    out = {}
    for (t, gid), g in res.items():
        if t != 12:
            continue
        cid, = struct.unpack_from("<H", g, 18)
        c = res[(1, cid)]
        hot = struct.unpack_from("<hh", c)
        hsize, w, h2, _, bits = struct.unpack_from("<IiiHH", c, 4)
        dib = c[4:]
        h = h2 // 2
        pal = [dib[hsize + 4 * i:hsize + 4 * i + 3][::-1] for i in range(1 << bits)]
        base = hsize + 4 * len(pal)
        stride = (w * bits + 31) // 32 * 4
        mstride = (w + 31) // 32 * 4
        opaque, inverting, colour = set(), set(), {}
        for y in range(h):
            r = h - 1 - y
            for x in range(w):
                bitpos = x * bits
                byte = dib[base + r * stride + bitpos // 8]
                idx = (byte >> (8 - bits - bitpos % 8)) & ((1 << bits) - 1)
                andbit = (dib[base + stride * h + r * mstride + x // 8] << (x % 8)) & 0x80
                if not andbit:
                    opaque.add((x, y))
                    colour[(x, y)] = tuple(pal[idx])
                elif any(pal[idx]):
                    inverting.add((x, y))
        out[gid] = (opaque, inverting, colour, hot, (w, h))
    return out


def reference(cur, shadow=True):
    """{(x, y) relative to the hotspot: (a, r, g, b)} at 1×, transparent pixels left out; no
    shadow pixels if `shadow` is false (XP-Pointers-No-Shadow)."""
    opaque, inverting, colour, (hx, hy), (w, h) = cur
    px = {}
    for y in range(-8, h + 8):
        for x in range(-8, w + 8):
            if (x, y) in opaque:
                px[(x, y)] = (255,) + colour[(x, y)]
            elif (x, y) in inverting:
                px[(x, y)] = (255, 0, 0, 0)
            elif any((x + dx, y + dy) in inverting for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                px[(x, y)] = (255, 255, 255, 255)
            elif shadow:
                a = sum(KERNEL[dx] * KERNEL[dy]
                        for dx in KERNEL for dy in KERNEL
                        if (x - SHIFT[0] - dx, y - SHIFT[1] - dy) in opaque)
                if a:
                    px[(x, y)] = (a, 0, 0, 0)
    return {(x - hx, y - hy): v for (x, y), v in px.items()}


def at_scale(ref, n):
    return {(x * n + i, y * n + j): v for (x, y), v in ref.items() for i in range(n) for j in range(n)}


def premultiplied(v):
    a, r, g, b = v
    return (a, (r * a + 127) // 255, (g * a + 127) // 255, (b * a + 127) // 255)


def captured(shot):
    px = bytes.fromhex(shot["pixels"])
    out = {}
    for i in range(shot["w"] * shot["h"]):
        v = px[4 * i:4 * i + 4]   # big-endian hex: a r g b
        if v[0] or any(v[1:]):
            out[(i % shot["w"] - shot["xhot"], i // shot["w"] - shot["yhot"])] = tuple(v)
    return out


def main(user32, dumps, shadow=True):
    curs = load(user32)
    expect = {name: gid for gid, names in POINTERS.items() for name in names}
    expect.update(WIDGETS)
    failed = 0
    for dump in dumps:
        d = json.load(open(dump))
        n = d["scale"]
        refs = {}
        for name, shot in d["shots"].items():
            gid = expect[name]
            if gid not in refs:
                refs[gid] = {k: premultiplied(v)
                             for k, v in at_scale(reference(curs[gid], shadow), n).items()}
            if shot is None:
                print(f"FAIL {n}× {name}: GTK found no such cursor")
                failed += 1
                continue
            got, want = captured(shot), refs[gid]
            wrong = [k for k in set(got) | set(want) if got.get(k) != want.get(k)]
            if wrong:
                failed += 1
                k = sorted(wrong)[0]
                print(f"FAIL {n}× {name} ({shot['w']}×{shot['h']}, X name '{shot['xname']}'): "
                      f"{len(wrong)} pixels differ, first at {k} from the hotspot: "
                      f"got {got.get(k)}, want {want.get(k)}")
        print(f"{n}×: {len(d['shots'])} pointers checked")
    print("FAILED" if failed else "all exact")
    return 1 if failed else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    shadow = "--no-shadow" not in args
    args = [a for a in args if a != "--no-shadow"]
    sys.exit(main(args[0], args[1:], shadow))
