#!/usr/bin/env python3
"""What the controls of ../shared/test/kvantum_shots.py should look like: msstyles.py's drawing of
XP's parts, at the size Qt drew them.

usage: kvantum_compare.py SHOTS-DIR SCALE
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT.parent / "shared/tools"), str(ROOT.parent / "shared/test")]
from PIL import Image  # noqa: E402
import msstyles  # noqa: E402
from kvantum_compare import blank, check, markers, on_back, unchecked  # noqa: E402

# (the module of the same name is the shared one: this file runs as __main__)
EXACT = (1, 1)
EDGES = (40, 0.2)                # a few dithered shadow pixels, stretched by Qt and not by XP's rule
SHADED = (55, 2)                 # dithered gradients, likewise
SCROLL = (40, 0.5)
SMOOTHED = (80, 4)               # Qt 6 smooths Kvantum's tiles when it scales them
th = msstyles.Theme((ROOT / "build/msstyles.path").read_text().strip())
T = Image.Transpose.TRANSPOSE


def part(cls, name, state, limits=EXACT, under=None):
    def make(size, _):
        img = th.draw(cls, name, state, size)
        if under:
            img = msstyles.over(img, th.draw(*under, size))
        return (on_back(img), *limits)
    return make


def header(state):
    def make(size, _):
        img = msstyles.over(th.draw("header", "headeritem", state, size), th.draw("header", None, 1, size))
        return unchecked(on_back(img), (0, 0, 8, size[1])), 75, 0.8      # squared off on the left
    return make


def fill(colour):
    return lambda size, _: (Image.new("RGBA", size, colour), *EXACT)


def field(size, _=None):
    border, inside = (msstyles.hexc(th.color("edit", key=k)) for k in ("BorderColor", "FillColor"))
    img = Image.new("RGBA", size, border)
    img.paste(inside, (1, 1, size[0] - 1, size[1] - 1))
    return img


def combo(state, focus=False):
    def make(size, _):
        img = field(size)
        button = th.draw("combobox", "dropdownbutton", state, (17, size[1] - 2))
        if focus:                    # the dotted rectangle
            unchecked(img, (1, 1, size[0] - 18, size[1] - 1))
        img.paste(button.convert("RGB"), (size[0] - 18, 1))
        return img, 1, 1
    return make


def scroll(size, _):
    """Vertical, half way down: the thumb is a third of the track."""
    w, h = size
    img = on_back(th.draw("scrollbar", "lowertrackvert", 1, size))
    track = h - 2 * w
    length = track * 50 // 150
    y = w + (track - length + 1) // 2
    thumb = th.draw("scrollbar", "thumbbtnvert", 1, (w, length))
    img.alpha_composite(thumb.convert("RGBA"), (0, y))
    grip = th._source("scrollbar", "grippervert", None, 1).convert("RGBA")
    img.alpha_composite(grip, ((w - grip.width + 1) // 2, y + (length - grip.height) // 2))
    for state, y in ((1, 0), (5, h - w)):
        img.alpha_composite(th.draw("scrollbar", "arrowbtn", state, (w, w)).convert("RGBA"), (0, y))
    return img, *SCROLL


def across(make):
    def turned(size, places):
        img, *limits = make(size[::-1], places)
        return img.transpose(T), *limits
    return turned


def progress(size, run):
    img = on_back(th.draw("progress", "bar", 1, size))
    chunk = th.draw("progress", "chunk", 1, (10, size[1] - 6)).crop((0, 0, 6, size[1] - 6)).convert("RGBA")
    whole = (size[0] - 8) // 2 // 8
    for i in range(whole):
        img.alpha_composite(chunk, (4 + 8 * i, 3))
    return unchecked(img, (4 + 8 * whole, 0, 4 + 8 * (whole + 1), size[1])), \
        *(SMOOTHED if run[0] == 6 and run[1] > 1 else EXACT)      # Qt cuts the last block


def tabs(size, places):
    """Three tabs, the first selected (their labels, and the page, unchecked)."""
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    for i, (x, y, w, h) in enumerate(places):
        top = 0 if i == 0 else 2
        tab = blank((w, h - top))
        tab.alpha_composite(th.draw("tab", "toptabitem" if i == 0 else "tabitem", 3 if i == 0 else 1,
                                    (w, h - top)).convert("RGBA"))
        tab = unchecked(tab, (4, 4, w - 4, h - top))
        img.paste(unchecked(tab, (0, h - top - 1, w, h - top)), (x, y + top))
    # the background shows through the corners
    px = img.load()
    for y in range(img.height):
        for x in range(img.width):
            if px[x, y][:3] == (255, 0, 255):
                px[x, y] = (0, 0, 0, 0)
    return img, *SHADED


wanted = {"edit": lambda size, _: (field(size), *EXACT), "scroll-vertical": scroll,
          "scroll-horizontal": None, "progress": progress, "tabs": tabs,
          "row-selected": fill(th.sys("Highlight")), "row-selected-inactive": fill(th.sys("Btnface")),
          "menuitem-hot": fill(th.sys("MenuHilight")), "menuitem-normal": lambda size, _: (blank(size), *EXACT)}
for name, i in (("normal", 1), ("hover", 2), ("pressed", 3), ("checked", 3)):
    wanted[f"button-{name}"] = part("button", "pushbutton", i, EDGES)
    wanted[f"button-tall-{name}"] = part("button", "pushbutton", i, SHADED)
for name, i in (("hover", 2), ("pressed", 3), ("checked", 5)):
    wanted[f"tool-{name}"] = part("toolbar", "button", i, EDGES)
for state, i in (("normal", 1), ("hover", 2)):
    for value, first in (("off", 0), ("on", 4), ("mixed", 8)):
        wanted[f"check-{value}-{state}"] = part("button", "checkbox", first + i)
        if value != "mixed":
            wanted[f"radio-{value}-{state}"] = part("button", "radiobutton", first + i)
for state, i in (("normal", 1), ("hover", 2), ("pressed", 3)):
    wanted[f"header-{state}"] = header(i)
for sign, i in (("plus", 1), ("minus", 2)):
    # (the branch line runs into the box's top edge)
    wanted[f"tree-{sign}"] = lambda size, _, i=i: (
        unchecked(on_back(th._source("treeview", "glyph", None, i)), (4, 0, 5, 1)), *EXACT)
wanted["scroll-horizontal"] = across(scroll)
wanted |= {"combo-normal": combo(1), "combo-hover": combo(2), "combo-focus": combo(1, True), "combo-open": combo(3)}

def pieces(run):
    thumb = th._source("trackbar", "thumbright", None, 1).convert("RGBA")
    w, x = (15, 64) if markers(run) else (10, 66)
    return [("slider-vertical", thumb, None, 1), ("slider-horizontal", thumb.transpose(T), None, 1),
            ("spin", th.draw("spin", "up", 1, (w, 10)).convert("RGBA"), (x, 1), 1),
            ("spin", th.draw("spin", "down", 1, (w, 10)).convert("RGBA"), (x, 11), 1)]


if __name__ == "__main__":
    check(sys.argv[1], int(sys.argv[2]), wanted, pieces)
