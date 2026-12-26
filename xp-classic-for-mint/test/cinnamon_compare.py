#!/usr/bin/env python3
"""Compare a Cinnamon screenshot (test/cinnamon-shot.sh) with XP Classic's parts drawn by
tools/classic.py's draw() (its rings pixel by pixel, written apart from the draw_edge() the
generator uses). Runs in build/venv (Pillow).

usage: cinnamon_compare.py SHOT.png STATE [SCALE]    STATE and SCALE as cinnamon-shot.sh's

At SCALE 2 or 3 every reference is the 1x picture with each pixel repeated. Every part is an edge
round a uniform face, which St stretches exactly, so every check is exact; the parts' contents
(icons, text) are left out. Checks, on the panel (the bottom PANEL_H rows):
  - a background column: ButtonLight, ButtonHilight, then ButtonFace;
  - the start button, START_X in: a push button (pressed in while the menu is open), its logo in
    ButtonText at START_ICON_X (1px right and down pressed);
  - two Quick Launch buttons: the bare taskbar, or (the second, hovered) a thin raised edge;
  - the window buttons (OUT.png.items): push buttons TASK_W - TASK_GAP wide, the focused one
    pressed in over the checkerboard, one asking for attention a flat Hilight block; the title stops
    TASK_TEXT_RIGHT before the picture's edge. Dragged, the focused one the same where it is held, and
    the window list no taller than the panel. Crowded, the narrower unfocused ones (the focused
    one's checkerboard is drawn at TASK_W and St scales it, not compared);
  - the tray: a thin sunken box ending TRAY_RIGHT from the screen edge.
The popups and dialogs: their edges and faces at the places the shot script wrote.
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(1, str(ROOT.parent / "shared/tools"))
sys.path.insert(2, str(ROOT.parent / "shared/test"))
import classic  # noqa: E402
import gen_cinnamon as gc  # noqa: E402
import scheme  # noqa: E402
import stcheck  # noqa: E402
from gen_checks import checkbox, radio  # noqa: E402
from PIL import Image  # noqa: E402
from stcheck import geo, report  # noqa: E402

H = gc.PANEL_H
SCALE = 1
SCH = None


def c(name):
    return SCH.color(name)


def compare(shot, ref, x0, y0, skip=(), device_x=False, device=False):
    """stcheck.compare at SCALE; `device`: x0 and y0 in device pixels."""
    return stcheck.compare(shot, ref, x0, y0, skip, SCALE, device_x or device, device)


def device(ref, dw, dh, n=None):
    """A 1x reference as the shot draws it at a device size dw x dh (not always a multiple of SCALE:
    Cinnamon sizes some boxes in ems): each pixel repeated, then middle columns and rows (an edge's
    face, all alike) removed down to the size. `ref` must be at least ceil(dw / SCALE) wide and tall.
    With `n`, everything inside its n outer rings (n * SCALE device pixels) is clear (not compared)."""
    up = ref.convert("RGBA").resize((ref.width * SCALE, ref.height * SCALE), Image.NEAREST)
    if up.width > dw:
        m, k = up.width // 2, up.width - dw
        left, right = up.crop((0, 0, m, up.height)), up.crop((m + k, 0, up.width, up.height))
        up = Image.new("RGBA", (dw, up.height))
        up.paste(left, (0, 0)), up.paste(right, (m, 0))
    if up.height > dh:
        m, k = up.height // 2, up.height - dh
        top, bottom = up.crop((0, 0, up.width, m)), up.crop((0, m + k, up.width, up.height))
        up = Image.new("RGBA", (up.width, dh))
        up.paste(top, (0, 0)), up.paste(bottom, (0, m))
    if n is not None:
        up.paste((0, 0, 0, 0), (n * SCALE, n * SCALE, dw - n * SCALE, dh - n * SCALE))
    return up


def ceil(v):
    return -(-v // SCALE)


def dev_compare(shot, ref, x, y, skip=()):
    """A device-size reference (device()) at device pixel (x, y); `skip` in device pixels."""
    return stcheck.compare(shot, ref, x, y, skip, 1, True, True)


def bar(w):
    """The bare taskbar, w wide: its top edge's two lines (EDGE_RAISED's outer and inner top-left
    colours), ButtonFace below."""
    img = Image.new("RGB", (w, H), c("ButtonFace"))
    img.paste(c(classic.RAISED[0][0]), (0, 0, w, 1))
    img.paste(c(classic.RAISED[1][0]), (0, 1, w, 2))
    return img


def panel_button(w, rings, face="ButtonFace", gap=0, dither=False):
    """A panel button over the taskbar: `rings` round `face` in the button rows, `gap` bare columns
    after it; with `dither` its face the checkerboard, ButtonHilight where x + y is odd from the
    button's corner."""
    img = bar(w + gap)
    btn = classic.draw(SCH, (w, gc.BUTTON_H), rings, face)
    if dither:
        n = len(rings)
        for y in range(n, gc.BUTTON_H - n):
            for x in range(n, w - n):
                btn.putpixel((x, y), c("ButtonHilight") if (x + y) % 2 else c("ButtonFace"))
    img.paste(btn, (0, gc.BUTTON_Y))
    return img


