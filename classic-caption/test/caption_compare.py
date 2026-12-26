#!/usr/bin/env python3
"""Compare caption-shot.sh's shots with XP's caption layout: the window icon and the title at
XP's places, and nothing else on the frame touched.

Each shot with the extension (windows.png, maximized.png) is diffed against the same frames with
no title and the extension off (plain.png, plain-max.png): the theme's own drawing at that
scale, so every changed pixel is the extension's. XP's places are written here, as measured on
real XP screenshots, not read from the theme's CSS,
which declares them for the extension (that would test it against itself):

  Luna (fixed frame)  icon box at (5, 7) from the frame's corner; maximized (2, 4) from the
                      screen's; the text 4px after it (CaptionMargins), and at least 3px before
                      the leftmost button
  Classic             icon box 2px into the caption, centred in it (maximized: 2px from the
                      screen edge, (CH - 16) // 2 rows down); the text 2px after it, at least
                      2px before the leftmost button

A dialog has no icon (XP draws none); its title starts at the icon's place (not measured on XP).
The title is centred on the icon's box: its Pango layout box (titles.json), so its ink starts at
the layout's ink offset. The font is DejaVu Sans, not XP's Tahoma: only the text's place is
compared, never its glyphs. The icon must be the window's 16px icon, enlarged by whole pixels
(NEAREST) and blended over the caption; it is shown only whole, where it fits before the text's
right bound (a narrow window). Which buttons Muffin kept is read from the plain shot (each slot
compared with the theme's button), so the bound follows a narrow window's buttons too.

usage: caption_compare.py THEME-DIR SHOT-DIR      (THEME-DIR: a build/XP-*-for-Mint; run with
                                                  that theme's build/venv python)
"""
import json
import sys
from pathlib import Path

from PIL import Image

THEME = Path(sys.argv[1]).resolve()
SHOTS = Path(sys.argv[2])
ROOT = THEME.parent.parent                       # xp-luna-for-mint or xp-classic-for-mint
LUNA = (ROOT / "build/msstyles.path").exists()
ICON = 16
ICON_FILE = "/usr/share/icons/mate/16x16/apps/accessories-text-editor.png"   # caption-shot.sh's
SHADOW = 1     # Luna's active title has a 1px 1px text-shadow (gen_css): its ink reaches 1px further

if LUNA:
    sys.path.insert(0, str(ROOT / "test"))
    import xpref  # noqa: E402
    TH = xpref.theme()
else:
    sys.path.insert(0, str(ROOT / "tools"))
    import classic  # noqa: E402
    import scheme  # noqa: E402
    SCH = scheme.load((ROOT / "build/scheme.path").read_text().strip())
    G = classic.frame_geometry(SCH, True)

results = []


def report(ok, name, detail):
    print(f"{'ok' if ok else 'FAIL':4s} {name:44s} {detail}")
    results.append(ok)


