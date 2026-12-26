"""Pixel checks for the Cinnamon desktop themes' test/cinnamon_compare.py (Pillow): the shot's
geometry files (shared/test/cinnamon-shot.sh) and comparisons with a 1x reference at a scale."""
from PIL import Image


def geo(field):
    """'x,y+wxh' (a trailing * dropped) as (x, y, w, h)."""
    return tuple(int(v) for v in field.rstrip("*").replace("+", ",").replace("x", ",").split(","))


def compare(shot, ref, x0, y0, skip, scale=1, device_x=False, device_y=False):
    """(differing pixels, max error, total) of `ref` at (x0, y0), outside `skip` (x0, y0, x1, y1 in ref,
    or a list of them); all in 1x pixels (x0, y0 in device pixels with device_x, device_y): at `scale` the reference is
    enlarged and every pixel of the shot compared. Transparent reference pixels aren't compared."""
    skips = [skip] if skip and not isinstance(skip[0], (tuple, list)) else list(skip or [])
    ref = ref.convert("RGBA")
    if scale != 1:
        ref = ref.resize((ref.width * scale, ref.height * scale), Image.NEAREST)
        x0, y0 = x0 if device_x else x0 * scale, y0 if device_y else y0 * scale
        skips = [tuple(v * scale for v in s) for s in skips]
    n = bad = worst = 0
    for y in range(ref.height):
        for x in range(ref.width):
            if any(s[0] <= x < s[2] and s[1] <= y < s[3] for s in skips):
                continue
            p = ref.getpixel((x, y))
            if p[3] < 255:
                continue
            e = max(abs(a - b) for a, b in zip(p[:3], shot.getpixel((x0 + x, y0 + y))[:3]))
            n += 1
            bad += e > 0
            worst = max(worst, e)
    return bad, worst, n


def inside_edge(fields, edge):
    """The Alt-Tab icon list's items (OUT.png.switcher's fields: the list, then its items, device
    pixels) clear of its `edge` device pixels top and bottom. Cinnamon 6.6 can size the list for
    smaller icons than its items hold (it picks the size before the list is styled), and centres
    the taller items over it: the theme's padding must take the overflow. Items of the thumbnail
    list below, or scrolled out of the list, are left out."""
    lx, ly, lw, lh = geo(fields[0])
    rows = [(y, y + h) for x, y, w, h in map(geo, fields[1:]) if lx <= x and x + w <= lx + lw and y <= ly + lh]
    if not rows:   # no icon list (the 3D styles' title box)
        return []
    top, bottom = min(r[0] for r in rows), max(r[1] for r in rows)
    ok = top >= ly + edge and bottom <= ly + lh - edge
    return [report(ok, f"switcher items' rows {top}..{bottom} inside the list's edge ({ly + edge}..{ly + lh - edge})")]


def drag(shot_path, height):
    """A window button being dragged (OUT.png.drag): the window list and all in it `height` device
    pixels tall, the panel's. Cinnamon gives the drag's placeholder the hidden button's natural height,
    the panel's plus the button's vertical padding: taller, it pushes the buttons past the screen's
    edge. Returns the reports and the dragged picture's place."""
    fields = open(shot_path + ".drag").read().split()
    names = ("dragged picture", "window list", "other button", "placeholder", "dragged button")
    tall = {name: geo(f)[3] for name, f in zip(names, fields)}
    ok = len(fields) == len(names) and set(tall.values()) == {height}
    return [report(ok, f"heights during a drag {tall} (want {height}, the panel's)")], geo(fields[0])


def report(ok, text):
    print(("ok   " if ok else "FAIL ") + text)
    return ok


def _luminance(c):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in c[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    """WCAG's contrast ratio of two RGB colours (1: the same, 21: black on white)."""
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


MIN_CONTRAST = 1.5   # below this a label is as good as unreadable (Cinnamon's white text on a light menu)


def labels(shot_path, face, colours=None):
    """The labels of a popup or dialog (OUT.png.labels, written by cinnamon-shot.sh: style classes,
    text, text colour, the nearest St background colour or None): each readable against what is
    behind it (that background, else `face`, the popup's own: a border image St doesn't report),
    at least MIN_CONTRAST; and each label whose classes contain a key of `colours` in that colour
    ({classes: (rgb, name)}). Returns the reports."""
    import json
    items = json.load(open(shot_path + ".labels"))
    out = [report(len(items) > 0, f"{len(items)} labels shown")]
    worst = None
    for it in items:
        a = it["fg"][3] / 255
        bg = tuple(it["bg"][:3]) if it["bg"] else tuple(face)
        fg = tuple(round(f * a + b * (1 - a)) for f, b in zip(it["fg"][:3], bg))
        r = contrast(fg, bg)
        if worst is None or r < worst[0]:
            worst = (r, it, fg, bg)
    if worst:
        r, it, fg, bg = worst
        out.append(report(r >= MIN_CONTRAST, f"every label readable: the least, \"{it['text'][:30]}\" ({it['cls']}), "
                          f"{fg} on {bg}, contrast {r:.2f} (want {MIN_CONTRAST}+)"))
    for key, (rgb, name) in (colours or {}).items():
        hits = [it for it in items if key in it["cls"]]
        bad = [it for it in hits if tuple(it["fg"][:3]) != tuple(rgb)]
        out.append(report(hits and not bad, f"{len(hits)} {key} label(s) in {name} {tuple(rgb)}"
                          + (f": \"{bad[0]['text']}\" is {tuple(bad[0]['fg'][:3])}" if bad else "")))
    return out
