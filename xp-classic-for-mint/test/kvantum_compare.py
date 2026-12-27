#!/usr/bin/env python3
"""What the controls of ../shared/test/kvantum_shots.py should look like: classic.py's drawing of
the edges, at the size Qt drew them.

usage: kvantum_compare.py SHOTS-DIR SCALE
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT.parent / "shared/tools"), str(ROOT.parent / "shared/test")]
from PIL import Image  # noqa: E402
import classic  # noqa: E402
import gen_checks  # noqa: E402
import scheme  # noqa: E402

# this file has the shared module's name, but runs as __main__
from kvantum_compare import blank, check, filters, on_back, unchecked  # noqa: E402

EXACT = (1, 1)
sch = scheme.Scheme((ROOT / "build/scheme.path").read_text().strip())
T = Image.Transpose.TRANSPOSE
FLAT = [classic.ring("ButtonShadow")]


def edge(rings, face="ButtonFace"):
    return lambda size, _: (on_back(classic.draw(sch, size, rings, face)), *EXACT)


def header(rings):
    """(the left edge is drawn by the section before)"""
    return lambda size, _: (unchecked(edge(rings)(size, _)[0], (0, 0, 2, size[1])), *EXACT)


def fill(name):
    return lambda size, _: (Image.new("RGBA", size, sch.color(name)), *EXACT)


def dithered(img, box, run):
    """The checkerboard in `box`, from its corner; unchecked where Qt 6 smooths it."""
    if run[0] == 6 and run[1] > 1:
        return unchecked(img, box)
    tile = classic.dither(sch)
    for y in range(box[1], box[3]):
        for x in range(box[0], box[2]):
            img.putpixel((x, y), tile.getpixel(((x - box[0]) % 2, (y - box[1]) % 2)) + (255,))
    return img


def checked_tool(size, run):
    img = on_back(classic.draw(sch, size, classic.THIN_SUNKEN))
    return dithered(img, (3, 3, size[0] - 3, size[1] - 3), run), *EXACT


def combo(state, focus=False):
    def make(size, _):
        img = on_back(classic.draw(sch, size, classic.SUNKEN, "Window"))
        button = classic.glyph_button(sch, (16, size[1] - 4), classic.arrow("down"), state, pressed_rings=FLAT)
        if focus:                    # the dotted rectangle
            unchecked(img, (2, 2, size[0] - 18, size[1] - 2))
        img.paste(button, (size[0] - 18, 2))
        return img, *EXACT
    return make


def scroll(size, run):
    """Vertical, half way down: the thumb is a third of the track."""
    w, h = size
    img = on_back(classic.draw(sch, size, [], "Scrollbar"))
    if sch.color("Scrollbar") == sch.color("ButtonFace"):
        img = dithered(img, (0, w, w, h - w), run)
    track = h - 2 * w
    length = track * 50 // 150
    img.paste(classic.draw(sch, (w, length), classic.RAISED), (0, w + (track - length + 1) // 2))
    for part, y in (("up", 0), ("down", h - w)):
        img.paste(classic.glyph_button(sch, (w, w), classic.arrow(part)), (0, y))
    return img, *EXACT


def across(size, run):
    """Horizontal: the same turned over, except the arrows, whose corners don't turn."""
    img = scroll(size[::-1], run)[0].transpose(T)
    w, h = size
    for x in (0, w - h):
        for box in ((x, 0, x + h, 2), (x, h - 2, x + h, h), (x, 0, x + 2, h), (x + h - 2, 0, x + h, h)):
            unchecked(img, box)
    return img, 3, 1             # Qt 6 blends the turned checkerboard a level or two off