def layout(w, maximized, active):
    """XP's places for a frame w logical px wide: icon box (x, y), text gap after the icon, gap
    before the buttons, and the button slots [(name, x, y, image)] rightmost first."""
    if LUNA:
        if maximized:
            icon, y, offs, cap = (2, 4), 2, (23, 46, 69), TH.draw("window", "maxcaption", 1 if active else 2, (w, 26))
        else:
            icon, y, offs, cap = (5, 7), 5, (26, 49, 72), TH.draw("window", "caption", 1 if active else 2, (w, 29))
        names = ("close", "restore" if maximized else "maximize", "minimize")
        slots = [(n, w - o, y, xpref.button(TH, cap, n, 1 if active else 5, w - o, y).convert("RGB"))
                 for n, o in zip(names, offs)]
        return icon, 4, 3, slots
    f, ch, (bw, bh) = (0 if maximized else G["frame"]), G["caption"], G["button"]
    right = w - f - 2
    slots = [(n, x, f + 2, classic.caption_button(SCH, "restore" if (n == "maximize" and maximized) else n,
                                                  False, (bw, bh)).convert("RGB"))
             for n, x in (("close", right - bw), ("maximize", right - 2 * bw - 2), ("minimize", right - 3 * bw - 2))]
    return (f + 2, f + (ch - ICON) // 2), 2, 2, slots


def near(a, b, tol):
    return max(abs(a[i] - b[i]) for i in range(3)) <= tol


def check(name, shot, plain, win, plain_win, titles, k):
    fx, fy, fw, fh = win["frame"]
    top = win["client"][1] - fy                   # the title bar's height, screen px
    if win["frame"] != plain_win["frame"]:
        report(False, f"{name}: frame", f"moved between the shots: {win['frame']} vs {plain_win['frame']}")
        return
    w = fw // k
    (ix, iy), text_gap, button_gap, slots = layout(w, win["maximized"], win["focused"])

    # the buttons Muffin kept (the plain shot's slots against the theme's buttons) bound the text
    kept = []
    for n, bx, by, img in slots:
        big = img.resize((img.width * k, img.height * k), Image.NEAREST).load()
        px = [(x, y) for y in range(img.height * k) for x in range(img.width * k)]
        same = sum(near(plain[fx + bx * k + x, fy + by * k + y], big[x, y], 2) for x, y in px)
        if same >= 0.9 * len(px):
            kept.append((n, bx))
    if not kept:
        report(False, f"{name}: buttons", "none found in the plain shot")
        return
    bound = min(bx for _, bx in kept) - button_gap  # the text's (and icon's) right end, logical
    dialog = win["dialog"]
    text_x = ix if dialog else ix + ICON + text_gap
    icon_shown = not dialog and ix + ICON <= bound

    changed = {(x, y) for y in range(top) for x in range(fw)
               if shot[fx + x, fy + y] != plain[fx + x, fy + y]}
    in_icon = lambda x, y: ix * k <= x < (ix + ICON) * k and iy * k <= y < (iy + ICON) * k  # noqa: E731
    shadow = SHADOW if LUNA and win["focused"] else 0
    in_text = lambda x, y: text_x * k <= x < (bound + shadow) * k  # noqa: E731

    # the icon: the window's own, at XP's place, exact where opaque (blended edges within 2)
    if icon_shown:
        icon = Image.open(ICON_FILE).convert("RGBA")
        icon = icon.resize((ICON * k, ICON * k), Image.NEAREST).load()
        worst_solid = worst_soft = 0
        for y in range(ICON * k):
            for x in range(ICON * k):
                r, g, b, a = icon[x, y]
                under = plain[fx + ix * k + x, fy + iy * k + y]
                want = tuple(round((c * a + u * (255 - a)) / 255) for c, u in zip((r, g, b), under))
                got = shot[fx + ix * k + x, fy + iy * k + y]
                d = max(abs(p - q) for p, q in zip(got, want))
                if a == 255:
                    worst_solid = max(worst_solid, d)
                else:
                    worst_soft = max(worst_soft, d)
        report(worst_solid == 0 and worst_soft <= 2, f"{name}: icon at ({ix}, {iy})",
               f"max error {worst_solid} opaque, {worst_soft} blended")
    elif not dialog:   # (a dialog's title starts in the icon's box: its ink's place shows an icon)
        stray = sum(in_icon(x, y) for x, y in changed)
        report(stray == 0, f"{name}: no icon (no room)", f"{stray} px changed")

    # nothing else on the frame: the buttons, the frame and the caption past the text's room
    outside = [(x, y) for x, y in changed if not (icon_shown and in_icon(x, y)) and not in_text(x, y)]
    detail = f"{len(outside)} px changed" + (f", first at {min(outside)}" if outside else "")
    report(not outside, f"{name}: only icon and title changed (to x {bound + shadow})", detail)

    # the title: its ink where XP's place puts the layout, the long one filling its room. Its left
    # edge and its bottom (the baseline, or a descender's end) are compared: hinting at 1x snaps
    # ascenders a row up, which 2x/3x don't (the top moved by up to a logical pixel, the baseline
    # not), and a glyph's bearing is fractional (within a device pixel at 2x/3x)
    ink = [(x, y) for x, y in changed if in_text(x, y) and not (icon_shown and in_icon(x, y))]
    t = titles.get(win["title"])
    if t is None:
        return
    room = bound - text_x
    if not ink:
        report(room < 12, f"{name}: title", f"none drawn (room {room} px)")
        return
    ex, ey, eh = t["ink"][0], t["ink"][1], t["ink"][3]
    lh = t["logical"][3]
    want_x = (text_x + ex) * k
    want_y = (iy + int((ICON - lh) / 2) + ey + eh) * k
    got_x, got_y = min(x for x, _ in ink), max(y for _, y in ink) + 1
    tol = k - 1
    report(abs(got_x - want_x) <= tol and want_y - tol <= got_y <= want_y + shadow * k + tol, f"{name}: title at x {text_x}",
           f"ink's left and bottom {got_x}, {got_y}; expected {want_x}, {want_y}")
    if t["logical"][2] > room:
        end = max(x for x, _ in ink) // k + 1
        report(end >= bound - 12, f"{name}: long title fills its room",
               f"ink ends at x {end}, the room at {bound}")
    else:
        got_w, want_w = max(x for x, _ in ink) + 1 - got_x, (t["ink"][2] + shadow) * k
        report(abs(got_w - want_w) <= 2 * k, f"{name}: whole title", f"ink {got_w} px wide; expected {want_w}")


def load(n):
    return Image.open(SHOTS / n).convert("RGB")


def caption_shown(shot_name, title, k):
    """The window's icon is at its place, and so its caption is shown."""
    shot = Image.open(SHOTS / f"{shot_name}.png").convert("RGB").load()
    win = next(w for w in json.loads((SHOTS / f"{shot_name}.json").read_text()) if w["title"] == title)
    (ix, iy), _, _, _ = layout(win["frame"][2] // k, False, win["focused"])
    icon = Image.open(ICON_FILE).convert("RGBA").resize((ICON * k, ICON * k), Image.NEAREST)
    x0, y0 = win["frame"][0] + ix * k, win["frame"][1] + iy * k
    solid = [(x, y) for y in range(icon.height) for x in range(icon.width) if icon.getpixel((x, y))[3] == 255]
    n = sum(shot[x0 + x, y0 + y] != icon.getpixel((x, y))[:3] for x, y in solid)
    report(n == 0, f"{shot_name}, {title}: its caption", f"{n} of the icon's {len(solid)} opaque px differ")


if (SHOTS / "wayland.json").exists():        # wayland-shot.sh's
    print(f"{THEME.name}, Wayland")
    for name in ("wayland", "restored"):
        caption_shown(name, "Untitled - Notepad (X11)", 1)
    sys.exit(0 if all(results) else 1)


titles = json.loads((SHOTS / "titles.json").read_text())
first = load("windows.png")
# a window that hasn't drawn its first frame shows nothing, caption included (Muffin's frame
# comes with that frame); once it has, its caption is there
before, early, late = load("slow-before.png"), load("slow-early.png"), load("slow-late.png")
k = first.width // 640                           # caption-shot.sh's screen is 640 x 400 logical
# only where the slow window goes, left of the focused window it covers (the panel gains a
# button, and that window's frame changes as focus moves; Luna's border colour with it), where
# its icon and title would be
area = tuple(v * k for v in (150, 150, 320, 300))
n = sum(a != b for a, b in zip(before.crop(area).tobytes(), early.crop(area).tobytes()))
report(n == 0, "slow window: nothing before its first frame", f"{n} bytes changed")
box = tuple(v * k for v in (150, 150, 450, 175))     # the slow window's caption row
n = sum(a != b for a, b in zip(before.crop(box).tobytes(), late.crop(box).tobytes()))
report(n > 0, "slow window: its frame and caption after it", f"{n} bytes changed")
# windows Muffin doesn't announce as opening (minimized from the start, or on another workspace)
for shot_name, title in (("minimized", "Started minimized"), ("workspace", "Opened elsewhere")):
    caption_shown(shot_name, title, k)
print(f"{THEME.name}, {k}x")
for shot_name, plain_name, json_name, plain_json in (("windows.png", "plain.png", "windows.json", "plain.json"),
                                                     ("maximized.png", "plain-max.png", "maximized.json", None)):
    shot, plain = load(shot_name).load(), load(plain_name).load()
    wins = json.loads((SHOTS / json_name).read_text())
    plains = {w["id"]: w for w in json.loads((SHOTS / (plain_json or json_name)).read_text())}
    for win in wins:
        if shot_name == "maximized.png" and not win["maximized"]:
            continue                             # under the maximized window
        name = ("max: " if win["maximized"] else "") + win["title"][:24]
        check(name, shot, plain, win, plains[win["id"]], titles, k)

# switched off: Muffin's own title back, nothing of the extension's left (the icon box and the
# left of the caption as the plain frame: Muffin centres its title, far from there)
off, plain = load("disabled.png").load(), load("plain-max.png").load()
mx = next(w for w in json.loads((SHOTS / "maximized.json").read_text()) if w["maximized"])
(ix, _), _, _, _ = layout(mx["frame"][2] // k, True, True)
top = mx["client"][1] - mx["frame"][1]
left = [(x, y) for y in range(top) for x in range((ix + ICON + 60) * k)
        if off[mx["frame"][0] + x, mx["frame"][1] + y] != plain[mx["frame"][0] + x, mx["frame"][1] + y]]
report(not left, "disabled: no icon or title left behind", f"{len(left)} px changed")

sys.exit(0 if all(results) else 1)
