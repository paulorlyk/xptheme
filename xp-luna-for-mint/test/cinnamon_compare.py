#!/usr/bin/env python3
"""Compare a Cinnamon screenshot (test/cinnamon-shot.sh) with XP's taskbar drawn from
luna.msstyles. Runs in build/venv (Pillow).

usage: cinnamon_compare.py SHOT.png STATE [SCALE]    STATE and SCALE as cinnamon-shot.sh's

At SCALE 2 or 3 every reference is XP's 1x picture with each pixel repeated (the theme's images
are pixel SVGs, which St rasterises at the screen's scale).

Checks, on the bottom 30 rows (the panel):
  - the panel's background column: TaskBar.BackgroundBottom, exactly;
  - the start button at x 0, 99 wide: Start::Button (normal / hot / pressed) over the taskbar,
    exactly, outside its logo and label; the logo white, 18px, 8px in;
  - two Quick Launch buttons from x 106, 23 wide: the bare taskbar outside their icons, or (the
    second, hovered) TaskBar::Toolbar.Button state 2;
  - the window buttons from x 158, 160 wide: TaskBand::Toolbar.Button over the taskbar,
    exactly, outside the icon and title (which must stop 8px before the edge, though the
    second's is too long); the first normal (or FlashButton when it asks for
    attention), the second, focused, pressed (3); dragged, the same where it is held, and the
    window list no taller than the panel;
  - the tray: TrayNotify.Background drawn wide (gen_cinnamon), exactly from its left edge to
    the screen's, outside the icons and clock.
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(1, str(ROOT.parent / "shared/tools"))
sys.path.insert(2, str(ROOT.parent / "shared/test"))
import gen_cinnamon as gc  # noqa: E402
import msstyles  # noqa: E402
import stcheck  # noqa: E402
from stcheck import report  # noqa: E402
from PIL import Image  # noqa: E402

H = gc.PANEL_H


def over_bar(th, part_img):
    bar = th.draw("taskbar", "backgroundbottom", 1, (part_img.width, H))
    bar.alpha_composite(part_img)
    return bar.convert("RGB")


def progress_tint(th, ref, clip):
    """A window button with a window's progress: Chunk's green at PROGRESS_ALPHA over the button's face
    (inside its outer line), left of `clip`. Returns the button with its face clear (compared exactly)
    and the tinted face alone (GL's blend rounds some pixels a level off the exact blend)."""
    face = th.draw("taskband::toolbar", "button", 1, (gc.TASK_W, H)).getchannel("A")
    green = th.color("progress", "chunk", None, "FillColorHint")
    a = round(255 * gc.PROGRESS_ALPHA)
    rest, tint = ref.convert("RGBA"), Image.new("RGBA", ref.size)
    for y in range(1, H - 1):
        for x in range(1, min(clip, gc.TASK_W - 1)):
            if all(face.getpixel((x + dx, y + dy)) for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                f = ref.getpixel((x, y))
                tint.putpixel((x, y), tuple(round((g * a + v * (255 - a)) / 255) for g, v in zip(green, f)) + (255,))
                rest.putpixel((x, y), (0, 0, 0, 0))
    return rest, tint


SCALE = 1


def compare(shot, ref, x0, y0, skip, device_x=False):
    """stcheck.compare at SCALE."""
    return stcheck.compare(shot, ref, x0, y0, skip, SCALE, device_x)


MIDDLE_TOLERANCE = 4
THUMB_TOLERANCE = 6   # the start menu's scroll thumb's stretched middle (see scroll_check)


def crowded(th, shot, shot_path, x0, top):
    """Narrowed window buttons (their places from OUT.png.items, device pixels): each must be XP's
    button at its width, its edges kept and the middle stretched, outside its icon and title. A width
    of an odd number of device pixels is XP's at the next whole width with the middle cut short
    (Luna's button middle is nearly uniform across). The edges (sizing margins) must be exact; the
    middle may differ by MIDDLE_TOLERANCE: XP stretches the source bitmap's middle by nearest neighbour,
    St shrinks the 160px picture's smoothly, and the middle varies slightly in a few rows."""
    out = []
    items = [(float(x), int(w.rstrip("*")), w.endswith("*"))
             for x, w in (i.split("+") for i in open(shot_path + ".items").read().split())]
    out.append(report(len(items) == 8 and round(items[0][0]) == x0 * SCALE and items[0][1] < gc.TASK_W * SCALE,
                      f"8 window buttons from x {x0}, narrowed: {[w for _, w, _ in items]} device px"))
    left, right = (m * SCALE for m in msstyles._ints(th.prop("taskband::toolbar", "button", None, "SizingMargins"))[:2])
    for k, (x, wd, focus) in enumerate(items):
        w = -(-wd // SCALE)
        big = over_bar(th, th.draw("taskband::toolbar", "button", 3 if focus else 1, (w, H)))
        big = big.resize((w * SCALE, H * SCALE), Image.NEAREST)
        ref = Image.new("RGB", (wd, H * SCALE))
        ref.paste(big.crop((0, 0, wd - right, H * SCALE)), (0, 0))
        ref.paste(big.crop((big.width - right, 0, big.width, H * SCALE)), (wd - right, 0))
        skip = ((gc.TASK_ICON_X - 2 - gc.TASK_SHIFT) * SCALE, 4 * SCALE, wd - (gc.TASK_TEXT_RIGHT - gc.TASK_SHIFT) * SCALE, 26 * SCALE)
        n = bad = worst = edge_bad = 0
        for yy in range(ref.height):
            for xx in range(wd):
                if skip[0] <= xx < skip[2] and skip[1] <= yy < skip[3]:
                    continue
                e = max(abs(a - b) for a, b in zip(ref.getpixel((xx, yy)), shot.getpixel((round(x) + xx, top * SCALE + yy))))
                n += 1
                bad += e > 0
                worst = max(worst, e)
                edge_bad += e > 0 and (xx < left or xx >= wd - right)
        out.append(report(edge_bad == 0 and worst <= MIDDLE_TOLERANCE,
                          f"narrowed window button {k + 1}{' (focused)' if focus else ''}, {wd} device px at device x {round(x)}: "
                          f"edges {edge_bad} px differ; {bad} of {n} px outside its icon and title, max {worst} (allowed {MIDDLE_TOLERANCE} in the middle)"))
    return out


def menu(th, shot, shot_path):
    """The open start menu (its places from OUT.png.menu, device pixels): the bars across it are
    StartPanel's pictures where no button, avatar or name covers them: the log-off bar along the bottom
    (its left 15 and right 10 columns, beside the sidebar's buttons and the search row on it); the header across the menu top,
    the user pane drawn MENU_HEAD_H - 2 tall, its left 40 and right 40 columns, and the orange line
    below it all along), and the programs list's colour (the sidebar) between them."""
    out = []
    (sx, sy, sw, sh), (ux, uy, uw, uh) = [   # the sidebar, the main box
        tuple(int(v) for v in g.replace("+", ",").replace("x", ",").split(","))
                                          for g in open(shot_path + ".menu").read().split()]
    head = Image.new("RGBA", (uw // SCALE, gc.MENU_HEAD_H))
    head.alpha_composite(th.draw("startpanel", "userpane", 1, (uw // SCALE, gc.MENU_HEAD_H - 2)))
    orange = th.draw("startpanel", "placeslist", 1, (8, 8)).getpixel((0, 1))
    head.paste(orange, (0, gc.MENU_HEAD_H - 2, head.width, gc.MENU_HEAD_H))
    w = -(-sw // SCALE)   # the sidebar may be a half pixel wide: its right columns are measured from its right edge
    for name, ref, x0, y0, cols, rows, right in (
            ("log-off bar", th.draw("startpanel", "logoff", 1, (uw // SCALE, gc.MENU_LOGOFF_H)), ux, uy + uh - gc.MENU_LOGOFF_H * SCALE,
             list(range(15)) + list(range(uw // SCALE - 10, uw // SCALE)), range(gc.MENU_LOGOFF_H), uw - uw // SCALE * SCALE),
            ("header", head, ux, uy, list(range(40)) + list(range(uw // SCALE - 40, uw // SCALE)), range(gc.MENU_HEAD_H), uw - uw // SCALE * SCALE),
            ("orange line", head, ux, uy, range(uw // SCALE), range(gc.MENU_HEAD_H - 2, gc.MENU_HEAD_H), 0)):
        ref = ref.resize((ref.width * SCALE, ref.height * SCALE), Image.NEAREST)
        bad = n = worst = 0
        for yy in (y * SCALE + k for y in rows for k in range(SCALE)):
            for xx in (x * SCALE + k for x in cols for k in range(SCALE)):
                p = ref.getpixel((xx, yy))
                q = shot.getpixel((x0 + xx + (right if xx >= ref.width // 2 else 0), y0 + yy))
                if p[3] < 255:   # the user pane's rounded corners: over the menu, not checked
                    continue
                e = max(abs(a - b) for a, b in zip(p[:3], q[:3]))
                n += 1
                bad += e > 0
                worst = max(worst, e)
        out.append(report(bad == 0, f"start menu {name} at device ({x0}, {y0}): {bad} of {n} px differ, max {worst}"))
    places = th.draw("startpanel", "proglist", 1, (w, 8)).getpixel((w // 2, 4))[:3]   # the sidebar is the programs list
    got = [shot.getpixel((sx + 4 * SCALE, sy + sh - gc.MENU_LOGOFF_H * SCALE - 1 - k))[:3] for k in range(40 * SCALE)]
    bad = sum(g != places for g in got)
    out.append(report(bad == 0, f"start menu sidebar just above the log-off bar: {bad} of {len(got)} px not the programs list's {places}"))
    out += scroll_check(th, shot, shot_path)
    return out


def sample_row(img, y):
    """An RGBA picture's row at `y`, between two rows their blend as GL samples it (premultiplied)."""
    i = math.floor(y)
    f = y - i
    a, b = (min(max(k, 0), img.height - 1) for k in (i, i + 1))
    out = []
    for x in range(img.width):
        p, q = img.getpixel((x, a)), img.getpixel((x, b))
        out.append([(1 - f) * u * p[3] / 255 + f * v * q[3] / 255 for u, v in zip(p[:3], q[:3])] + [((1 - f) * p[3] + f * q[3]) / 255])
    return out


def scroll_check(th, shot, shot_path):
    """The start menu's scroll bar (OUT.png.scroll: the bar, its thumb, the thumb's unrounded length;
    device pixels) as XP draws it, SCROLL_W wide: ScrollBar.LowerTrackVert, and over it ThumbBtnVert
    (normal) with GripperVert centred. Cinnamon's thumb is the visible part of the list, so its
    length has a fraction set by the installed apps, and St draws its bottom end (SizingMargins and a
    row: the picture's slice) and the gripper (exactly centred, so also half a pixel off XP's place
    when the length is odd) that fraction off the pixels: each row there is the blend of the two it
    lies between, within a level (exact without a fraction). The stretched middle, a 3-row texture St
    stretches smoothly, and the texture's row in each end are within THUMB_TOLERANCE."""
    fields = open(shot_path + ".scroll").read().split()
    if len(fields) < 3:
        return [report(False, "start menu scroll bar: not shown")]
    (bx, by, bw, bh), (_, ty, tw, tht) = (stcheck.geo(f) for f in fields[:2])
    length = float(fields[2])
    S = SCALE
    w, h = bw // S, bh // S
    out = [report(w == gc.SCROLL_W and tw == bw, f"start menu scroll bar {w}x{h} (want {gc.SCROLL_W} wide), "
                  f"thumb {tw // S} wide, {length:.2f} device px long at {(ty - by) // S}")]
    big = lambda im: im.convert("RGBA").resize((im.width * S, im.height * S), Image.NEAREST)  # noqa: E731
    track = big(th.draw("scrollbar", "lowertrackvert", 1, (w, h)))
    thumb = big(th.draw("scrollbar", "thumbbtnvert", 1, (w, -(-tht // S))))
    grip = big(th._source("scrollbar", "grippervert", None, 1))
    m = 6 * S                                # an end's rows
    end = length - m                         # where the bottom end starts
    grip_y = (length - grip.height) / 2
    grip_x = (w * S - grip.width + S) // 2   # XP rounds up: (17 - 8 + 1) / 2
    blended = 0 if length == tht else 1
    bad = n = worst = 0
    for yy in range(h * S):
        row = [[*p[:3], 1] for p in sample_row(track, yy)]
        y, tol = yy - (ty - by), 0
        if 0 <= y < tht:
            layers = []
            if y < m:
                layers.append((0, sample_row(thumb, y)))
                tol = THUMB_TOLERANCE if y >= m - S else 0
            elif y + 0.5 < end:
                layers.append((0, sample_row(thumb, m)))
                tol = THUMB_TOLERANCE
            else:
                layers.append((0, sample_row(thumb, thumb.height - m + y - end)))
                tol = THUMB_TOLERANCE if y < end + S else blended
            tols = [tol] * bw
            if grip_y <= y + 0.5 < grip_y + grip.height:
                g = sample_row(grip, y - grip_y)
                layers.append((grip_x, g))
                for k, p in enumerate(g):
                    if p[3] == 1:            # opaque: no texture shows through
                        tols[grip_x + k] = 0 if grip_y == int(grip_y) else 1
            for x0, pixels in layers:
                for k, p in enumerate(pixels):
                    row[x0 + k] = [c + (1 - p[3]) * d for c, d in zip(p[:3], row[x0 + k])] + [1]
        else:
            tols = [0] * bw
        for xx in range(bw):
            e = max(abs(round(a) - b) for a, b in zip(row[xx][:3], shot.getpixel((bx + xx, by + yy))[:3]))
            n += 1
            bad += e > tols[xx]
            worst = max(worst, e)
    out.append(report(bad == 0, f"start menu scroll bar: {bad} of {n} px differ (the thumb's middle within {THUMB_TOLERANCE}), max {worst}"))
    return out


def dialog(th, shot, shot_path):
    """An open modal dialog (its places from OUT.png.dialog, device pixels), DIALOG_W wide: the applet
    menus' raised edge round Btnface (popup_edge), the body Btnface to its bottom row, and each button
    Button.PushButton over it (state 5 focused or the default, else 1), see button_check."""
    out = []
    fields = open(shot_path + ".dialog").read().split()
    geo = lambda g: tuple(int(v) for v in g.rstrip("*").replace("+", ",").replace("x", ",").split(","))  # noqa: E731
    dx, dy, dw, dh = geo(fields[0])
    w, h = dw // SCALE, dh // SCALE
    side = gc.DIALOG_SIDE
    body = gc.run_colour(th)
    ok = w == gc.DIALOG_W
    out.append(report(ok, f"dialog {w}x{h} at device ({dx}, {dy}): {w} wide (want {gc.DIALOG_W})"))
    # (measured from the dialog's bottom edge: its height may be half a pixel out at 2x, a label's)
    out += popup_edge(th, lambda x, y: shot.getpixel((x, y))[:3], dx, dy, dw, dh, "dialog")
    want = body   # the body's bottom row, inside the edge
    got = [shot.getpixel((dx + (side + 1) * SCALE + k, dy + dh - (side + 2) * SCALE)) for k in range((w - 2 * side - 2) * SCALE)]
    bad = sum(g[:3] != want for g in got)
    out.append(report(bad == 0, f"body's bottom row: {bad} of {len(got)} px not the dialogs' body colour {want}"))
    for i, f in enumerate(fields[2:]):
        out.append(button_check(th, shot, *geo(f), 5 if f.endswith("*") else 1, body, f"dialog button {i + 1}"))
    return out


def calendar(th, shot, shot_path):
    """The calendar applet's popup (OUT.png.calendar: a day of this month, today, a weekday name;
    device pixels) in XP's month calendar colours: the day's digits black (its darkest pixel), today's
    box ActiveCaption, the weekday name's darkest pixel ActiveCaption's (text on the white menu)."""
    hexrgb = lambda v: tuple(int(v[i:i + 2], 16) for i in (1, 3, 5))  # noqa: E731
    boxes = [tuple(int(v) for v in f.replace("+", ",").replace("x", ",").split(",")) for f in open(shot_path + ".calendar").read().split()]
    pix = lambda b: [shot.getpixel((x, y))[:3] for x in range(b[0], b[0] + b[2]) for y in range(b[1], b[1] + b[3])]  # noqa: E731
    out = []
    darkest = min(pix(boxes[0]), key=sum)
    out.append(report(max(darkest) <= 40, f"calendar day at device {boxes[0][:2]}: darkest pixel {darkest} (black text)"))
    title = hexrgb(th.sys("ActiveCaption"))
    x, y, w, h = boxes[1]
    corner = shot.getpixel((x + w // 2, y + 1))[:3]   # its top edge's middle (the corners are rounded)
    out.append(report(corner == title, f"calendar today's box at device ({x}, {y}): {corner} (want ActiveCaption {title})"))
    near = min(pix(boxes[2]), key=lambda p: sum(abs(a - b) for a, b in zip(p, title)))
    out.append(report(sum(abs(a - b) for a, b in zip(near, title)) <= 30, f"calendar weekday name: nearest pixel {near} to ActiveCaption {title}"))
    return out


def slider(th, shot, shot_path):
    """A slider in an applet menu (OUT.png.slider: its box, device pixels, and its value): XP's track
    (TrackBar.Track drawn SLIDER_TRACK tall across it, centred rounding up), exact right of the
    handle's circle (Cinnamon's cairo: SLIDER_COLOUR at its centre); left of it the
    fill, the thumb's green accent along the track's inner rows (but its rounded start)."""
    geo, value = open(shot_path + ".slider").read().split()
    x, y, w, h = (int(v) for v in geo.replace("+", ",").replace("x", ",").split(","))
    S, r = SCALE, gc.SLIDER_HANDLE
    lw, lh = w // S, h // S
    ref = Image.new("RGBA", (lw, lh))
    ref.alpha_composite(th.draw("trackbar", "track", 1, (lw, gc.SLIDER_TRACK)), (0, -(-(lh - gc.SLIDER_TRACK) // 2)))
    ref = ref.resize((lw * S, lh * S), Image.NEAREST)
    hx = (r + (lw - 2 * r) * float(value)) * S   # the handle's centre
    bad = n = worst = 0
    for yy in range(lh * S):
        for xx in range(lw * S):
            p = ref.getpixel((xx, yy))
            if p[3] < 255 or abs(xx + 0.5 - hx) <= (r + 1) * S or xx < hx:   # the handle, and the fill (below)
                continue
            e = max(abs(a - b) for a, b in zip(p[:3], shot.getpixel((x + xx, y + yy))[:3]))
            n += 1
            bad += e > 0
            worst = max(worst, e)
    out = [report(bad == 0 and n > 0, f"slider {w}x{h} at device ({x}, {y}): XP's track, {bad} of {n} px differ, max {worst}")]
    accent = tuple(int(th.sys(gc.SLIDER_COLOUR)[i:i + 2], 16) for i in (1, 3, 5))
    got = shot.getpixel((x + int(hx), y + h // 2))[:3]
    out.append(report(got == accent, f"slider handle's centre {got} (want {gc.SLIDER_COLOUR} {accent})"))
    # the fill: the track's inner rows left of the handle in the accent, right of it XP's track
    top = -(-(lh - gc.SLIDER_TRACK) // 2) + 1
    left = [shot.getpixel((x + 2 * S + k, y + top * S + j))[:3] for k in range(int(hx) - (r + 3) * S) for j in range(gc.SLIDER_FILL * S)]
    green = th.color("trackbar", "thumb", None, "AccentColorHint")[:3]
    bad = sum(p != green for p in left)
    out.append(report(bad == 0 and left, f"slider fill left of the handle: {bad} of {len(left)} px not the thumb's green accent"))
    return out


def badge(shot, shot_path):
    """A window button's notification count (OUT.png.badge: the badge, device pixels, and its label's
    padding): Cinnamon's red disc (XP has none). The window list sizes the disc from the label's
    natural width and centres the label in it, so the label must have no padding (the theme's window
    button label padding once moved the digit left of the disc). The disc's middle row is red."""
    geo, pad = open(shot_path + ".badge").read().split()
    x, y, w, h = (int(v) for v in geo.replace("+", ",").replace("x", ",").split(","))
    out = [report(set(pad.split(",")) == {"0"}, f"badge {w}x{h} at device ({x}, {y}): its label's padding {pad} (want none)")]
    red = (0xe7, 0x4b, 0x37)
    edge = [shot.getpixel((x + k, y + h // 2))[:3] for k in (1, w - 2)]
    out.append(report(all(max(abs(a - b) for a, b in zip(p, red)) <= 60 for p in edge), f"badge disc's sides {edge} (Cinnamon's red {red})"))
    return out


def popup(th, shot, shot_path, state):
    """A popup (OUT.png.popup: its box, then the highlighted menu item; device pixels) in its XP
    colours: a menu XP's raised edge on Btnface, the item under the pointer MenuHilight; a tooltip,
    notification or OSD a 1px black border (INFO_TEXT) round INFO_BK (a balloon's rounded corners,
    BALLOON_RADIUS, left out)."""
    out = []
    g = [tuple(int(v) for v in f.replace("+", ",").replace("x", ",").split(",")) for f in open(shot_path + ".popup").read().split()]
    x, y, w, h = g[0]
    hexrgb = lambda v: tuple(int(v[i:i + 2], 16) for i in (1, 3, 5))  # noqa: E731
    px = lambda a, b: shot.getpixel((a, b))[:3]  # noqa: E731
    if state == "panel-menu":   # XP's tray popup: Btnface in its 2px raised edge, all of it
        return popup_edge(th, px, x, y, w, h) + menu_highlight(th, px, g)
    edge, face = hexrgb(gc.INFO_TEXT), hexrgb(gc.INFO_BK)
    r = gc.BALLOON_RADIUS * SCALE if state in ("notification", "volume-osd", "workspace-osd", "resize-popup") else 0   # a balloon's rounded corners: not its edge or face
    ring = [px(x + k, y) for k in range(r, w - r)] + [px(x + k, y + h - 1) for k in range(r, w - r)] + \
        [px(x, y + k) for k in range(r, h - r)] + [px(x + w - 1, y + k) for k in range(r, h - r)]
    bad = sum(p != edge for p in ring)
    out.append(report(bad == 0, f"{state} {w}x{h} at device ({x}, {y}): border {bad} of {len(ring)} px not {edge}"))
    inner = [px(x + SCALE + k, y + SCALE) for k in range(r, w - 2 * SCALE - r)]   # the row inside the border: padding
    bad = sum(p != face for p in inner)
    out.append(report(bad == 0, f"{state} face: {bad} of {len(inner)} px not {face}"))
    return out


def menu_checks(th, shot, shot_path):
    """Check boxes and radio buttons in an applet menu (OUT.png.checks: kind, state and each one's 13px
    box, device pixels): XP's Button.CheckBox / RadioButton (unchecked normal 1, checked normal 5) over
    the menu's face, exact."""
    face = th.color("sysmetrics", key="Btnface")
    out, seen = [], set()
    for f in open(shot_path + ".checks").read().split():
        kind, st, x, y, w = f.split(",")
        x, y = int(x), int(y)
        part = {"check": "checkbox", "radio": "radiobutton"}[kind]
        ref = msstyles.over(th.draw("button", part, 5 if st == "on" else 1, (gc.CHECK_SIZE, gc.CHECK_SIZE)),
                            Image.new("RGBA", (gc.CHECK_SIZE, gc.CHECK_SIZE), face + (255,)))
        ref = ref.resize((gc.CHECK_SIZE * SCALE, gc.CHECK_SIZE * SCALE), Image.NEAREST)
        bad = sum(ref.getpixel((i, j))[:3] != shot.getpixel((x + i, y + j))[:3]
                  for i in range(ref.width) for j in range(ref.height))
        out.append(report(bad == 0, f"{kind} {st} at device ({x}, {y}): {bad} of {ref.width * ref.height} px differ from XP's"))
        seen.add((kind, st))
    out.append(report(len(seen) == 4, f"menu-checks: {sorted(seen)} (want check and radio, off and on)"))
    return out


def popup_edge(th, px, x, y, w, h, name="panel-menu"):
    """An applet menu or the switcher (device pixels): XP's raised edge, Light3d then BtnHighlight
    along the top and left, DkShadow3d then BtnShadow along the bottom and right, Btnface inside."""
    hexrgb = lambda v: tuple(int(v[i:i + 2], 16) for i in (1, 3, 5))  # noqa: E731
    c = {k: hexrgb(th.sys(k)) for k in ("Light3d", "BtnHighlight", "DkShadow3d", "BtnShadow", "Btnface")}
    S = SCALE
    bad = n = 0
    for i, (tl, br) in enumerate((("Light3d", "DkShadow3d"), ("BtnHighlight", "BtnShadow"))):
        for k in range(S):
            o = i * S + k
            for t in range(4 * S, w - 4 * S):   # the top and bottom lines, away from the corners
                n += 2
                bad += (px(x + t, y + o) != c[tl]) + (px(x + t, y + h - 1 - o) != c[br])
            for t in range(4 * S, h - 4 * S):
                n += 2
                bad += (px(x + o, y + t) != c[tl]) + (px(x + w - 1 - o, y + t) != c[br])
    face = px(x + 2 * S, y + 2 * S)
    return [report(bad == 0, f"{name} {w}x{h} at device ({x}, {y}): raised edge, {bad} of {n} px differ"),
            report(face == c["Btnface"], f"{name} face {face} (want Btnface {c['Btnface']})")]


def menu_highlight(th, px, g):
    """The panel menu's item under the pointer: MenuHilight along its top row."""
    hexrgb = lambda v: tuple(int(v[i:i + 2], 16) for i in (1, 3, 5))  # noqa: E731
    if len(g) < 2:
        return [report(False, "panel-menu: no item highlighted")]
    ix, iy, iw, ih = g[1]
    hil = hexrgb(th.sys("MenuHilight"))
    row = [px(ix + k, iy + 1) for k in range(iw)]
    bad = sum(p != hil for p in row)
    return [report(bad == 0, f"panel-menu highlighted item {iw}x{ih}: {bad} of {len(row)} px of its top row not {hil}")]


def switcher(th, shot, shot_path):
    """The Alt-Tab switcher's icon list (its places from OUT.png.switcher, device pixels): the applet
    menus' raised edge exact, the body Btnface, the selected item outlined in MenuHilight and the
    others not; every item inside the edge (stcheck.inside_edge)."""
    fields = open(shot_path + ".switcher").read().split()
    geo = lambda g: tuple(int(v) for v in g.rstrip("*").replace("+", ",").replace("x", ",").split(","))  # noqa: E731
    lx, ly, lw, lh = geo(fields[0])
    s = SCALE
    out = popup_edge(th, lambda a, b: shot.getpixel((a, b))[:3], lx, ly, lw, lh, "switcher")
    blue = gc.run_colour(th)
    got = shot.getpixel((lx + 4 * s, ly + lh // 4))[:3]   # in the padding, above a scrolled list's arrow
    out.append(report(got == blue, f"switcher body {got} (want Btnface {blue})"))
    hil = th.color("sysmetrics", key="MenuHilight")
    for i, f in enumerate(fields[1:]):
        x, y, w, h = geo(f)
        if not (lx <= x and x + w <= lx + lw):   # the thumbnail list below
            continue
        edge = [shot.getpixel((x + w // 2, y + k))[:3] for k in range(2 * s)]
        want = f.endswith("*")
        ok = all(e == hil for e in edge) if want else all(e == blue for e in edge)
        out.append(report(ok, f"switcher item {i + 1}{' (selected)' if want else ''}: top edge {edge[0]}, want {hil if want else blue}"))
    out += stcheck.inside_edge(fields, 2 * s)
    return out


def button_check(th, shot, bx, by, bw, bh, state, under, name):
    """A dialog button at device (bx, by, bw x bh): Button.PushButton `state` over `under` (XP's
    blend), outside its label. At XP's 75px all of it exactly; wider (long labels, Cinnamon's spread
    rows, its unscaled spacing at 2x), St stretches the middle smoothly, so only the ends it draws
    as they are (the side slices, SizingMargins + 1) are compared, with the 75px picture's."""
    exact = (bw, bh) == (gc.DIALOG_BUTTON[0] * SCALE, gc.DIALOG_BUTTON[1] * SCALE)
    size = gc.DIALOG_BUTTON if not exact else (bw // SCALE, bh // SCALE)
    ref = msstyles.over(th.draw("button", "pushbutton", state, size), Image.new("RGBA", size, under + (255,)))
    big = ref.resize((ref.width * SCALE, ref.height * SCALE), Image.NEAREST)
    l, r, _, _ = msstyles._ints(th.prop("button", "pushbutton", None, "SizingMargins"))
    ends = ((0, (l + 1) * SCALE, 0), (big.width - (r + 1) * SCALE, big.width, bw - big.width))   # ref columns, shot offset
    bad = n = worst = 0
    for x0, x1, off in ((0, big.width, 0),) if exact else ends:
        for yy in range(big.height):
            for xx in range(x0, x1):
                if 4 * SCALE <= xx < big.width - 4 * SCALE and 4 * SCALE <= yy < big.height - 4 * SCALE:
                    continue
                e = max(abs(a - b) for a, b in zip(big.getpixel((xx, yy))[:3], shot.getpixel((bx + xx + off, by + yy))))
                n += 1
                bad += e > 0
                worst = max(worst, e)
    what = "outside its label" if exact else "its ends, outside its label"
    return report(bad == 0, f"{name} (state {state}, device {bw}x{bh}) {what}: {bad} of {n} px differ, max {worst}")


def end_session(th, shot, shot_path):
    """The shut-down dialog (OUT.png.dialog) in the style of XP's Turn Off dialog: the dark header
    outside the title's text and the logo, the line under it, the body's gradient (ExplorerBar's
    GradientColor2 at the edges, GradientColor1 in the middle) in its bottom rows below the text,
    the dark footer, and each button's ends: the start menu's power tiles without their glyphs
    (gc.system_tiles), green, the last one red."""
    out = []
    fields = open(shot_path + ".dialog").read().split()
    geo = lambda g: tuple(int(v) for v in g.rstrip("*").replace("+", ",").replace("x", ",").split(","))  # noqa: E731
    dx, dy, dw, dh = geo(fields[0])
    text_w = -(-int(fields[1]) // SCALE)
    w, h = dw // SCALE, dh // SCALE
    dark, line = gc.end_colours(th)
    edge, middle = th.color("explorerbar", None, None, "GradientColor2"), th.color("explorerbar", None, None, "GradientColor1")
    ref = Image.new("RGB", (w, h), dark)
    ref.paste(line, (0, gc.END_HEAD, w, gc.END_HEAD + gc.END_LINE))
    half = (w - 1) / 2
    for x in range(w):
        t = 1 - abs(x - half) / half
        ref.paste(tuple(round(a + (b - a) * t) for a, b in zip(edge, middle)), (x, gc.END_HEAD + gc.END_LINE, x + 1, h - gc.END_FOOT))
    out.append(report(w >= gc.DIALOG_W and h - gc.END_HEAD - gc.END_LINE - gc.END_FOOT >= gc.END_BODY,
                      f"end-session dialog {w}x{h}: at least {gc.DIALOG_W} wide, its body at least {gc.END_BODY} tall"))
    buttons = [geo(f) for f in fields[2:]]
    inside = all(dx <= bx and bx + bw <= dx + dw for bx, _, bw, _ in buttons)
    out.append(report(inside, f"end-session dialog: its {len(buttons)} buttons inside it"))

    def check(name, ref, x0, y0, region, skips=()):
        big = ref.resize((ref.width * SCALE, ref.height * SCALE), Image.NEAREST)
        bad = n = worst = 0
        x1, y1, x2, y2 = region
        for yy in range(y1 * SCALE, y2 * SCALE):
            for xx in range(x1 * SCALE, x2 * SCALE):
                if any(s[0] * SCALE <= xx < s[2] * SCALE and s[1] * SCALE <= yy < s[3] * SCALE for s in skips):
                    continue
                e = max(abs(a - b) for a, b in zip(big.getpixel((xx, yy))[:3], shot.getpixel((x0 + xx, y0 + yy))))
                n += 1
                bad += e > 0
                worst = max(worst, e)
        out.append(report(bad == 0, f"end-session dialog {name}: {bad} of {n} px differ, max {worst}"))

    title = (gc.END_TITLE[0] - 1, 0, gc.END_TITLE[0] + text_w + 1, gc.END_HEAD)
    # the logo is measured from the right edge, which may be half a pixel out at 2x (Cinnamon's buttons)
    logo = (w - gc.END_LOGO_RIGHT - gc.END_LOGO - 1, 0, w - gc.END_LOGO_RIGHT + 1, gc.END_HEAD)
    check("header and line, outside the title and logo", ref, dx, dy, (0, 0, w, gc.END_HEAD + gc.END_LINE), (title, logo))
    foot = h - gc.END_FOOT
    if w == gc.DIALOG_W:   # a wider dialog stretches the gradient smoothly
        check(f"body's bottom {2 * gc.DIALOG_PAD} rows", ref, dx, dy, (0, foot - 2 * gc.DIALOG_PAD, w, foot))
    check("footer", ref, dx, dy, (0, foot, w, h))
    tiles = gc.system_tiles(th)
    for i, f in enumerate(fields[2:]):
        bx, by, bw, bh = geo(f)
        last = i == len(fields) - 3
        tile = gc.end_tile(tiles["blank-red" if last else "blank-green"])
        big = tile.resize((tile.width * SCALE, tile.height * SCALE), Image.NEAREST)
        k = gc.END_TILE_SLICE * SCALE
        bad = n = worst = 0
        for x0, off in ((0, 0), (big.width - k, bw - big.width)):   # its ends, kept as they are
            for yy in range(big.height):
                for xx in range(x0, x0 + k):
                    p = big.getpixel((xx, yy))
                    if p[3] < 255:   # its rounded corners: GL blends them over the gradient
                        continue
                    e = max(abs(a - b) for a, b in zip(p[:3], shot.getpixel((bx + xx + off, by + yy))))
                    n += 1
                    bad += e > 0
                    worst = max(worst, e)
        out.append(report(bad == 0 and bh == big.height, f"end-session dialog button {i + 1} ({'red' if last else 'green'} tile, "
                          f"device {bw}x{bh}): its ends {bad} of {n} px differ, max {worst}"))
    return out


def extras(th, shot, shot_path, state):
    """The parts the other states don't show: the sound applet's devices (its right-click menu) and
    player (its menu, a player button hovered: Toolbar.Button state 2 at its size, exactly, where
    opaque), the audio device chooser (a dialog), the calendar's events, and the other Alt-Tab
    styles (a list: as alt-tab; coverflow and timeline: their title box in the raised edge on
    Btnface; preview: no list). Every label shown in a popup or dialog readable on its background."""
    hexrgb = lambda v: tuple(int(v[i:i + 2], 16) for i in (1, 3, 5))  # noqa: E731
    px = lambda a, b: shot.getpixel((a, b))[:3]  # noqa: E731
    face = gc.run_colour(th)
    out = []
    if state in ("sound-devices", "sound-player"):
        x, y, w, h = stcheck.geo(open(shot_path + ".popup").read().split()[0])
        out += popup_edge(th, px, x, y, w, h, state)
    if state == "sound-devices":
        import json
        texts = [it["text"] for it in json.load(open(shot_path + ".labels"))]
        out.append(report("Speakers" in texts and "Headphones" in texts, "the output devices listed (Speakers, Headphones)"))
    if state == "sound-player":
        f = open(shot_path + ".player").read().split()
        bx, by, bw, bh = stcheck.geo(f[0])
        n = bw // SCALE
        ok = n in [p + 12 for p in gc.PLAYER_BUTTONS] and bh == bw
        out.append(report(ok, f"hovered player button {bw}x{bh} device px (want one of {[p + 12 for p in gc.PLAYER_BUTTONS]} square)"))
        if ok:
            icon = (6, 6, n - 6, n - 6)   # Cinnamon's icon, in the button's 6px padding
            bad, worst, cnt = stcheck.compare(shot, th.draw("toolbar", "button", 2, (n, n)), bx, by, icon, SCALE, True, True)
            out.append(report(bad == 0, f"hovered player button: Toolbar.Button hot outside its icon, {bad} of {cnt} px differ, max {worst}"))
    if state == "audio-chooser":
        out += dialog(th, shot, shot_path)
    if state in ("alt-tab-icons", "alt-tab-thumbnails", "alt-tab-icons-preview"):
        out += switcher(th, shot, shot_path)
    if state in ("alt-tab-coverflow", "alt-tab-timeline"):   # the title box only
        x, y, w, h = stcheck.geo(open(shot_path + ".switcher").read().split()[0])
        out += popup_edge(th, px, x, y, w, h, "switcher title")
    if state == "alt-tab-preview":   # the windows only: Cinnamon lays no list out (6.6: its box at 0,0; 6.8: never placed, NaN)
        place = open(shot_path + ".switcher").read().split()[0].split("+")[0]
        out.append(report(place in ("0,0", "NaN,NaN"), f"no switcher list shown (its box at {place})"))
    if state in ("sound-devices", "sound-player", "audio-chooser"):
        out += stcheck.labels(shot_path, face)
    if state == "calendar-events":
        out += stcheck.labels(shot_path, hexrgb(gc.INFO_BK), {
            "calendar-event-time-past": (hexrgb(th.sys(gc.MENU_GRAY)), f"MENU_GRAY ({gc.MENU_GRAY})"),
            "calendar-event-countdown": (hexrgb(th.sys("ActiveCaption")), "ActiveCaption"),
            "calendar-event-summary": ((0, 0, 0), "black")})
    return out


EXTRAS = ("sound-devices", "sound-player", "audio-chooser", "calendar-events", "alt-tab-icons", "alt-tab-thumbnails",
          "alt-tab-icons-preview", "alt-tab-preview", "alt-tab-coverflow", "alt-tab-timeline")


def main():
    global SCALE
    shot_path, state = sys.argv[1], sys.argv[2]
    SCALE = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    th = msstyles.Theme((ROOT / "build/msstyles.path").read_text().strip())
    shot = Image.open(shot_path).convert("RGB")
    width = shot.width // SCALE                    # in 1x pixels
    top = shot.height // SCALE - H
    results = []
    if state in EXTRAS:
        results += extras(th, shot, shot_path, state)
        sys.exit(0 if all(results) else 1)
    if state == "calendar":
        results += calendar(th, shot, shot_path)
        sys.exit(0 if all(results) else 1)
    if state == "menu-slider":
        results += slider(th, shot, shot_path)
        sys.exit(0 if all(results) else 1)
    if state == "badge":
        results += badge(shot, shot_path)
        sys.exit(0 if all(results) else 1)
    if state in ("panel-menu", "tooltip", "notification", "volume-osd", "workspace-osd", "resize-popup"):
        results += popup(th, shot, shot_path, state)
        sys.exit(0 if all(results) else 1)
    if state == "menu-checks":
        results += menu_checks(th, shot, shot_path)
        sys.exit(0 if all(results) else 1)
    if state in ("alt-tab", "crowded-alt-tab"):   # the switcher covers the panel
        results += switcher(th, shot, shot_path)
        sys.exit(0 if all(results) else 1)
    if state in ("dialog", "run-dialog", "end-session", "password-dialog", "restart-osd"):   # the dialog dims the panel
        results += end_session(th, shot, shot_path) if state == "end-session" else dialog(th, shot, shot_path)
        sys.exit(0 if all(results) else 1)

    bar = th.draw("taskbar", "backgroundbottom", 1, (1, H)).convert("RGB")
    col = [shot.getpixel(((gc.START_W + 2) * SCALE, top * SCALE + y)) for y in range(H * SCALE)]   # between start and Quick Launch
    want = [bar.getpixel((0, y // SCALE)) for y in range(H * SCALE)]
    results.append(report(col == want, f"taskbar background column: {sum(a != b for a, b in zip(col, want))} of {H * SCALE} rows differ"))

    start_state = {"hover-start": 2, "menu-open": 3}.get(state, 1)
    start = over_bar(th, th.draw("start::button", None, start_state, (gc.START_W, gc.START_DRAWN_H)).crop((0, 0, gc.START_W, H)))
    bad, worst, n = compare(shot, start, 0, top, (gc.START_ICON_X - 1, 5, gc.START_ICON_X + gc.START_ICON + 1, 25))
    results.append(report(bad == 0, f"start button (state {start_state}) outside its logo: {bad} of {n} px differ, max {worst}"))
    white = [(x, y) for x in range(0, 30) for y in range(H)
             if min(shot.getpixel((x * SCALE + SCALE // 2, (top + y) * SCALE + SCALE // 2))) > 240]
    box = (min(x for x, _ in white), min(y for _, y in white), max(x for x, _ in white), max(y for _, y in white)) if white else None
    ok = box is not None and box[0] == gc.START_ICON_X and box[2] - box[0] + 1 == gc.START_ICON
    results.append(report(ok, f"start logo: white pixels span {box} (want x {gc.START_ICON_X}, {gc.START_ICON}px wide)"))

    # Quick Launch: two launchers, the bare taskbar (or, hovered, the hot picture) outside their icons
    q0 = gc.START_W + gc.QUICK_GAP[0]
    for i in range(2):
        hot = state == "hover-launcher" and i == 1
        ref = th.draw("taskbar", "backgroundbottom", 1, (gc.QUICK_W, H))
        if hot:
            ref.alpha_composite(th.draw("taskbar::toolbar", "button", 2, (gc.QUICK_W, H)))
        x = q0 + i * gc.QUICK_W
        bad, worst, n = compare(shot, ref.convert("RGB"), x, top, (gc.QUICK_ICON_X, 7, gc.QUICK_ICON_X + 16, 23))
        results.append(report(bad == 0, f"Quick Launch button {i + 1}{' (hovered)' if hot else ''} at x {x}: {bad} of {n} px differ outside its icon, max {worst}"))

    x0 = q0 + 2 * gc.QUICK_W + gc.QUICK_GAP[1]
    if state == "menu-open":
        results += menu(th, shot, shot_path)
    if state == "crowded":
        results += crowded(th, shot, shot_path, x0, top)
        x0 = None
    first = over_bar(th, th.draw("taskband", "flashbutton", 1, (gc.TASK_W, H)) if state == "attention"
                     else th.draw("taskband::toolbar", "button", 1, (gc.TASK_W, H)))
    second = over_bar(th, th.draw("taskband::toolbar", "button", 3, (gc.TASK_W, H)))
    x1 = None if x0 is None else x0 + gc.TASK_W
    if state == "drag":
        reports, held = stcheck.drag(shot_path, H * SCALE)
        results += reports
        x1 = held[0] // SCALE
    tints = [None, None]
    if state == "progress":   # Cinnamon's overlay clipped at each window's progress (cinnamon-shot.sh's), at whole pixels here
        (first, tints[0]), (second, tints[1]) = (progress_tint(th, ref, gc.TASK_W * p // 100) for ref, p in ((first, 40), (second, 70)))
    for (name, ref, x), tint in zip(() if x0 is None else (("first window button" + (" (attention)" if state == "attention" else ""), first, x0),
                                    ("focused window button" + (" (dragged)" if state == "drag" else ""), second, x1)), tints):
        # the title area ends TASK_TEXT_RIGHT before the edge: a cut title (the second's) mustn't reach past it
        text = (gc.TASK_ICON_X - 2 - gc.TASK_SHIFT, 4, gc.TASK_W - (gc.TASK_TEXT_RIGHT - gc.TASK_SHIFT), 26)
        bad, worst, n = compare(shot, ref, x, top, text)
        results.append(report(bad == 0, f"{name} at x {x}: {bad} of {n} px differ outside its icon and title, max {worst}"))
        if tint is not None:
            bad, worst, n = compare(shot, tint, x, top, text)
            results.append(report(worst <= 1, f"{name}'s progress tint: {bad} of {n} px differ outside its icon and title, max {worst} (1 allowed)"))

    tray = over_bar(th, th.draw("traynotifyhoriz::traynotify", "background", 1, (gc.TRAY_IMAGE_W, H)))
    left = tray.crop((0, 0, gc.TRAY_ICONS_X, H))       # up to where the tray's content starts
    found = None
    for x in range((width - gc.TRAY_ICONS_X) * SCALE, width // 2 * SCALE, -1):   # device pixels: the zone may start at an odd one
        if compare(shot, left, x, top, (0, 0, 0, 0), device_x=True)[0] == 0:
            found = x
            break
    results.append(report(found is not None, f"tray's left edge ({gc.TRAY_ICONS_X} columns, to its content) exact at device x {found}"))
    if found is not None:   # the rest: the same wide picture, outside the icons and clock
        rest = tray.crop((0, 0, (shot.width - found) // SCALE, H))
        bad, worst, n = compare(shot, rest, found, top, (gc.TRAY_ICONS_X, 4, rest.width, 26), device_x=True)
        results.append(report(bad == 0, f"tray background to the screen edge: {bad} of {n} px differ outside its content, max {worst}"))
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
