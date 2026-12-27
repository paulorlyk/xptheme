#!/usr/bin/env python3
"""Generate the XP Luna Kvantum theme, for Qt 5 and Qt 6 applications.

usage: gen_kvantum.py <out-dir> <name> --msstyles PATH

Every picture is msstyles.py's rendering of XP's part at the size Kvantum draws it with an
ordinary font; Kvantum's own limits are in shared/tools/kvantum.py. Kvantum turns the vertical
scroll bar and slider by itself for the horizontal ones (up to the thumb's and arrows' shading, the
same as XP's).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I omits the script dir
sys.path.insert(1, str(Path(__file__).resolve().parents[2] / "shared/tools"))
from PIL import Image  # noqa: E402
import kvantum as kv  # noqa: E402
import msstyles  # noqa: E402
from gen_tooltips import INFO_BK, INFO_TEXT  # noqa: E402

TEXT = "#000000"
SB = 17                          # scroll bar thickness
FIELD = 22                       # text fields and combo boxes: even, so the spin buttons' halves are equal
SPIN = 15                        # spin buttons: all of Kvantum's 16px but the field's border, as XP's
BUTTON = 4                       # the push button's shadow ring, border and 2px inner ring
TAB = (3, 5, 3, 0)               # left, top (2px of it the step up to the selected tab), right, bottom
HEADER = (0, 3, 3, 4)
HEADER_END = 8                   # the source's left sizing margin
PROGRESS = (4, 3, 4, 3)
MDI = {"close": "closebutton", "maximize": "maxbutton", "minimize": "minbutton", "restore": "restorebutton",
       "shade": "minbutton"}


def even_rows(img):
    """Each row in its average colour: the bitmap's dither would smear when stretched."""
    img = img.convert("RGB")
    return img.resize((1, img.height), Image.Resampling.BOX)


def on_clear(img, size, at):
    out = Image.new("RGBA", size, kv.CLEAR)
    out.paste(img.convert("RGBA"), at)
    return out


def buttons(art, th):
    size = (75, 23)
    draw = lambda i: th.draw("button", "pushbutton", i, size)  # noqa: E731
    for state, i in zip(kv.STATES, (1, 2, 3, 3)):
        art.frame(f"button-{state}", draw(i), (BUTTON,) * 4)
    # the default button: only the blue ring, so the state under it still shows
    normal, default = draw(1), draw(5)
    ring = Image.new("RGBA", size, kv.CLEAR)
    for y in range(size[1]):
        for x in range(size[0]):
            if default.getpixel((x, y)) != normal.getpixel((x, y)):
                ring.putpixel((x, y), default.getpixel((x, y)))
    art.frame("button-default", ring, (BUTTON,) * 4, interior=False)
    art.blank("button-default", "button-default-indicator")
    # tool buttons: flat ones show no normal state, the others are push buttons
    art.frame("tbutton-normal", th.draw("button", "pushbutton", 1, (22, 22)), (3,) * 4)
    for state, i in (("focused", 2), ("pressed", 3), ("toggled", 5)):
        art.frame(f"tbutton-{state}", th.draw("toolbar", "button", i, (22, 22)), (3,) * 4)
    for kind, part, values in (("checkbox", "checkbox", ("", "checked-", "tristate-")),
                               ("radio", "radiobutton", ("", "checked-"))):
        for v, value in enumerate(values):
            for state, i in (("normal", 1), ("focused", 2)):
                img = th.draw("button", part, 4 * v + i, (kv.BOX, kv.BOX))
                art.put(f"{kind}-{value}{state}", img)
                if kind == "checkbox":       # in lists the selected row's would come out hot
                    art.put(f"item-{kind}-{value}{state}", th.draw("button", part, 4 * v + 1, (kv.BOX, kv.BOX)))
    art.frame("group-normal", th.draw("button", "groupbox", 1, (22, 20)), (4,) * 4, interior=False)


