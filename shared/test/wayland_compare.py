#!/usr/bin/env python3
"""Compare wayland-shots.sh's windows, whose frames GTK draws, with XP's frame at the same size
(Luna: test/xpref.py, Classic: tools/classic.py's window()).

usage: wayland_compare.py THEME-DIR SHOT-DIR [SCALE]   (run with the theme's build/venv python)

At 1x the whole frame but the title's text must be XP's, captions within TOL levels. The sides of
Luna's windows are shadows of one colour a line: within a level, and roughly near the corners
(dialogs' are exact). At 2x and 3x the buttons and the frame's corners must be XP's, enlarged by
whole pixels (the stretched parts are drawn in finer steps there).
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
    TH, TITLE_H, MAX_H, BTN, TOL = xpref.theme(), 29, 26, (21, 21), 2
    BTN_AT = {"close": (26, 5), "maximize": (49, 5), "minimize": (72, 5)}         # from the frame's right end, top
    MAX_AT = {"close": (23, 2), "maximize": (46, 2), "minimize": (69, 2)}
else:
    sys.path.insert(0, str(ROOT / "tools"))
    import classic  # noqa: E402
    import scheme  # noqa: E402
    SCH = scheme.load((ROOT / "build/scheme.path").read_text().strip())
    G = classic.frame_geometry(SCH, True)
    (BW, BH), CH, TOL = G["button"], G["caption"], 1          # (the gradient's rounding: gen_decorations)
    TITLE_H, MAX_H, BTN = SIDE + CH + 1, CH + 1, (BW, BH)
    BTN_AT = {b: (SIDE + 2 + n, SIDE + 2) for b, n in (("close", BW), ("maximize", 2 * BW + 2), ("minimize", 3 * BW + 2))}
    MAX_AT = {b: (x - SIDE, y - SIDE) for b, (x, y) in BTN_AT.items()}
# the icon, and the first pixels of a title's "R", where X11 windows have them (measured)
ICON_AT, TEXT_AT = ((5, 7), 25) if LUNA else ((5, SIDE + (CH - 16) // 2), 23)
results = []


def reference(w, h, active, state=None):
    """XP's window, its close button in `state` (hover, pressed)."""
    if not LUNA:
        return classic.window(SCH, w, h, active, pressed="close" if state == "pressed" else None).convert("RGBA")
    img = xpref.window(TH, w, h, active, hover="close" if state == "hover" else None)
    if state == "pressed":
        x, y = w - BTN_AT["close"][0], BTN_AT["close"][1]
        img.paste(xpref.button(TH, TH.draw("window", "caption", 1, (w, TITLE_H)), "close", 3, x, y), (x, y))
    return img


def maximized(w, active):
    if LUNA:
        # one bitmap per button for every width, over XP's tiled caption where it is at 1024px
        img, wide = xpref.maximized(TH, w, active), xpref.maximized(TH, 1024, active)
        for off, top in MAX_AT.values():
            img.paste(wide.crop((1024 - off, top, 1024 - off + BTN[0], top + BTN[1])), (w - off, top))
        return img
    return classic.window(SCH, w, MAX_H + 40, active, maximized=True).convert("RGBA")


def shot(name):
    return Image.open(SHOTS / f"{name}.png").convert("RGB"), json.loads((SHOTS / f"{name}.json").read_text())