def inside(w, n):
    """A panel button's inside: (x0, y0, x1, y1) within its n rings."""
    return (n, gc.BUTTON_Y + n, w - n, gc.BUTTON_Y + gc.BUTTON_H - n)


def at(shot, x, y):
    """The shot's colour at 1x pixel (x, y) (its device pixel's centre)."""
    return shot.getpixel((x * SCALE + SCALE // 2, y * SCALE + SCALE // 2))[:3]


PROGRESS = (40, 70)   # the progress state's windows (cinnamon-shot.sh)


def progress_tint(ref, x0, y0, x1, y1, clip):
    """A device-size button reference with Cinnamon's progress overlay: Hilight at PROGRESS_ALPHA over
    (x0, y0)-(x1, y1) left of `clip`. Returns the button with that face clear (compared exactly) and
    the tinted face alone (GL's blend rounds some pixels a level off the exact blend); the column the
    clip cuts is in neither."""
    rest, tint = ref.copy(), Image.new("RGBA", ref.size)
    a = round(255 * gc.PROGRESS_ALPHA)
    hl = c("Hilight")
    for y in range(y0, y1):
        for x in range(x0, min(x1, math.ceil(clip))):
            p = ref.getpixel((x, y))
            if p[3] and x + 1 <= clip:
                tint.putpixel((x, y), tuple(round((h * a + f * (255 - a)) / 255) for h, f in zip(hl, p[:3])) + (255,))
            rest.putpixel((x, y), (0, 0, 0, 0))
    return rest, tint


def panel(shot, state, shot_path):
    out = []
    width = shot.width // SCALE
    top = shot.height // SCALE - H
    x = gc.START_X + gc.START_W + 1           # in the gap before Quick Launch
    bad, worst, n = compare(shot, bar(1), x, top)
    out.append(report(bad == 0, f"taskbar background column at x {x}: {bad} of {n} px differ"))

    pressed = state == "menu-open"
    ref = bar(gc.START_X)
    whole = Image.new("RGB", (gc.START_X + gc.START_W, H))
    whole.paste(ref, (0, 0))
    whole.paste(panel_button(gc.START_W, classic.SUNKEN_SOFT if pressed else classic.BUTTON["normal"]), (gc.START_X, 0))
    i = inside(gc.START_W, 2)
    bad, worst, n = compare(shot, whole, 0, top, (i[0] + gc.START_X, i[1], i[2] + gc.START_X, i[3]))
    out.append(report(bad == 0, f"start button ({'pressed' if pressed else 'normal'}) outside its face: {bad} of {n} px differ, max {worst}"))
    face = c("ButtonFace")   # the logo: its pixels not the face (its edges are smoothed)
    dark = [(xx, yy) for xx in range(gc.START_X + 2, gc.START_X + gc.START_W - 2) for yy in range(gc.BUTTON_Y + 2, gc.BUTTON_Y + gc.BUTTON_H - 2)
            if at(shot, xx, top + yy) != face]
    box = (min(p[0] for p in dark), min(p[1] for p in dark), max(p[0] for p in dark), max(p[1] for p in dark)) if dark else None
    want_x = gc.START_X + gc.START_ICON_X + pressed
    want_y = gc.BUTTON_Y + (gc.BUTTON_H - gc.START_ICON) // 2 + pressed
    ok = box is not None and box[0] == want_x and box[2] - box[0] + 1 == gc.START_ICON and box[1] >= want_y and box[3] < want_y + gc.START_ICON
    out.append(report(ok, f"start logo: its pixels span {box} (want x {want_x}, {gc.START_ICON}px wide, rows {want_y}+)"))

    q0 = gc.START_X + gc.START_W + gc.QUICK_GAP[0]
    for k in range(2):
        hot = state == "hover-launcher" and k == 1
        ref = panel_button(gc.QUICK_W, classic.THIN_RAISED) if hot else bar(gc.QUICK_W)
        xq = q0 + k * gc.QUICK_W
        icon = (gc.QUICK_ICON_X, gc.BUTTON_Y + 3, gc.QUICK_ICON_X + 16, gc.BUTTON_Y + 19)
        bad, worst, n = compare(shot, ref, xq, top, icon)
        out.append(report(bad == 0, f"Quick Launch button {k + 1}{' (hovered)' if hot else ''} at x {xq}: {bad} of {n} px differ outside its icon, max {worst}"))

    items = open(shot_path + ".items").read().split()
    first = q0 + 2 * gc.QUICK_W + gc.QUICK_GAP[1]
    x_first = round(float(items[0].split("+")[0])) // SCALE if items else None
    out.append(report(x_first == first, f"first window button at x {x_first} (want {first})"))
    if state == "drag":   # the dragged button's picture, as the focused one
        reports, held = stcheck.drag(shot_path, H * SCALE)
        out += reports
        items.append(f"{held[0]}+{held[2]}*")
    for k, item in enumerate(items):
        xi, wi = (round(float(v)) for v in item.rstrip("*").split("+"))
        focused = item.endswith("*")
        if state == "crowded" and focused or state == "badge":   # (St scales the checkerboard; the badge covers the buttons)
            continue
        w = ceil(wi) - gc.TASK_GAP
        if focused:
            ref, name, n = panel_button(w, classic.BUTTON["checked"], gap=gc.TASK_GAP, dither=True), "focused, pressed in", 2
        elif state == "attention" and k == 0:
            ref, name, n = panel_button(w, [], "Hilight", gc.TASK_GAP), "asking for attention, a flat Hilight block", 0
        else:
            ref, name, n = panel_button(w, classic.BUTTON["normal"], gap=gc.TASK_GAP), "normal", 2
        S = SCALE
        text = ((gc.TASK_ICON_X - 1) * S, (gc.BUTTON_Y + n) * S, wi - gc.TASK_TEXT_RIGHT * S, (gc.BUTTON_Y + gc.BUTTON_H - n) * S)
        dref, tint = device(ref, wi, H * S), None
        if state == "progress":   # the face inside the edge tinted up to Cinnamon's clip
            clip = max(wi * PROGRESS[k] / 100, 1)
            dref, tint = progress_tint(dref, n * S, (gc.BUTTON_Y + n) * S, wi - (gc.TASK_GAP + n) * S, (gc.BUTTON_Y + gc.BUTTON_H - n) * S, clip)
            name += f", {PROGRESS[k]}% progress"
        bad, worst, cnt = dev_compare(shot, dref, xi, top * S, text)
        out.append(report(bad == 0, f"window button {k + 1} ({name}, {wi // SCALE}px) at device x {xi}: {bad} of {cnt} px differ outside its icon and title, max {worst}"))
        if tint is not None:
            bad, worst, cnt = dev_compare(shot, tint, xi, top * S, text)
            out.append(report(worst <= 1, f"window button {k + 1}'s progress tint: {bad} of {cnt} px differ outside its icon and title, max {worst} (1 allowed)"))

    # the tray: from the screen edge, TRAY_RIGHT bare columns, then the box; its left edge where the
    # box's top line (ButtonShadow) ends
    # (in device pixels: the zone may start at any)
    S = SCALE
    right = (width - gc.TRAY_RIGHT) * S
    row = (top + gc.BUTTON_Y) * S
    x = right - S   # inside the box's right line (S columns)
    while x > shot.width // 2 and shot.getpixel((x - 1, row))[:3] == c("ButtonShadow"):
        x -= 1
    bw = right - x
    ref = bar(ceil(bw) + gc.TRAY_RIGHT)
    ref.paste(classic.draw(SCH, (ceil(bw), gc.BUTTON_H), classic.THIN_SUNKEN), (0, gc.BUTTON_Y))
    ref = device(ref, bw + gc.TRAY_RIGHT * S, H * S)
    bad, worst, n = dev_compare(shot, ref, x, top * S, (S, (gc.BUTTON_Y + 1) * S, bw - S, (gc.BUTTON_Y + gc.BUTTON_H - 1) * S))
    out.append(report(bad == 0 and bw > 40 * S, f"tray box {bw} device px wide at device x {x}: {bad} of {n} px differ outside its content, max {worst}"))
    return out


def menu(shot, shot_path):
    """The open start menu (OUT.png.menu: the sidebar, the main box; device pixels): EDGE_RAISED all
    round; the header the caption gradient inside a column of Menu; the log-off bar Menu below an etched
    line (ButtonShadow over ButtonHilight, a column of Menu from the edge); the sidebar Menu with an
    etched line on its right; the places Menu."""
    out = []
    (sx, sy, sw, sh), (ux, uy, uw, uh) = (geo(g) for g in open(shot_path + ".menu").read().split())
    w, h = uw // SCALE, uh // SCALE
    ring = device(classic.draw(SCH, (ceil(uw), ceil(uh)), classic.RAISED, "Menu"), uw, uh, 2)
    bad, worst, n = dev_compare(shot, ring, ux, uy)
    out.append(report(bad == 0, f"start menu's raised edge ({w}x{h}): {bad} of {n} px differ, max {worst}"))
    x0, y0 = ux // SCALE, uy // SCALE
    # the header: a column of Menu inside the edge, then the caption gradient (ActiveTitle at its
    # left end; St shrinks the ramp smoothly, so its right end within a few levels of GradientActiveTitle)
    face, left, right = at(shot, x0 + 2, y0 + 4), at(shot, x0 + 3, y0 + 4), at(shot, x0 + w - 4, y0 + 4)
    top = at(shot, x0 + w // 2, y0 + 2)
    out.append(report(face == c("Menu") and top == c("Menu"), f"start menu header's face column {face} and row {top} (want Menu)"))
    out.append(report(left == c("ActiveTitle"), f"start menu header's left end {left} (want ActiveTitle {c('ActiveTitle')})"))
    far = max(abs(p - q) for p, q in zip(right, c("GradientActiveTitle")))
    out.append(report(far <= 6, f"start menu header's right end {right} (want GradientActiveTitle {c('GradientActiveTitle')}, within 6)"))
    y = y0 + h - gc.MENU_LOGOFF_H + 1
    for name, x, want in (("left", x0 + 2, ("Menu", "Menu", "Menu")), ("", x0 + 3, ("Menu", "ButtonShadow", "ButtonHilight")),
                          ("right", x0 + w - 3, ("Menu", "Menu", "Menu")), ("", x0 + w - 4, ("Menu", "ButtonShadow", "ButtonHilight"))):
        got = tuple(at(shot, x, y + k) for k in (-1, 0, 1))
        out.append(report(got == tuple(c(k) for k in want), f"log-off bar's line at x {x - x0}: {got} (want {', '.join(want)})"))
    bar = [at(shot, x0 + 10, y + k) for k in range(2, gc.MENU_LOGOFF_H - 3)]   # (under the sidebar: the search field is mid-bar)
    out.append(report(all(p == c("Menu") for p in bar), f"log-off bar: {sum(p != c('Menu') for p in bar)} px not Menu"))
    lx, ly = sx // SCALE, (sy // SCALE) + gc.MENU_HEAD_H
    body = [at(shot, lx + 3, ly + k) for k in range(0, 30)]
    out.append(report(all(p == c("Menu") for p in body), f"start menu sidebar below the header: {sum(p != c('Menu') for p in body)} of 30 px not Menu"))
    line = (at(shot, (sx + sw) // SCALE - 2, ly + 4), at(shot, (sx + sw) // SCALE - 1, ly + 4))
    out.append(report(line == (c("ButtonShadow"), c("ButtonHilight")), f"sidebar's right line {line} (want ButtonShadow, ButtonHilight)"))
    places = [at(shot, x0 + w - 3, y0 + gc.MENU_HEAD_H + k) for k in range(0, 30)]
    out.append(report(all(p == c("Menu") for p in places), f"start menu places beside the edge: {sum(p != c('Menu') for p in places)} of 30 px not Menu"))
    g = [geo(f) for f in open(shot_path + ".scroll").read().split()[:2]]
    if len(g) < 2:
        return out + [report(False, "start menu scroll bar: not shown")]
    (bx, by, bwd, bh), (tx, ty, tw, th) = g[0], g[1]
    sw_ = SCH.need_metrics("scroll bars").scroll_width
    out.append(report(bwd // SCALE == sw_, f"start menu scroll bar {bwd // SCALE}px wide (want {sw_})"))
    # (Cinnamon sizes the thumb in fractions of a pixel, which the geometry rounds away, and St draws
    # its bottom ring at the fraction, blended: that end isn't compared; its top end and sides are)
    thumb = device(classic.draw(SCH, (ceil(tw), ceil(th)), classic.RAISED), tw, th)
    bad, worst, n = dev_compare(shot, thumb, tx, ty, (0, th - 3 * SCALE, tw, th))
    out.append(report(bad == 0, f"scroll thumb ({tw}x{th} device px, its bottom end not compared): {bad} of {n} px differ, max {worst}"))
    track_rows = [r for r in range(by // SCALE, (by + bh) // SCALE) if not ty // SCALE - 1 <= r <= (ty + th) // SCALE]
    if SCH.color("Scrollbar") == SCH.color("ButtonFace"):
        want = lambda x, y: c("ButtonHilight") if (x + y) % 2 == 0 else c("ButtonFace")  # noqa: E731
    else:
        want = lambda x, y: c("Scrollbar")  # noqa: E731
    bad = sum(at(shot, bx // SCALE + x, r) != want(x, r - by // SCALE) for r in track_rows for x in range(sw_))
    out.append(report(bad == 0 and track_rows, f"scroll track: {bad} of {len(track_rows) * sw_} px differ"))
    return out


def dialog(shot, shot_path):
    """A modal dialog (OUT.png.dialog: its box, the title's width, its buttons; device pixels): a
    fixed-size window's frame (EDGE_RAISED, 1px of ButtonFace), ButtonFace inside; each button a push
    button (the focused or default one with the WindowFrame ring), its edges."""
    out = []
    f = open(shot_path + ".dialog").read().split()
    dx, dy, dw, dh = geo(f[0])
    frame = device(classic.draw(SCH, (ceil(dw), ceil(dh)), classic.RAISED + [classic.ring("ButtonFace")]), dw, dh, 4)
    bad, worst, n = dev_compare(shot, frame, dx, dy)
    out.append(report(bad == 0, f"dialog frame ({dw // SCALE}x{dh // SCALE}): {bad} of {n} px differ, max {worst}"))
    for b in f[2:]:
        bx, by, bw, bh = geo(b)
        focused = b.endswith("*")
        rings = classic.BUTTON["default" if focused else "normal"]
        ref = device(classic.draw(SCH, (ceil(bw), ceil(bh)), rings), bw, bh, len(rings))
        bad, worst, n = dev_compare(shot, ref, bx, by)
        out.append(report(bad == 0, f"dialog button {bw // SCALE}x{bh // SCALE}{' (focused)' if focused else ''} at device ({bx}, {by}): {bad} of {n} edge px differ, max {worst}"))
    return out


def popup(shot, shot_path, state):
    """A popup (OUT.png.popup: its box, then the highlighted item; device pixels): a menu EDGE_RAISED
    round Menu (its padding too), the item under the pointer Hilight; a tooltip a 1px WindowFrame line
    round InfoWindow; a balloon (notification, OSDs) the same with BALLOON_RADIUS corners, not compared."""
    out = []
    g = [geo(f) for f in open(shot_path + ".popup").read().split()]
    x, y, dw, dh = g[0]
    w, h = ceil(dw), ceil(dh)
    if state in ("panel-menu", "sound-devices", "sound-player"):
        ref = device(classic.draw(SCH, (w, h), classic.RAISED, "Menu"), dw, dh, gc.DIALOG_SIDE + 2)
        bad, worst, n = dev_compare(shot, ref, x, y)
        out.append(report(bad == 0, f"menu ({w}x{h}): its raised edge and padding, {bad} of {n} px differ, max {worst}"))
        if len(g) > 1:
            hx, hy, hw, hh = g[1]
            got = shot.getpixel((hx + 1, hy + hh // 2))[:3]
            out.append(report(got == c("Hilight"), f"highlighted item {got} (want Hilight {c('Hilight')})"))
        return out
    r = 0 if state == "tooltip" else gc.BALLOON_RADIUS + 1
    ref = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ref.paste(classic.draw(SCH, (w, h), [classic.ring("WindowFrame")], "InfoWindow").convert("RGBA"))
    ref.paste((0, 0, 0, 0), (1, 1, w - 1, h - 1))
    ref.paste(c("InfoWindow") + (255,), (1, 1, 2, h - 1))          # a column of the face inside the line
    ref = device(ref, dw, dh)
    r *= SCALE
    bad, worst, n = dev_compare(shot, ref, x, y, [(0, 0, r, r), (dw - r, 0, dw, r), (0, dh - r, r, dh), (dw - r, dh - r, dw, dh)])
    out.append(report(bad == 0, f"{state} ({w}x{h}): its WindowFrame line round InfoWindow, {bad} of {n} px differ, max {worst}"))
    return out


def menu_checks(shot, shot_path):
    """Check boxes and radio buttons in a menu (OUT.png.checks): gen_checks' 13px pictures, exactly."""
    out = []
    for f in open(shot_path + ".checks").read().split():
        kind, value, x, y, _ = f.split(",")
        ref = (checkbox if kind == "check" else radio)(SCH, value == "on", "normal")
        under = Image.new("RGBA", ref.size, c("Menu") + (255,))
        under.alpha_composite(ref)
        bad, worst, n = compare(shot, under, int(x), int(y), (), device=True)
        out.append(report(bad == 0, f"menu {kind} box ({value}) at device ({x}, {y}): {bad} of {n} px differ, max {worst}"))
    return out


def slider(shot, shot_path):
    """A slider in a menu (OUT.png.slider): the sunken channel SLIDER_TRACK tall, centred, exact right
    of the handle; left of it the fill, Hilight in its inner rows; the handle SLIDER_COLOUR."""
    g, value = open(shot_path + ".slider").read().split()
    x, y, w, h = geo(g)
    lw, lh, r = w // SCALE, h // SCALE, gc.SLIDER_HANDLE
    ref = Image.new("RGBA", (lw, lh))
    t0 = (lh - gc.SLIDER_TRACK) // 2
    ref.paste(classic.draw(SCH, (lw, gc.SLIDER_TRACK), classic.SUNKEN).convert("RGBA"), (0, t0))
    hx = r + (lw - 2 * r) * float(value)
    bad, worst, n = compare(shot, ref, x, y, (0, 0, int(hx + r + 2), lh), device=True)
    out = [report(bad == 0 and n > 0, f"slider {lw}x{lh}: the channel right of the handle, {bad} of {n} px differ, max {worst}")]
    got = shot.getpixel((x + int(hx * SCALE), y + h // 2))[:3]
    out.append(report(got == c(gc.SLIDER_COLOUR), f"slider handle's centre {got} (want {gc.SLIDER_COLOUR})"))
    fill = [shot.getpixel((x + (3 + k) * SCALE, y + (t0 + 2 + j) * SCALE))[:3] for k in range(int(hx) - r - 6) for j in range(gc.SLIDER_FILL)]
    bad = sum(p != c("Hilight") for p in fill)
    out.append(report(bad == 0 and fill, f"slider fill left of the handle: {bad} of {len(fill)} px not Hilight"))
    return out


def calendar(shot, shot_path):
    """The calendar (OUT.png.calendar: a day, today, a weekday name): today's box ActiveTitle; a
    day's cell on the menu's Menu."""
    day, today, _ = (geo(f) for f in open(shot_path + ".calendar").read().split())
    got = shot.getpixel((today[0] + 2 * SCALE, today[1] + today[3] // 2))[:3]
    out = [report(got == c("ActiveTitle"), f"calendar today {got} (want ActiveTitle {c('ActiveTitle')})")]
    got = shot.getpixel((day[0] + SCALE, day[1] + SCALE))[:3]
    out.append(report(got == c("Menu"), f"calendar day's cell {got} (want Menu {c('Menu')})"))
    return out


def switcher(shot, shot_path):
    """The Alt-Tab switcher (OUT.png.switcher: the list, its items, * selected): EDGE_RAISED round
    ButtonFace; the selected item's 2px outline Hilight; every item inside the edge
    (stcheck.inside_edge)."""
    f = open(shot_path + ".switcher").read().split()
    x, y, w, h = geo(f[0])
    # the edge and the face that items overflowing by up to 16px (Cinnamon 6.6: stcheck.inside_edge)
    # leave clear; Cinnamon's scroll arrows are further in
    ref = device(classic.draw(SCH, (ceil(w), ceil(h)), classic.RAISED), w, h, gc.SWITCHER_PAD - 16)
    bad, worst, n = dev_compare(shot, ref, x, y)
    out = [report(bad == 0, f"switcher ({w // SCALE}x{h // SCALE}): its raised edge and a ring of face, {bad} of {n} px differ, max {worst}")]
    for item in f[1:]:
        if item.endswith("*"):
            ix, iy, iw, ih = geo(item)
            got = shot.getpixel((ix + iw // 2, iy))[:3]
            out.append(report(got == c("Hilight"), f"selected item's outline {got} (want Hilight)"))
    out += stcheck.inside_edge(f, 2 * SCALE)
    return out


def badge(shot_path):
    g, pad = open(shot_path + ".badge").read().split()
    return [report(set(pad.split(",")) == {"0"}, f"badge {g}: its label's padding {pad} (want none)")]


def extras(shot, shot_path, state):
    """The parts the other states don't show: the sound applet's devices (its right-click menu) and
    player (its menu, a player button hovered: a thin raised edge round a clear middle), the audio
    device chooser (a dialog), the calendar's events, and the other Alt-Tab styles (a list, or
    coverflow's and timeline's title box: as alt-tab; preview: no list). Every label shown in a popup
    or dialog readable on its background."""
    import json
    out = []
    if state in ("sound-devices", "sound-player"):
        out += popup(shot, shot_path, state)
        out += stcheck.labels(shot_path, c("Menu"))
    if state == "sound-devices":
        texts = [it["text"] for it in json.load(open(shot_path + ".labels"))]
        out.append(report("Speakers" in texts and "Headphones" in texts, "the output devices listed (Speakers, Headphones)"))
    if state == "sound-player":
        bx, by, bw, bh = geo(open(shot_path + ".player").read().split()[0])
        n = bw // SCALE
        sizes = [p + 12 for p in gc.PLAYER_BUTTONS]
        ok = n in sizes and bh == bw
        out.append(report(ok, f"hovered player button {bw}x{bh} device px (want one of {sizes} square)"))
        if ok:
            k = len(classic.THIN_RAISED)
            ref = classic.draw(SCH, (n, n), classic.THIN_RAISED)
            bad, worst, cnt = compare(shot, ref, bx, by, (k, k, n - k, n - k), device=True)
            out.append(report(bad == 0, f"hovered player button: a thin raised edge, {bad} of {cnt} px differ, max {worst}"))
    if state == "audio-chooser":
        out += dialog(shot, shot_path) + stcheck.labels(shot_path, c("ButtonFace"))
    if state == "calendar-events":
        out += stcheck.labels(shot_path, c("InfoWindow"), {
            "calendar-event-time-past": (c(gc.MENU_GRAY), f"MENU_GRAY ({gc.MENU_GRAY})"),
            "calendar-event-countdown": (c(gc.MENU_GRAY), f"MENU_GRAY ({gc.MENU_GRAY})"),
            "calendar-event-summary": (c("MenuText"), "MenuText")})
    if state in ("alt-tab-icons", "alt-tab-thumbnails", "alt-tab-icons-preview", "alt-tab-coverflow", "alt-tab-timeline"):
        out += switcher(shot, shot_path)
    if state == "alt-tab-preview":   # the windows only: Cinnamon lays no list out (6.6: its box at 0,0; 6.8: never placed, NaN)
        place = open(shot_path + ".switcher").read().split()[0].split("+")[0]
        out.append(report(place in ("0,0", "NaN,NaN"), f"no switcher list shown (its box at {place})"))
    return out


EXTRAS = ("sound-devices", "sound-player", "audio-chooser", "calendar-events", "alt-tab-icons", "alt-tab-thumbnails",
          "alt-tab-icons-preview", "alt-tab-preview", "alt-tab-coverflow", "alt-tab-timeline")


def main():
    global SCALE, SCH
    shot_path, state = sys.argv[1], sys.argv[2]
    SCALE = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    SCH = scheme.load((ROOT / "build/scheme.path").read_text().strip())
    shot = Image.open(shot_path).convert("RGB")
    if state in EXTRAS:
        results = extras(shot, shot_path, state)
    elif state == "calendar":
        results = calendar(shot, shot_path)
    elif state == "menu-slider":
        results = slider(shot, shot_path)
    elif state == "badge":
        results = badge(shot_path) + panel(shot, state, shot_path)
    elif state in ("panel-menu", "tooltip", "notification", "volume-osd", "workspace-osd", "resize-popup"):
        results = popup(shot, shot_path, state)
    elif state == "menu-checks":
        results = menu_checks(shot, shot_path)
    elif state in ("alt-tab", "crowded-alt-tab"):
        results = switcher(shot, shot_path)
    elif state in ("dialog", "run-dialog", "end-session", "password-dialog", "restart-osd"):
        results = dialog(shot, shot_path)
    else:
        results = panel(shot, state, shot_path) + (menu(shot, shot_path) if state == "menu-open" else [])
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
