"""Write XP's mouse pointers as an X cursor theme, from Windows XP's own user32.dll.

usage: gen_pointers.py OUT-DIR --user32 PATH [--no-shadow]

XP's default pointer scheme ("Windows default", what Luna.theme and Windows Classic.theme
select) is no file of its own: the pointers are RT_CURSOR resources in user32.dll, each a
32×32 1-bit AND/XOR pair with its hotspot. Per pixel: AND 0 draws the XOR colour, AND 1 with
XOR 0 leaves the screen, AND 1 with XOR 1 inverts it.

What XP adds when it draws them, and what X can't do:
  - The shadow ("Show shadows under mouse pointer", on by default) is drawn by Windows, not
    stored (XP's "Enable pointer shadow"; --no-shadow leaves it out, for the second theme):
    black, the pointer's AND mask moved SHADOW_SHIFT and blurred by SHADOW_KERNEL
    (1-2-3-2-1 both ways, 81 at full strength), its opacity that sum / 255. Measured on a
    real XP's arrow over white and over black and its hand over white: every pixel exact.
  - X cursors are ARGB: they can't invert the screen. Inverting pixels (all of the I-beam
    and the crosshair) are drawn black, ringed by a 1px white outline (8-neighbours) so they
    stay visible on black. They have no AND-mask pixels, so, as on XP, no shadow.

HiDPI: every pointer is stored at 1×, 2× and 3× (pixel-doubled/tripled, the hotspot scaled
with it) at nominal sizes NOMINAL × scale. Cinnamon's default cursor-size is 24, and it asks
for 24 × its scale, so each scale gets XP's own pixels enlarged. The Xcursor files are
written here (the format is simple), so the build needs no xcursorgen.

The Themes chooser shows `cursors/thumbnail.png` 32px wide, loaded at 32 × the screen's scale
(cinnamon-settings' `create_scaled_surface`): the arrow, shadow included, centred in 32×32.
A PNG would be enlarged smoothly on a 2×/3× screen, so it is an SVG of whole-pixel
rectangles (`stcss.pixel_svg`, as the desktop themes' pictures) under the name Cinnamon looks
for: gdk-pixbuf picks its loader by content, and draws it exactly pixel-doubled.
"""
import os
import struct
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared/tools"))
from pe import PE  # noqa: E402
from stcss import pixel_svg  # noqa: E402

RT_CURSOR = 1
RT_GROUP_CURSOR = 12

NOMINAL = 24
SCALES = (1, 2, 3)
SHADOW_SHIFT = (3, 1)
SHADOW_KERNEL = (1, 2, 3, 2, 1)
THUMBNAIL = 32

# user32's cursor group IDs and the X names each serves: the first is the file, the rest
# symlinks. CSS / freedesktop names, then the X core font names Muffin, GTK and older apps ask
# for. Names XP has no pointer for get XP's nearest (the user's choice; Adwaita's otherwise
# showed among XP's, as its open hand over Slack's draggable icons): grab and grabbing the hand,
# drag-and-drop, copy, link, context-menu and zoom the arrow, cell the crosshair, vertical text
# the I-beam, all-resize the move arrows. Inherits covers only names no list here knows.
POINTERS = {
    100: ("default", "left_ptr", "arrow", "top_left_arrow",
          "context-menu", "copy", "alias", "dnd-ask", "dnd-move", "dnd-copy", "dnd-link", "dnd-none",
          "zoom-in", "zoom-out", "X_cursor"),
    101: ("text", "xterm", "ibeam", "vertical-text"),
    102: ("wait", "watch"),
    103: ("crosshair", "cross", "tcross", "cross_reverse", "diamond_cross", "cell", "plus"),
    104: ("up-arrow", "sb_up_arrow", "center_ptr"),
    105: ("nwse-resize", "nw-resize", "se-resize", "size_fdiag",
          "top_left_corner", "bottom_right_corner", "bd_double_arrow"),
    106: ("nesw-resize", "ne-resize", "sw-resize", "size_bdiag",
          "top_right_corner", "bottom_left_corner", "fd_double_arrow"),
    107: ("ew-resize", "col-resize", "e-resize", "w-resize", "sb_h_double_arrow",
          "h_double_arrow", "size_hor", "left_side", "right_side", "split_h"),
    108: ("ns-resize", "row-resize", "n-resize", "s-resize", "sb_v_double_arrow",
          "v_double_arrow", "size_ver", "top_side", "bottom_side", "split_v"),
    109: ("move", "fleur", "size_all", "all-resize"),
    110: ("not-allowed", "no-drop", "dnd-no-drop", "crossed_circle", "forbidden", "circle"),
    111: ("progress", "left_ptr_watch", "half-busy"),
    112: ("help", "question_arrow", "whats_this", "left_ptr_help"),
    113: ("pencil",),
    114: ("pointer", "hand2", "hand1", "hand", "pointing_hand",
          "grab", "grabbing", "openhand", "closedhand"),
    32654: ("all-scroll",),   # the middle-click autoscroll origin, four ways
}
INHERITS = "Adwaita"


# --- user32 ---------------------------------------------------------------------------------
def read_cursors(path):
    """{group id: (pixels, hotspot)}: pixels[y][x] is ("colour", (r, g, b)), ("clear",) or
    ("invert",), from each group's first (and in XP's user32 only) 32×32 image."""
    res = PE(path).resources()
    curs = {n: b for (t, n), b in res.items() if t == RT_CURSOR}
    out = {}
    for (t, gid), g in res.items():
        if t != RT_GROUP_CURSOR:
            continue
        cid, = struct.unpack_from("<H", g, 6 + 12)
        out[gid] = decode(curs[cid])
    return out