def fields(art, th):
    border, fill = (msstyles.hexc(th.color("edit", key=k)) for k in ("BorderColor", "FillColor"))
    box = kv.solid(border, (12, FIELD))
    box.paste(kv.rgb(fill) + (255,), (1, 1, 11, FIELD - 1))
    for name in ("lineedit", "combobox"):
        art.frame(f"{name}-normal", box, (1,) * 4)
    line = msstyles.hexc(th.color("listbox", None, None, "BorderColor"))
    art.frame("common-normal", kv.solid(line, (12, 12)), (1,) * 4, interior=False)
    # the drop button, against the right end of Kvantum's 20px square
    for state, i in (("normal", 1), ("focused", 2), ("pressed", 3), ("toggled", 3), ("disabled", 4)):
        # Kvantum's "pressed" list is also any list with the keyboard focus; an open one is "toggled"
        look = 1 if state == "pressed" else i
        drop = th.draw("combobox", "dropdownbutton", look, (SB, 20))
        art.put(f"drop-{state}", on_clear(drop, (20, 20), (20 - SB, 0)))
        for part in ("up", "down"):
            # Kvantum also shows the disabled one at the end of the range, where XP doesn't
            for name in (part, {"up": "plus", "down": "minus"}[part]):
                art.wide(f"spin-{name}-{state}", th.draw("spin", part, i, (SPIN, 10)), th.draw("spin", part, i, (10, 10)))


