#!/usr/bin/env python3
"""Generate the XP Classic Kvantum theme, for Qt 5 and Qt 6 applications.

usage: gen_kvantum.py <out-dir> <name> --scheme PATH

Every edge is classic.py's drawing of it, in the scheme's colours; Kvantum's own limits are in
shared/tools/kvantum.py. Kvantum turns the vertical scroll bar and slider by itself for the
horizontal ones, whose edges are the same turned over.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I omits the script dir
sys.path.insert(1, str(Path(__file__).resolve().parents[2] / "shared/tools"))
from PIL import Image  # noqa: E402
import classic  # noqa: E402
import kvantum as kv  # noqa: E402
import scheme  # noqa: E402
from gen_checks import checkbox, radio  # noqa: E402

FIELD = 24                       # text fields and combo boxes: their 20px inside fits Kvantum's 20px drop button
SPIN = 14                        # spin buttons: all of Kvantum's 16px but the field's edge (XP: 16)
BUTTON = 3                       # the push button's edge with the default button's ring
TAB = (2, 4, 2, 0)               # left, top (2px of it the step up to the selected tab), right, bottom
PANE = classic.RAISED_SOFT


def on_clear(img, size, at):
    out = Image.new("RGBA", size, kv.CLEAR)
    out.paste(img.convert("RGBA"), at)
    return out


def buttons(art, sch):
    size = (30, 23)
    for state, key in (("normal", "normal"), ("focused", "normal"), ("pressed", "pressed"), ("toggled", "checked")):
        rings = classic.BUTTON[key]
        art.frame(f"button-{state}", classic.draw(sch, size, rings), (BUTTON,) * 4)
    # the default button: only WindowFrame's outer ring, so a pressed one still shows
    ring = kv.solid(sch.color("WindowFrame"), size)
    ring.paste(kv.CLEAR, (1, 1, size[0] - 1, size[1] - 1))
    art.frame("button-default", ring, (BUTTON,) * 4, interior=False)
    art.blank("button-default", "button-default-indicator")
    # tool buttons: flat ones show no normal state, the others are push buttons. Their inside is
    # tiled, for the checked ones' checkerboard
    for state, rings in (("normal", classic.RAISED_SOFT), ("focused", classic.THIN_RAISED),
                         ("pressed", classic.THIN_SUNKEN), ("toggled", classic.THIN_SUNKEN)):
        art.frame(f"tbutton-{state}", classic.draw(sch, (22, 22), rings), (3,) * 4, interior=False)
        art.put(f"tbutton-{state}", classic.dither(sch) if state == "toggled" else
                kv.solid(sch.color("ButtonFace"), (2, 2)))
    for value, key in (("", ""), ("checked", "checked-"), ("mixed", "tristate-")):
        for state in ("normal", "focused"):
            art.put(f"checkbox-{key}{state}", checkbox(sch, value, "normal"))
            if value != "mixed":
                art.put(f"radio-{key}{state}", radio(sch, value, "normal"))
    etched = classic.draw(sch, (12, 12), classic.ETCHED).convert("RGBA")
    etched.paste(kv.CLEAR, (2, 2, 10, 10))
    art.frame("group-normal", etched, (2,) * 4, interior=False)


def fields(art, sch):
    box = classic.draw(sch, (12, FIELD), classic.SUNKEN, face="Window")
    for name in ("lineedit", "combobox"):
        art.frame(f"{name}-normal", box, (2,) * 4)
    art.frame("common-normal", classic.draw(sch, (12, 12), classic.SUNKEN, face="Window"), (2,) * 4, interior=False)
    flat = [classic.ring("ButtonShadow")]
    for state in kv.STATES + ("disabled",):
        look = {"pressed": "pressed", "toggled": "pressed", "disabled": "disabled"}.get(state, "normal")
        # Kvantum's "pressed" list is also any list with the keyboard focus; an open one is "toggled"
        drop = classic.glyph_button(sch, (16, 20), classic.arrow("down"), "normal" if state == "pressed" else look,
                                    pressed_rings=flat)
        art.put(f"drop-{state}", on_clear(drop, (20, 20), (4, 0)))
        for part in ("up", "down"):
            # Kvantum also shows the disabled one at the end of the range, where XP doesn't
            for name in (part, {"up": "plus", "down": "minus"}[part]):
                art.wide(f"spin-{name}-{state}", *(classic.glyph_button(
                    sch, (w, 10), classic.arrow(part, 5), look, pressed_rings=classic.SUNKEN) for w in (SPIN, 10)))


def ranges(art, sch, sb):
    for state in ("normal", "focused", "pressed", "disabled"):
        # Kvantum draws the disabled arrow at the end of the range, where XP keeps it live
        look = "pressed" if state == "pressed" else "normal"
        for part in ("up", "down"):
            art.put(f"scroll-{part}-{state}", classic.glyph_button(sch, (sb, sb), classic.arrow(part), look))
        art.blank(f"grip-{state}")
    art.frame("scrollthumb-normal", classic.draw(sch, (sb, 20), classic.RAISED), (0, 2, 0, 2))
    if sch.color("Scrollbar") == sch.color("ButtonFace"):
        art.put("scrolltrack-normal", classic.dither(sch))
        tile = (2, 2)
    else:
        art.put("scrolltrack-normal", kv.solid(sch.color("Scrollbar")))
        tile = (0, 0)
    art.blank("scrolltrack-topglow-normal", "scrolltrack-bottomglow-normal")
    # the thumb is 21px: a clear column first makes it Kvantum's even 22, the channel 7-8px into it
    thumb = classic.thumb(sch, (11, 21), "bottom").transpose(Image.Transpose.TRANSPOSE)
    for state in ("normal", "disabled"):
        art.put(f"slidercursor-{state}", on_clear(thumb, (22, 11), (1, 0)))
    art.frame("slider-normal", classic.draw(sch, (4, 9), classic.SUNKEN), (2,) * 4, interior=False)
    art.blank("slider-normal", "slider-normal-top", "slider-normal-bottom")   # 4px across: nothing between its sides
    art.put("slider-tick-normal", on_clear(kv.solid(sch.color("ButtonText"), (3, 1)), (5, 1), (0, 0)))
    art.frame("progress-normal", classic.draw(sch, (9, 13), classic.THIN_SUNKEN), (2,) * 4)
    for state in ("normal", "disabled"):
        art.put(f"progress-pattern-{state}", on_clear(kv.solid(sch.color("Hilight"), (6, 9)), (8, 9), (0, 0)))
    return tile


def tabs(art, sch):
    def tab(top):
        h = 22 - top
        edge = classic.sided(PANE, ("bottom",))
        img = classic.draw_edge(sch, (30, h), edge, face="ButtonFace", chamfer=("top-left", "top-right"))
        img = img.convert("RGBA")
        for x, y in ((0, 0), (1, 0), (0, 1), (29, 0), (28, 0), (29, 1)):   # outside the cut corners
            img.putpixel((x, y), kv.CLEAR)
        return on_clear(img, (30, 22), (0, top))
    sel = tab(0)
    art.frame("tab-normal", tab(2), TAB)
    art.frame("tab-toggled", sel, TAB)
    pane = classic.draw(sch, (12, 12), PANE)
    art.frame("tabframe-normal", pane, (2,) * 4, interior=False)
    art.put("tabpage-normal", kv.solid(sch.color("ButtonFace")))
    # where the selected tab's sides run down into the page's edge
    T = Image.Transpose
    for half, x in (("leftjunct", 0), ("rightjunct", 28)):
        for side, turn in (("top", ()), ("bottom", (T.FLIP_TOP_BOTTOM,)), ("left", (T.TRANSPOSE,)),
                           ("right", (T.TRANSPOSE, T.FLIP_LEFT_RIGHT))):
            img = sel.crop((x, 21, x + 2, 22)).resize((2, 2))
            for op in turn:
                img = img.transpose(op)
            art.put(f"tabframe-normal-{side}-{half}", img)


def lists(art, sch):
    art.blank("itemview-normal", "itemview-focused")
    art.put("itemview-pressed", kv.solid(sch.color("Hilight")))
    for name in ("itemview-toggled", "itemview-pressed-inactive"):
        art.put(name, kv.solid(sch.color("ButtonFace")))
    head = classic.draw(sch, (20, 18), classic.RAISED)
    for state, img in (("normal", head), ("pressed", classic.draw(sch, (20, 18), [classic.ring("ButtonShadow")]))):
        art.frame(f"header-{state}", img, (2,) * 4)
    # Kvantum gives the sections between the first and the last no side edges, only this: the end of
    # one and the start of the next
    joint = Image.new("RGB", (2, 14))
    joint.paste(sch.color("ButtonShadow"), (0, 0, 1, 14))
    joint.paste(sch.color("ButtonHilight"), (1, 0, 2, 14))
    art.put("header-separator", joint)
    line, box, text = (sch.color(c) for c in ("ButtonShadow", "Window", "WindowText"))
    for sign in ("plus", "minus"):
        img = kv.solid(line, (9, 9))
        img.paste(box + (255,), (1, 1, 8, 8))
        img.paste(text + (255,), (2, 4, 7, 5))
        if sign == "plus":
            img.paste(text + (255,), (4, 2, 5, 7))
        art.put(f"tree-{sign}-normal", img)
    for d in ("up", "down"):
        art.put(f"sort-{d}-normal", kv.arrow_glyph(d, sch.hex("ButtonShadow")))


def bars(art, sch):
    face, light, shadow = (sch.hex(c) for c in ("ButtonFace", "ButtonHilight", "ButtonShadow"))
    art.frame("menubar-normal", kv.solid(sch.color("MenuBar"), (4, 20)), (0, 0, 0, 1))
    # only the open menu's item is drawn, a thin sunken box: XP's Classic bar doesn't light up
    clear = classic.draw(sch, (12, 19), classic.THIN_SUNKEN, face="MenuBar")
    art.frame("menubaritem-pressed", clear, (1,) * 4)
    art.frame("menubaritem-toggled", clear, (1,) * 4)
    for state in ("normal", "focused"):
        art.frame(f"menubaritem-{state}", Image.new("RGBA", (3, 3), kv.CLEAR), (1,) * 4)
    art.blank("menuitem-normal", "menuitem-tearoff-normal")
    for state in ("focused", "pressed", "toggled"):
        art.put(f"menuitem-{state}", kv.solid(sch.color("Hilight")))
    kv.popup(art, "menu", classic.draw(sch, (30, 30), classic.RAISED, face="Menu"), 3)
    line = Image.new("RGBA", (150, 2), kv.rgb(shadow) + (255,))
    line.paste(kv.rgb(light) + (255,), (0, 1, 150, 2))
    art.put("menuitem-separator", on_clear(line, (152, 9), (1, 3)))
    tip = kv.solid(sch.color("InfoText"), (20, 20))
    tip.paste(sch.color("InfoWindow") + (255,), (1, 1, 19, 19))
    kv.popup(art, "tooltip", tip, 2)
    art.put("toolbar-normal", kv.solid(face))
    sep = Image.new("RGBA", (8, 22), kv.CLEAR)
    sep.paste(kv.rgb(shadow) + (255,), (3, 0, 4, 22))
    sep.paste(kv.rgb(light) + (255,), (4, 0, 5, 22))
    art.put("toolbar-separator", sep, "y")
    kv.bar_handle(art, light, shadow)
    grip = Image.new("RGBA", (13, 13), kv.CLEAR)      # DFCS_SCROLLSIZEGRIP: diagonal grooves
    for y in range(13):
        for x in range(13):
            d = x + y - 12
            if d >= 0:
                grip.putpixel((x, y), (kv.rgb(light) if d % 4 == 0 else kv.rgb(shadow)) + (255,) if d % 4 != 3
                              else kv.CLEAR)
    art.put("sizegrip-normal", grip)
    art.blank("splitter-grip-normal")
    for state, c in (("focused", "ActiveTitle"), ("normal", "InactiveTitle")):
        art.put(f"titlebar-{state}", caption(sch, c))
    for name, glyph in (("close", "close"), ("maximize", "maximize"), ("minimize", "minimize"),
                        ("restore", "restore"), ("shade", "minimize")):
        for state in ("normal", "pressed"):
            art.put(f"mdi-{name}-{state}",
                    on_clear(classic.caption_button(sch, glyph, state == "pressed"), (16, 16), (0, 1)))
        art.put(f"mdi-{name}-disabled", on_clear(classic.caption_button(sch, glyph), (16, 16), (0, 1)))
    icon = kv.solid(sch.color("ActiveTitle"), (16, 16))
    icon.paste(sch.color("Window") + (255,), (1, 4, 15, 15))
    art.put("mdi-menu-normal", icon)
    kv.dial(art, face, light, shadow, sch.hex("ButtonText"))


def caption(sch, colour):
    """The caption's gradient, end to end (an MDI child's buttons sit on it)."""
    ramp = classic.gradient(sch.color(colour), sch.color("Gradient" + colour), 64)
    img = Image.new("RGB", (64, 1))
    for x, c in enumerate(ramp):
        img.putpixel((x, 0), tuple(c))
    return img


def main():
    args, sch = scheme.from_argv(sys.argv[1:])
    out, name = Path(args[0]), args[1]
    sb = sch.need_metrics("scroll bars").scroll_width
    art = kv.Art()
    buttons(art, sch)
    fields(art, sch)
    tile = ranges(art, sch, sb)
    tabs(art, sch)
    lists(art, sch)
    bars(art, sch)
    c = sch.hex
    kv.glyphs(art, c("ButtonText"), c("GrayText"), c("MenuText"), c("HilightText"))
    kv.focus(art, "focus", classic.focus_colour(sch, "ButtonFace", "ButtonText", "ButtonFace"))
    sections = kv.sections(
        text=c("ButtonText"), window=c("WindowText"), menu=(c("MenuText"), c("HilightText")),
        bar=(c("MenuText"), c("MenuText")),
        select=c("HilightText"), select_off=c("ButtonText"), group_text=c("WindowText"),
        title=(c("InactiveTitleText"), c("TitleText")), tip=c("InfoText"), button=BUTTON, field=2, menu_side=3,
        tab=TAB, page=2, thumb=(0, 2, 0, 2), scroll=sb, header=(2, 2, 2, 2), field_height=FIELD, progress=2,
        chunk=8, group=2, menubar_item=1)
    sections["ScrollbarGroove"]["interior.x.patternsize"], sections["ScrollbarGroove"]["interior.y.patternsize"] = tile
    for s in ("PanelButtonTool", "DropDownButton"):
        sections[s]["interior.x.patternsize"] = sections[s]["interior.y.patternsize"] = 2
    link = c("HotTrackingColor" if "HotTrackingColor" in sch.colors else "Hilight")
    palette = {
        "window.color": c("ButtonFace"), "base.color": c("Window"), "alt.base.color": c("Window"),
        "button.color": c("ButtonFace"), "light.color": c("ButtonHilight"), "mid.light.color": c("ButtonLight"),
        "dark.color": c("ButtonShadow"), "mid.color": c("ButtonShadow"), "shadow.color": c("ButtonDkShadow"),
        "highlight.color": c("Hilight"), "inactive.highlight.color": c("ButtonFace"),
        "tooltip.base.color": c("InfoWindow"), "text.color": c("WindowText"), "window.text.color": c("WindowText"),
        "button.text.color": c("ButtonText"), "disabled.text.color": c("GrayText"),
        "tooltip.text.color": c("InfoText"), "highlight.text.color": c("HilightText"),
        "inactive.highlight.text.color": c("ButtonText"), "progress.indicator.text.color": c("HilightText"),
        "progress.inactive.indicator.text.color": c("HilightText"), "link.color": link, "link.visited.color": link}
    general = dict(scroll_width=sb, slider_width=4, slider_handle_width=22, slider_handle_length=11,
                   toolbar_separator_thickness=8)
    kv.write(out, name, art, sections, palette, general, "Windows XP, Windows Classic style")


if __name__ == "__main__":
    main()