def decode(c):
    hotspot = struct.unpack_from("<hh", c)
    dib = c[4:]
    hsize, w, h2, _, bits = struct.unpack_from("<IiiHH", dib)
    h = h2 // 2
    palette = [tuple(dib[hsize + 4 * i:hsize + 4 * i + 3][::-1]) for i in range(1 << bits)]
    xor = hsize + 4 * len(palette)
    stride = (w * bits + 31) // 32 * 4
    mand = xor + stride * h
    mstride = (w + 31) // 32 * 4
    pixels = []
    for y in range(h):
        row = h - 1 - y    # bottom-up
        line = []
        for x in range(w):
            v = int.from_bytes(dib[xor + row * stride:xor + (row + 1) * stride], "big")
            idx = (v >> (stride * 8 - (x + 1) * bits)) & ((1 << bits) - 1)
            a = dib[mand + row * mstride + x // 8] >> (7 - x % 8) & 1
            if not a:
                line.append(("colour", palette[idx]))
            elif palette[idx] == (0, 0, 0):
                line.append(("clear",))
            else:
                line.append(("invert",))
        pixels.append(line)
    return pixels, hotspot


# --- XP's drawing -----------------------------------------------------------------------------
def compose(pixels, hotspot, shadow=True):
    """The pointer as XP draws it, with its shadow unless `shadow` is false, inverting pixels
    replaced: (RGBA image, hotspot), cropped to its pixels and hotspot."""
    h, w = len(pixels), len(pixels[0])
    pad = 8
    W, H = w + 2 * pad, h + 2 * pad
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    px = img.load()
    k = SHADOW_KERNEL
    r = len(k) // 2
    sx, sy = SHADOW_SHIFT
    blur = [[0] * W for _ in range(H)]
    for y in range(h):
        for x in range(w):
            if shadow and pixels[y][x][0] == "colour":
                for j, wy in enumerate(k):
                    for i, wx in enumerate(k):
                        blur[pad + y + sy + j - r][pad + x + sx + i - r] += wx * wy
    for y in range(H):
        for x in range(W):
            if blur[y][x]:
                px[x, y] = (0, 0, 0, blur[y][x])
    for y in range(h):
        for x in range(w):
            p = pixels[y][x]
            if p[0] == "colour":
                px[pad + x, pad + y] = p[1] + (255,)
            elif p[0] == "invert":
                px[pad + x, pad + y] = (0, 0, 0, 255)
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        yy, xx = y + dy, x + dx
                        if not (0 <= yy < h and 0 <= xx < w) or pixels[yy][xx][0] == "clear":
                            px[pad + xx, pad + yy] = (255, 255, 255, 255)
    hx, hy = hotspot[0] + pad, hotspot[1] + pad
    l, t, rr, b = img.getbbox()
    box = (min(l, hx), min(t, hy), max(rr, hx + 1), max(b, hy + 1))
    return img.crop(box), (hx - box[0], hy - box[1])


def scaled(img, hotspot, n):
    return img.resize((img.width * n, img.height * n), Image.NEAREST), (hotspot[0] * n, hotspot[1] * n)


# --- Xcursor ----------------------------------------------------------------------------------
def xcursor(images):
    """An Xcursor file from [(nominal size, RGBA image, hotspot)]."""
    ntoc = len(images)
    header = struct.pack("<4sIII", b"Xcur", 16, 0x10000, ntoc)
    pos = 16 + 12 * ntoc
    toc, chunks = b"", b""
    for nominal, img, (hx, hy) in images:
        toc += struct.pack("<III", 0xFFFD0002, nominal, pos + len(chunks))
        chunk = struct.pack("<IIIIIIIII", 36, 0xFFFD0002, nominal, 1,
                            img.width, img.height, hx, hy, 0)
        data = bytearray()
        raw = img.tobytes()
        for o in range(0, len(raw), 4):
            r, g, b, a = raw[o:o + 4]
            # premultiplied ARGB, little-endian
            data += struct.pack("<I", a << 24 | (r * a + 127) // 255 << 16
                                | (g * a + 127) // 255 << 8 | (b * a + 127) // 255)
        chunks += chunk + bytes(data)
    return header + toc + chunks


def main(argv):
    args = list(argv)
    if "--user32" not in args:
        sys.exit("--user32 PATH (Windows XP's user32.dll) is required")
    i = args.index("--user32")
    path = args[i + 1]
    del args[i:i + 2]
    shadow = "--no-shadow" not in args
    args = [a for a in args if a != "--no-shadow"]
    out = Path(args[0])
    cursors = read_cursors(path)
    missing = [g for g in POINTERS if g not in cursors]
    if missing:
        sys.exit(f"{path}: no cursor groups {missing}: not Windows XP's user32.dll?")
    (out / "cursors").mkdir(parents=True, exist_ok=True)
    for gid, names in POINTERS.items():
        img, hot = compose(*cursors[gid], shadow=shadow)
        images = [(NOMINAL * n, *scaled(img, hot, n)) for n in SCALES]
        (out / "cursors" / names[0]).write_bytes(xcursor(images))
        for alias in names[1:]:
            os.symlink(names[0], out / "cursors" / alias)
    img, _ = compose(*cursors[100], shadow=shadow)
    thumb = Image.new("RGBA", (THUMBNAIL, THUMBNAIL))
    thumb.alpha_composite(img, ((THUMBNAIL - img.width) // 2, (THUMBNAIL - img.height) // 2))
    (out / "cursors" / "thumbnail.png").write_text(pixel_svg(thumb))
    print(f"wrote {len(POINTERS)} pointers ({sum(map(len, POINTERS.values()))} names) to {out}/cursors")


if __name__ == "__main__":
    main(sys.argv[1:])