def ranges(art, th):
    for state, i in (("normal", 1), ("focused", 2), ("pressed", 3), ("disabled", 1)):
        # Kvantum draws the disabled arrow at the end of the range, where XP keeps it live
        for part, base in (("up", 0), ("down", 4)):
            art.put(f"scroll-{part}-{state}", th.draw("scrollbar", "arrowbtn", base + i, (SB, SB)))
        if state != "disabled":
            art.frame(f"scrollthumb-{state}", th.draw("scrollbar", "thumbbtnvert", i, (SB, 22)), (0, 5, 0, 5))
        grip = th._source("scrollbar", "grippervert", None, 4 if state == "disabled" else i)
        art.put(f"grip-{state}", on_clear(grip, (SB, 8), ((SB - grip.width + 1) // 2, 0)))
    art.put("scrolltrack-normal", th.draw("scrollbar", "lowertrackvert", 1, (SB, 1)))
    art.blank("scrolltrack-topglow-normal", "scrolltrack-bottomglow-normal")
    # the thumb is 21px: a clear column first makes it Kvantum's even 22, the channel 8px into it
    for state, i in (("normal", 1), ("focused", 2), ("pressed", 3), ("disabled", 5)):
        thumb = th._source("trackbar", "thumbright", None, i)
        art.put(f"slidercursor-{state}", on_clear(thumb, (22, 11), (1, 0)))
    art.frame("slider-normal", th.draw("trackbar", "trackvert", 1, (4, 9)), (2,) * 4, interior=False)
    art.blank("slider-normal", "slider-normal-top", "slider-normal-bottom")   # 4px across: nothing between its sides
    tick = msstyles.hexc(th.color("trackbar", "tics", None, "Color"))
    art.put("slider-tick-normal", on_clear(kv.solid(tick, (3, 1)), (5, 1), (0, 0)))
    art.frame("progress-normal", th.draw("progress", "bar", 1, (9, 13)), PROGRESS)
    chunk = th.draw("progress", "chunk", 1, (th._source("progress", "chunk", None, 1).width, 7))
    for state in ("normal", "disabled"):
        art.put(f"progress-pattern-{state}", on_clear(chunk.crop((0, 0, 6, 7)), (8, 7), (0, 0)))


def tabs(art, th):
    for state, part, i, top in (("normal", "tabitem", 1, 2), ("focused", "tabitem", 2, 2),
                                ("toggled", "toptabitem", 3, 0)):
        img = on_clear(th.draw("tab", part, i, (30, 22 - top)), (30, 22), (0, top))
        art.frame(f"tab-{state}", img, TAB)
    l, r, t, b = msstyles._ints(th.prop("tab", "pane", None, "SizingMargins"))
    pane = th._source("tab", "pane", None, 1)
    page = even_rows(pane.crop((l, t, pane.width - r, pane.height - b)))
    art.frame("tabframe-normal", pane, (l, t, r, b), interior=False)
    art.put("tabpage-normal", page)
    # where the selected tab's sides run down into the page's edge
    sel = th.draw("tab", "toptabitem", 3, (30, 22))
    T = Image.Transpose
    for half, x in (("leftjunct", 0), ("rightjunct", 30 - TAB[2])):
        for side, depth, turn in (("top", t, ()), ("bottom", b, (T.FLIP_TOP_BOTTOM,)), ("left", l, (T.TRANSPOSE,)),
                                  ("right", r, (T.TRANSPOSE, T.FLIP_LEFT_RIGHT))):
            img = sel.crop((x, 21, x + 3, 22)).resize((3, depth))
            for op in turn:
                img = img.transpose(op)
            art.put(f"tabframe-normal-{side}-{half}", img)
    return l, t, r, b


def lists(art, th):
    hilite = th.sys("Highlight")
    art.blank("itemview-normal", "itemview-focused")
    art.put("itemview-pressed", kv.solid(hilite))
    for name in ("itemview-toggled", "itemview-pressed-inactive"):
        art.put(name, kv.solid(th.sys("Btnface")))
    for state, i in (("normal", 1), ("focused", 2), ("pressed", 3), ("toggled", 1)):
        img = msstyles.over(th.draw("header", "headeritem", i, (40, 20)), th.draw("header", None, 1, (40, 20)))
        # a section has no left side of its own in Kvantum: XP's rounded end there is squared off
        for x in range(HEADER_END):
            img.paste(img.crop((HEADER_END, 0, HEADER_END + 1, 20)), (x, 0))
        art.frame(f"header-{state}", img, HEADER)
    img = msstyles.over(th.draw("header", "headeritem", 1, (40, 20)), th.draw("header", None, 1, (40, 20)))
    art.put("header-separator", img.crop((40 - HEADER[2], HEADER[1], 40, 20 - HEADER[3])), "y")
    for sign, i in (("plus", 1), ("minus", 2)):
        art.put(f"tree-{sign}-normal", th._source("treeview", "glyph", None, i))
    for d in ("up", "down"):
        art.put(f"sort-{d}-normal", kv.arrow_glyph(d, th.sys("BtnShadow")))


def bars(art, th):
    face, light, shadow = th.sys("Btnface"), th.sys("BtnHighlight"), th.sys("BtnShadow")
    bar = kv.solid(th.sys("MenuBar"), (4, 20))
    bar.paste(kv.rgb(light) + (255,), (0, 19, 4, 20))
    art.frame("menubar-normal", bar, (0, 0, 0, 1))
    hilite = th.sys("MenuHilight")
    art.blank("menuitem-normal", "menubaritem-normal")
    for state in ("focused", "pressed", "toggled"):
        art.put(f"menuitem-{state}", kv.solid(hilite))
        art.put(f"menubaritem-{state}", kv.solid(hilite))
    menu = kv.solid(shadow, (30, 30))
    menu.paste(kv.rgb(th.sys("Menu")) + (255,), (1, 1, 29, 29))
    kv.popup(art, "menu", menu, 3)
    # 9px in all, the line 3px down, 1px in from the item's ends (as wide as the item: a pixel or so)
    art.put("menuitem-separator", on_clear(kv.solid(shadow, (150, 1)), (152, 9), (1, 3)))
    art.blank("menuitem-tearoff-normal")
    tip = kv.solid(INFO_TEXT, (20, 20))
    tip.paste(kv.rgb(INFO_BK) + (255,), (1, 1, 19, 19))
    kv.popup(art, "tooltip", tip, 2)
    art.put("toolbar-normal", even_rows(th.draw("rebar", None, 1, (320, 34))))
    art.put("toolbar-separator", th.draw("toolbar", "separator", 1, (8, 22)), "y")
    kv.bar_handle(art, light, shadow)
    grip = Image.new("RGBA", (13, 13), kv.CLEAR)      # the status bar's size grip: Status.Gripper's dots
    dot = th._source("rebar", "gripper", None, 1)
    dot = dot.crop(dot.getbbox())
    for x, y in ((9, 1), (5, 5), (9, 5), (1, 9), (5, 9), (9, 9)):
        grip.paste(dot, (x, y))
    art.put("sizegrip-normal", grip)
    art.blank("splitter-grip-normal")
    for state, i in (("focused", 1), ("normal", 2)):
        cap = th.draw("window", "caption", i, (66, 24)).crop((32, 0, 33, 24))
        art.put(f"titlebar-{state}", cap)
    for name, part in MDI.items():
        for state, i in (("normal", 1), ("focused", 2), ("pressed", 3), ("disabled", 5)):
            art.put(f"mdi-{name}-{state}", th.draw("window", part, i, (16, 16)))
    icon = kv.solid(th.sys("ActiveCaption"), (16, 16))
    icon.paste(kv.rgb(th.sys("Window")) + (255,), (1, 4, 15, 15))
    art.put("mdi-menu-normal", icon)
    kv.dial(art, face, light, shadow, TEXT)


def main():
    args, th = msstyles.from_argv(sys.argv[1:])
    out, name = Path(args[0]), args[1]
    art = kv.Art()
    face, gray, white = th.sys("Btnface"), th.sys("GrayText"), th.sys("HighlightText")
    buttons(art, th)
    fields(art, th)
    ranges(art, th)
    page = tabs(art, th)
    lists(art, th)
    bars(art, th)
    kv.glyphs(art, TEXT, gray, TEXT, white)
    kv.focus(art, "focus", TEXT)
    sections = kv.sections(
        text=TEXT, window=TEXT, menu=(TEXT, white), bar=(TEXT, white), select=white, select_off=TEXT,
        group_text=msstyles.hexc(th.color("button", "groupbox", None, "TextColor")),
        title=(th.sys("InactiveCaptionText"), th.sys("CaptionText")), tip=INFO_TEXT, button=BUTTON, field=1,
        menu_side=3, tab=TAB, page=page, thumb=(0, 5, 0, 5), scroll=SB, header=HEADER, field_height=FIELD,
        progress=PROGRESS, chunk=8)
    base = msstyles.hexc(th.color("edit", key="FillColor"))
    link = msstyles.hexc(th.color("explorerbar", "normalgrouphead", None, "TextColor"))
    palette = {
        "window.color": face, "base.color": base, "alt.base.color": base, "button.color": face,
        "light.color": th.sys("BtnHighlight"), "mid.light.color": th.sys("Light3d"),
        "dark.color": th.sys("BtnShadow"), "mid.color": th.sys("BtnShadow"), "shadow.color": th.sys("DkShadow3d"),
        "highlight.color": th.sys("Highlight"), "inactive.highlight.color": face,
        "tooltip.base.color": INFO_BK, "text.color": TEXT, "window.text.color": TEXT, "button.text.color": TEXT,
        "disabled.text.color": gray, "tooltip.text.color": INFO_TEXT, "highlight.text.color": white,
        "inactive.highlight.text.color": TEXT, "progress.indicator.text.color": TEXT,
        "progress.inactive.indicator.text.color": TEXT, "link.color": link, "link.visited.color": link}
    general = dict(scroll_width=SB, slider_width=4, slider_handle_width=22, slider_handle_length=11,
                   toolbar_separator_thickness=8)
    kv.write(out, name, art, sections, palette, general,
             "Windows XP Luna Blue. Contains artwork from luna.msstyles (Microsoft): personal use only")


if __name__ == "__main__":
    main()