def progress(size, run):
    img = on_back(classic.draw(sch, size, classic.THIN_SUNKEN))
    whole = (size[0] - 4) // 2 // 8
    for i in range(whole):
        img.paste(sch.color("Hilight") + (255,), (2 + 8 * i, 2, 8 + 8 * i, size[1] - 2))
    img = unchecked(img, (2 + 8 * whole, 0, 2 + 8 * (whole + 1), size[1]))      # Qt cuts the last block
    if run[0] == 6 and run[1] > 1:
        for i in range(whole):               # smoothed: only the blocks' insides
            unchecked(img, (1 + 8 * i, 2, 3 + 8 * i, size[1] - 2))
            unchecked(img, (7 + 8 * i, 2, 11 + 8 * i, size[1] - 2))
        unchecked(img, (2, 2, size[0] - 2, 3))
        unchecked(img, (2, size[1] - 3, size[0] - 2, size[1] - 2))
    return img, *EXACT


def tabs(size, places):
    """Three tabs, the first selected (their labels, corners and the page, unchecked)."""
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    for i, (x, y, w, h) in enumerate(places):
        top = 0 if i == 0 else 2
        tab = classic.draw_edge(sch, (w, h - top), classic.sided(classic.RAISED_SOFT, ("bottom",)),
                                face="ButtonFace", chamfer=("top-left", "top-right")).convert("RGBA")
        unchecked(tab, (2, 2, w - 2, h - top))
        for cx in (0, w - 2):
            unchecked(tab, (cx, 0, cx + 2, 2))
        img.paste(unchecked(tab, (0, h - top - 1, w, h - top)), (x, y + top))
    return img, *EXACT


wanted = {"edit": edge(classic.SUNKEN, "Window"), "scroll-vertical": scroll, "scroll-horizontal": across,
          "progress": progress, "tabs": tabs, "row-selected": fill("Hilight"),
          "row-selected-inactive": fill("ButtonFace"), "menuitem-hot": fill("Hilight"),
          "menuitem-normal": lambda size, _: (blank(size), *EXACT),
          "header-normal": header(classic.RAISED), "header-hover": header(classic.RAISED),
          "header-pressed": header(FLAT),
          "tool-hover": edge(classic.THIN_RAISED), "tool-pressed": edge(classic.THIN_SUNKEN),
          "tool-checked": checked_tool}
for name, key in (("normal", "normal"), ("hover", "normal"), ("pressed", "pressed"), ("checked", "checked")):
    wanted[f"button-{name}"] = wanted[f"button-tall-{name}"] = edge(classic.BUTTON[key])
for state in ("normal", "hover"):
    for value, key in (("off", ""), ("on", "checked"), ("mixed", "mixed")):
        wanted[f"check-{value}-{state}"] = lambda size, _, key=key: (
            on_back(gen_checks.checkbox(sch, key, "normal")), *EXACT)
        if value != "mixed":
            wanted[f"radio-{value}-{state}"] = lambda size, _, key=key: (
                on_back(gen_checks.radio(sch, key, "normal")), *EXACT)
wanted |= {"combo-normal": combo("normal"), "combo-hover": combo("normal"), "combo-focus": combo("normal", True),
           "combo-open": combo("pressed")}


def glyph(plus):
    """The tree's box: a ButtonShadow ring, the sign in WindowText (the branch line runs into its top)."""
    img = on_back(classic.draw(sch, (9, 9), FLAT, "Window"))
    for i in range(2, 7):
        img.putpixel((i, 4), sch.color("WindowText") + (255,))
        if plus:
            img.putpixel((4, i), sch.color("WindowText") + (255,))
    return unchecked(img, (4, 0, 5, 1))


wanted["tree-plus"] = lambda size, _: (glyph(True), *EXACT)
wanted["tree-minus"] = lambda size, _: (glyph(False), *EXACT)


def pieces(run):
    thumb = classic.thumb(sch, (11, 21), "bottom")
    w, x = (14, 64) if filters(run) else (10, 66)
    return [("slider-horizontal", thumb, None, 1), ("slider-vertical", thumb.transpose(T), None, 1)] + [
        ("spin", classic.glyph_button(sch, (w, 10), classic.arrow(d, 5)).convert("RGBA"), (x, y), 1)
        for d, y in (("up", 2), ("down", 12))]


if __name__ == "__main__":
    check(sys.argv[1], int(sys.argv[2]), wanted, pieces)
