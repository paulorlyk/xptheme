"""Helpers for the Cinnamon desktop themes (St, Cinnamon's toolkit, not GTK), shared by both
themes' gen_cinnamon.py: pictures as pixel SVGs, border-image slices in the order St's painter
uses them, XP's tray balloon shape, and the Cinnamon logo read from the installed Cinnamon.
"""
import re
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops, ImageDraw

DEFAULT_CSS = "/usr/share/cinnamon/theme/cinnamon.css"   # Cinnamon's own theme, the base
# the logo, read from the installed Cinnamon at build time (GPL artwork: never copied into the repo)
LOGO_SVG = "/usr/share/icons/hicolor/scalable/apps/cinnamon-symbolic.svg"

BALLOON_RADIUS = 7      # XP's balloon tip (a real XP's tray balloons): its corners (a 1px border),
BALLOON_PAD = (6, 11, 9, 11)   # its contents' inset inside the border (top, right, bottom, left)
BALLOON_CORNER = ((5, 9999), (3, 5), (2, 3), (1, 2), (1, 1), (0, 1))   # a balloon corner's line, per row from the
                        # edge: its first and last pixel in from the side (a real XP's; further rows: the side's)
BALLOON_TAIL, BALLOON_TAIL_RIGHT = 20, 15   # its tail's height; its straight side, in from the right edge


def balloon(w, h, face, line, tail=True):
    """XP's tray balloon, w x h (the tail's BALLOON_TAIL rows included when `tail`), as a real XP's
    (screenshots): `face` in a 1px `line` (RGBA tuples), corners of BALLOON_CORNER's profile, and the tail
    from the bottom edge, its straight side BALLOON_TAIL_RIGHT from the right edge, its other a
    2px-stepped diagonal down to it, BALLOON_TAIL rows tall."""
    img = Image.new("RGBA", (w, h))
    px = img.load()
    bh = h - BALLOON_TAIL if tail else h
    for y in range(bh):
        dy = min(y, bh - 1 - y)
        a, b = BALLOON_CORNER[dy] if dy < len(BALLOON_CORNER) else (0, 0)
        for x in range(w):
            dx = min(x, w - 1 - x)
            if dx >= a:
                px[x, y] = line if dx <= b else face
    if tail:
        tr = w - 1 - BALLOON_TAIL_RIGHT          # the straight side's column
        tl = tr - BALLOON_TAIL + 1               # the diagonal's first column at the bottom line
        for x in range(tl + 1, tr):
            px[x, bh - 1] = face
        for r in range(1, BALLOON_TAIL + 1):
            y = bh - 1 + r
            for x in range(tl + r - 1, tr + 1):
                px[x, y] = line if x in (tl + r - 1, tl + r, tr) else face
    return img