def compare(name, img, ref, at, points, tol=None):
    """Every device pixel of the `points` (logical, in the window) against the reference's pixel."""
    px, rp = img.load(), ref.load()
    n = worst = 0
    where = None
    for x, y in points:
        want = rp[x, y]
        for i in range(K * K):
            got = px[(at[0] + x) * K + i % K, (at[1] + y) * K + i // K]
            if want[3] == 0:           # a cut corner: the desktop or its shadow (greys), not the frame
                d = max(got) - min(got)
            else:
                d = max(abs(a - b) for a, b in zip(got, want))
            n += 1
            if d > worst:
                worst, where = d, (x, y, got, want)
    ok = n > 0 and worst <= (TOL if tol is None else tol)
    print(f"{'ok' if ok else 'FAIL':4s} {name:34s} {n:6d} px, max error {worst}" + ("" if ok else f" at {where}"))
    results.append(ok)


def box(x, y, w, h):
    return [(i, j) for j in range(y, y + h) for i in range(x, x + w)]


def frame(img, rects, title, buttons=("close", "maximize", "minimize")):
    x, y, w, h, active = rects[title]
    w, h, at = w + 2 * SIDE, h + 2 * SIDE, (x - SIDE, y - SIDE)
    ref = reference(w, h, active)
    if K == 1:
        edges = box(0, TITLE_H, SIDE, h - TITLE_H) + box(w - SIDE, TITLE_H, SIDE, h - TITLE_H) + box(SIDE, h - SIDE, w - 2 * SIDE, SIDE)
        if LUNA and len(buttons) == 3:
            near = {p for p in edges if p[1] < TITLE_H + 8 or p[1] >= h - SIDE and not 16 <= p[0] < w - 16}
            compare(f"{title}: frame near the corners", img, ref, at, near, 34)
            compare(f"{title}: frame", img, ref, at, [p for p in edges if p not in near], 1)
        else:
            compare(f"{title}: frame", img, ref, at, edges)
        if len(buttons) == 3:
            compare(f"{title}: caption", img, ref, at, [p for p in box(0, 0, w, TITLE_H) if not w // 2 - TEXT <= p[0] < w // 2 + TEXT])
        else:
            compare(f"{title}: caption's left end", img, ref, at, box(0, 0, 20, TITLE_H))
    else:
        compare(f"{title}: top corners", img, ref, at, box(0, 0, 5, 5) + box(w - 5, 0, 5, 5))
        compare(f"{title}: bottom corners", img, ref, at, box(0, h - 2, 2, 2) + box(w - 2, h - 2, 2, 2))
    for b in buttons:
        compare(f"{title}: {b} button", img, ref, at, box(w - BTN_AT[b][0], BTN_AT[b][1], *BTN))
    if K == 1:
        has_title(title, img, ref, at, w)


def has_title(name, img, ref, at, w):
    """There is text in the caption's middle: pixels far from the caption's own."""
    n = sum(max(abs(a - b) for a, b in zip(img.getpixel((at[0] + i, at[1] + j)), ref.getpixel((i, j)))) > 40
            for i, j in box(w // 2 - TEXT, 5, 2 * TEXT, TITLE_H - 10))
    print(f"{'ok' if n > 30 else 'FAIL':4s} {name}: the title: {n} px")
    results.append(n > 30)


def restyled(img, rects):
    """A window whose app gives its header bar a colour, a height and no padding, with an icon and a
    title too long for the bar: XP's caption, the icon at its place, the text after it, cut before
    the buttons."""
    x, y, w, h, active = next(r for t, r in rects.items() if t.startswith("Restyled"))
    w, h, at = w + 2 * SIDE, h + 2 * SIDE, (x - SIDE, y - SIDE)
    ref = reference(w, h, active)
    # (and nothing left of the window)
    n = sum(img.getpixel((at[0] + i, at[1] + j))[:3] == (255, 0, 255) for i, j in box(-20, -5, w + 20, TITLE_H + 5))
    print(f"{'ok' if n == 0 else 'FAIL':4s} Restyled: {n} px of the app's colour in the title bar")
    results.append(n == 0)
    compare("Restyled: corners", img, ref, at, box(0, 0, 5, 5) + box(w - 5, 0, 5, 5))
    for b in BTN_AT:
        compare(f"Restyled: {b} button", img, ref, at, box(w - BTN_AT[b][0], BTN_AT[b][1], *BTN))
    px = lambda i, j: img.getpixel((at[0] + i, at[1] + j))[:3]  # noqa: E731
    cyan = [(i, j) for i, j in box(0, 0, 40, TITLE_H) if px(i, j) == (0, 255, 255)]
    icon = [f(p[k] for p in cyan) for f in (min, max) for k in (0, 1)] if cyan else None
    right = [ICON_AT[0], ICON_AT[1], ICON_AT[0] + 15, ICON_AT[1] + 15]
    ok = icon is not None and all(abs(a - b) <= 1 for a, b in zip(icon, right))      # (its edges are soft)
    print(f"{'ok' if ok else 'FAIL':4s} Restyled: the icon at {icon}, XP's {right}")
    results.append(ok)
    text = [i for i, j in box(ICON_AT[0] + 18, 5, w - 60 - ICON_AT[0], TITLE_H - 10)
            if i < w - BTN_AT["minimize"][0] and max(abs(a - b) for a, b in zip(px(i, j), ref.getpixel((i, j)))) > 40]
    ok = bool(text) and abs(min(text) - TEXT_AT) <= 1
    print(f"{'ok' if ok else 'FAIL':4s} Restyled: the title from {min(text, default=None)}, on X11 from {TEXT_AT}")
    results.append(ok)


def no_frame(img, rects, title):
    """Around an app's own header bar is the base theme's shadow on the white desktop, not XP's
    frame: no lines, so nothing gets lighter towards the window or has a colour."""
    x, y, w, h, _ = rects[title]
    sides = {"left": [(x - d, y + h // 2) for d in (4, 3, 2)], "right": [(x + w - 1 + d, y + h // 2) for d in (4, 3, 2)],
             "bottom": [(x + w // 2, y + h - 1 + d) for d in (4, 3, 2)], "top": [(x + w // 2, y - d) for d in (4, 3, 2)]}
    px = {k: [img.getpixel(p) for p in v] for k, v in sides.items()}
    ok = all(max(c) == min(c) for v in px.values() for c in v) and all(v[0] >= v[1] >= v[2] for v in px.values())
    print(f"{'ok' if ok else 'FAIL':4s} {title}: the base theme's frame" + ("" if ok else f": {px}"))
    results.append(ok)


img, rects = shot("windows")
for t, active in (("Active", True), ("Inactive", False)):
    frame(img, rects, t)
    results.append(rects[t][4] is active)
if K == 1:
    frame(img, rects, "Dialog", ("close",))
    frame(img, rects, "Message", ())
    # its background reaches into the frame's bottom corners
    x, y, w, h, _ = rects["Message"]
    n = [len({img.getpixel((i, y + h - 1 - j)) for j in range(12)}) for i in (x, x + w - 1)]
    print(f"{'ok' if n == [1, 1] else 'FAIL':4s} Message: square bottom corners: {n} colours")
    results.append(n == [1, 1])
    restyled(img, rects)
    no_frame(img, rects, "Header bar")
    no_frame(img, rects, "Bar last")
same = rects["Active"][2:4] == rects["Inactive"][2:4]
print(f"{'ok' if same else 'FAIL':4s} the focus doesn't change a window's size: {rects['Active'][2:4]}, inactive {rects['Inactive'][2:4]}")
results.append(same)
if K > 1:
    sys.exit(0 if all(results) else 1)

for state in ("hover", "pressed"):
    img, rects = shot(state)
    x, y, w, h, _ = rects["Active"]
    fw = w + 2 * SIDE
    bx, by = fw - BTN_AT["close"][0], BTN_AT["close"][1]
    # (the pointer covers the button's lower right: its tip is 12px from the client's right, 14px down)
    tip = (SIDE + w - 12, 14)
    compare(f"close button, {state}", img, reference(fw, h + 2 * SIDE, True, state), (x - SIDE, y - SIDE),
            [p for p in box(bx, by, *BTN) if p[0] < tip[0] - 2 or p[1] < tip[1] - 2])

for name, active in (("maximized", True), ("maximized-inactive", False)):
    img, rects = shot(name)
    x, y, w, h, focused = rects["Active"]
    ref = maximized(w, active)
    results.append(focused is active and (x, y) == (0, 0))
    if K == 1:
        compare(f"{name}: caption", img, ref, (0, 0), [p for p in box(0, 0, w, MAX_H) if not w // 2 - TEXT <= p[0] < w // 2 + TEXT],
                6 if LUNA else TOL)              # GTK centres the tiles, XP starts them at the left
    for b, (off, top) in MAX_AT.items():
        compare(f"{name}: {b} button", img, ref, (0, 0), box(w - off, top, *BTN))
sys.exit(0 if all(results) else 1)
