#!/usr/bin/env python3
"""Compare csd-shots.sh's windows, whose frames GTK draws, with XP's frame at the same size (Luna:
test/xpref.py, Classic: tools/classic.py's window()).

usage: csd_compare.py THEME-DIR SHOT-DIR [SCALE]   (run with the theme's build/venv python)

Dialogs' frames and a message box's caption must be XP's, enlarged by whole pixels at 2x and 3x
(Luna's stretched parts are drawn in finer steps there: only the corners). The frame of a window
whose header bar comes after its content is shadows of one colour a line: within a level, corners
left out. Other windows with a header bar keep the base theme's frame.
"""
import json
import sys
from pathlib import Path

from PIL import Image

THEME, SHOTS = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
K = int(sys.argv[3]) if len(sys.argv) > 3 else 1
ROOT = THEME.parent.parent
LUNA = (ROOT / "build/msstyles.path").exists()
TEXT = 45           # half the room left out for the title, which GTK centres
SIDE = 3            # the frame, outside the window's rectangle (GTK counts it as shadow)
if LUNA:
    sys.path.insert(0, str(ROOT / "test"))
    import xpref  # noqa: E402
    TH, TITLE_H, TOL = xpref.theme(), 29, 2
else:
    sys.path.insert(0, str(ROOT / "tools"))
    import classic  # noqa: E402
    import scheme  # noqa: E402
    SCH = scheme.load((ROOT / "build/scheme.path").read_text().strip())
    TITLE_H, TOL = SIDE + classic.frame_geometry(SCH, True)["caption"] + 1, 1      # (the gradient's rounding)
results = []


def check(ok, text):
    print(f"{'ok' if ok else 'FAIL':4s} {text}")
    results.append(bool(ok))


def compare(name, title, points, tol=TOL):
    """Every device pixel of the `points` (logical, in the window) against XP's window."""
    x0, y0, w, h, active = place(title)
    ref = (xpref.window(TH, w, h, active) if LUNA else classic.window(SCH, w, h, active)).convert("RGBA")
    n = worst = 0
    where = None
    for x, y in points:
        want = ref.getpixel((x, y))
        for i in range(K * K):
            got = IMG.getpixel(((x0 + x) * K + i % K, (y0 + y) * K + i // K))
            # a cut corner: the desktop or its shadow (greys), not the frame
            d = max(got) - min(got) if want[3] == 0 else max(abs(a - b) for a, b in zip(got, want))
            n += 1
            if d > worst:
                worst, where = d, (x, y, got, want)
    ok = n > 0 and worst <= tol
    check(ok, f"{title + ': ' + name:34s} {n:6d} px, max error {worst}" + ("" if ok else f" at {where}"))


def place(title):
    """The window with its frame."""
    x, y, w, h, active = RECTS[title]
    return x - SIDE, y - SIDE, w + 2 * SIDE, h + 2 * SIDE, active


def box(x, y, w, h):
    return [(i, j) for j in range(y, y + h) for i in range(x, x + w)]


def edges(w, h, top, inset=0):
    """The frame's sides from `top` down and its bottom, `inset` px off the corners."""
    return box(0, top, SIDE, h - top - inset) + box(w - SIDE, top, SIDE, h - top - inset) \
        + box(max(SIDE, inset), h - SIDE, w - 2 * max(SIDE, inset), SIDE)


def corners(w, h):
    return box(0, 0, 5, SIDE) + box(w - 5, 0, 5, SIDE) + box(0, h - 2, 2, 2) + box(w - 2, h - 2, 2, 2)


def no_frame(title):
    """Around an app's own header bar is the base theme's shadow on the white desktop, not XP's
    frame: no lines, so nothing gets lighter towards the window or has a colour."""
    x, y, w, h = (v * K for v in RECTS[title][:4])
    steps = [d * K for d in (4, 3, 2)]
    sides = {"left": [(x - d, y + h // 2) for d in steps], "right": [(x + w - 1 + d, y + h // 2) for d in steps],
             "bottom": [(x + w // 2, y + h - 1 + d) for d in steps], "top": [(x + w // 2, y - d) for d in steps]}
    px = {k: [IMG.getpixel(p) for p in v] for k, v in sides.items()}
    ok = all(max(c) == min(c) for v in px.values() for c in v) and all(v[0] >= v[1] >= v[2] for v in px.values())
    check(ok, f"{title}: the base theme's frame" + ("" if ok else f": {px}"))


IMG = Image.open(SHOTS / "windows.png").convert("RGB")
RECTS = json.loads((SHOTS / "windows.json").read_text())
for t, active in (("Dialog", True), ("Message", False)):
    w, h = place(t)[2:4]
    check(RECTS[t][4] is active, f"{t}: {'active' if active else 'inactive'}")
    compare("corners", t, corners(w, h))
    if K == 1 or not LUNA:
        compare("frame", t, edges(w, h, TITLE_H) + box(5, 0, w - 10, SIDE))
x0, y0, w, h, _ = place("Message")
if K == 1:
    compare("caption's left end", "Message", box(0, 0, 20, TITLE_H))
    caption = [IMG.getpixel((x0 + i, y0 + j)) for i, j in box(w // 2 - TEXT, 5, 2 * TEXT, TITLE_H - 10)]
    n = sum(max(abs(a - b) for a, b in zip(p, IMG.getpixel((x0 + 20, y0 + TITLE_H // 2)))) > 40 for p in caption)
    check(n > 30, f"Message: the title: {n} px")
# its background reaches into the frame's bottom corners
x, y, w, h = (v * K for v in RECTS["Message"][:4])
n = [len({IMG.getpixel((i, y + h - 1 - j)) for j in range(12)}) for i in (x, x + w - 1)]
check(n == [1, 1], f"Message: square bottom corners: {n} colours")
w, h = place("Bar after")[2:4]
compare("frame", "Bar after", edges(w, h, TITLE_H + 8, 16), 1)
no_frame("Header bar")
no_frame("Bar last")
sys.exit(0 if all(results) else 1)