def pixel_svg(img, checkers=()):
    """`img` as an SVG of pixel-sized rectangles (each row's runs of one colour, merged down
    while the run below is the same). St draws a PNG enlarged with smoothing on a 2x/3x screen,
    blurring it and fringing its transparent edges; an SVG it rasterises at the screen's scale,
    and whole-pixel rectangles come out exactly as nearest-neighbour doubling would.
    `checkers`: (x, y, w, h, a, b, phase) regions drawn under the pixels as a 2x2 pattern (a
    Windows dither: `a` where x + y from the region's corner has `phase`'s parity, else `b`; RGB
    tuples), which keeps a large checkerboard small."""
    img = img.convert("RGBA")
    w, h = img.size
    px = img.load()
    runs = []                                        # per row: [x0, x1, colour]
    for y in range(h):
        row, x = [], 0
        while x < w:
            c, x0 = px[x, y], x
            while x < w and px[x, y] == c:
                x += 1
            if c[3]:
                row.append((x0, x, c))
        runs.append(row)
    rects = []
    for y in range(h):
        for run in runs[y]:
            if run is None:
                continue
            y1 = y + 1
            while y1 < h and run in runs[y1]:
                runs[y1][runs[y1].index(run)] = None
                y1 += 1
            rects.append((run[0], y, run[1] - run[0], y1 - y, run[2]))
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" shape-rendering="crispEdges">']
    for i, (x, y, cw, ch, a, b, phase) in enumerate(checkers):
        hx = lambda c: "#%02x%02x%02x" % tuple(c[:3])  # noqa: E731
        out.append(f'<defs><pattern id="c{i}" x="{x + phase % 2}" y="{y}" width="2" height="2" patternUnits="userSpaceOnUse">'
                   f'<rect width="2" height="2" fill="{hx(b)}"/><rect width="1" height="1" fill="{hx(a)}"/>'
                   f'<rect x="1" y="1" width="1" height="1" fill="{hx(a)}"/></pattern></defs>')
        out.append(f'<rect x="{x}" y="{y}" width="{cw}" height="{ch}" fill="url(#c{i})"/>')
    for x, y, rw, rh, c in rects:
        op = "" if c[3] == 255 else f' fill-opacity="{c[3] / 255:.4f}"'
        out.append(f'<rect x="{x}" y="{y}" width="{rw}" height="{rh}" fill="#{c[0]:02x}{c[1]:02x}{c[2]:02x}"{op}/>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def st_slices(top, right, bottom, left):
    """A border-image's slices in the order St's painter actually uses them (see the themes' gen_cinnamon.css()): CSS's top
    is its left, and so on. Unlike the window buttons' symmetric "l r 0 l", these depend on the bug."""
    return f"{left} {right} {top} {bottom}"


def svg_mask(path, size, ss=16):
    """An SVG's filled paths as a size x size alpha mask (even-odd fill, supersampled `ss` times),
    or None without the file. Handles M L H V C Z (absolute and relative): enough for icons."""
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError):
        return None
    vb = root.get("viewBox")
    vw, vh = (float(v) for v in vb.split()[2:]) if vb else (float(root.get("width")), float(root.get("height")))
    big = size * ss
    sx, sy = big / vw, big / vh
    mask = Image.new("1", (big, big), 0)
    for el in root.iter():
        if not el.tag.endswith("path") or not el.get("d"):
            continue
        toks = re.findall(r"[MmLlHhVvCcZz]|-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?", el.get("d"))
        polys, poly, x, y, cmd, i = [], [], 0.0, 0.0, None, 0
        while i < len(toks):
            if toks[i].isalpha():
                cmd = toks[i]; i += 1
                if cmd in "Zz":
                    if poly:
                        polys.append(poly); x, y = poly[0]; poly = []
                    continue
            num = lambda k: float(toks[i + k])  # noqa: E731
            rel = cmd.islower()
            ox, oy = (x, y) if rel else (0.0, 0.0)
            c = cmd.upper()
            if c == "M":
                if poly:
                    polys.append(poly)
                x, y = ox + num(0), oy + num(1); poly = [(x, y)]; i += 2
                cmd = "l" if rel else "L"       # further pairs are line-tos
            elif c == "L":
                x, y = ox + num(0), oy + num(1); poly.append((x, y)); i += 2
            elif c == "H":
                x = ox + num(0); poly.append((x, y)); i += 1
            elif c == "V":
                y = oy + num(0); poly.append((x, y)); i += 1
            elif c == "C":
                p0 = (x, y)
                p1, p2, p3 = ((ox + num(k), oy + num(k + 1)) for k in (0, 2, 4))
                for n in range(1, 33):
                    t = n / 32
                    poly.append(tuple((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * cc + t ** 3 * d
                                      for a, b, cc, d in zip(p0, p1, p2, p3)))
                x, y = p3; i += 6
            else:
                raise ValueError(f"{path}: unsupported path command {cmd}")
        if poly:
            polys.append(poly)
        for poly in polys:
            sub = Image.new("1", (big, big), 0)
            ImageDraw.Draw(sub).polygon([(px * sx, py * sy) for px, py in poly], fill=1)
            mask = ImageChops.logical_xor(mask, sub)
    return mask.convert("L").resize((size, size), Image.BOX)
