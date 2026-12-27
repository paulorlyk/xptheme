"""Write a Kvantum theme (Qt 5 and Qt 6 widgets): NAME.svg, the pictures, and NAME.kvconfig, the
sizes and colours. Both XP themes use it; each brings its own pictures and colours.

Kvantum stretches every SVG object to the place it fills. How the pictures stay sharp:
  * a picture is whole-pixel rectangles at XP's own size, so at that size (and at 2x / 3x) it is
    exact. No Qt gradients (their steps differ from XP's) and no embedded PNGs (Qt smooths them);
  * Qt antialiases a rectangle that ends inside a pixel. Two that only touch there let the
    background through, so where a picture is opaque each one runs on under those drawn after it;
  * a frame's sides stretch along their length only, where their pixels don't change.

Kvantum's limits, the same for both themes:
  * a disabled control is its normal picture at 70% opacity (fixed in the code). Only indicators
    (arrows, drop buttons) and slider thumbs have a disabled picture of their own;
  * an object the theme leaves out is taken from Kvantum's dark default theme, so everything is
    supplied, even if empty (`Art.blank`);
  * indicators are square, at most 20px in a combo box, and centred. A spin button's are 10px, half the
    field; `Art.wide` gets them to XP's width in newer Qt versions;
  * the default button's ring is laid over whatever state the button is in.
"""
from PIL import Image, ImageFilter

from xpcommon import BOX, CHECK, MENU_BULLET, MENU_BULLET_AT, MENU_CHECK_AT, mark

STATES = ("normal", "focused", "pressed", "toggled")     # focused: under the pointer
SHADOW_DEPTH = 5                 # room for the popup shadow, each side
ARROW = 9                        # the arrow indicators' box
CLOSE = ("##...##", ".##.##.", "..###..", "..###..", ".##.##.", "##...##")
CLEAR = (0, 0, 0, 0)
AWAY = 1000
FINE = 4


def rgb(colour):
    """#rrggbb or a tuple as (r, g, b)."""
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5)) if isinstance(colour, str) else tuple(colour[:3])


def hexc(colour):
    return "#%02x%02x%02x" % rgb(colour)


def solid(colour, size=(1, 1)):
    return Image.new("RGBA", size, rgb(colour) + (255,))


def _opaque(img):
    return img.getextrema()[3][0] == 255


def _runs(line):
    """[start, end, colour] of each run of one colour."""
    out = []
    for i, c in enumerate(line):
        if out and out[-1][2] == c:
            out[-1][1] = i + 1
        else:
            out.append([i, i + 1, c])
    return out


def _covered(img):
    """An opaque picture's rectangles, each running to the right and bottom edge under the later
    ones."""
    w, h = img.size
    px, out, last = img.load(), [], None
    for y in range(h):
        row = [px[x, y] for x in range(w)]
        if row != last:
            out += [(x0, y, w - x0, h - y, c) for x0, _, c in _runs(row)]
        last = row
    return out


def _columns(img):
    """A picture stretched along y: an opaque column's rectangles run on to the bottom."""
    w, h = img.size
    px, out = img.load(), []
    for x0, x1, col in _runs([tuple(px[x, y] for y in range(h)) for x in range(w)]):
        full = all(c[3] == 255 for c in col)
        out += [(x0, y0, x1 - x0, (h if full else y1) - y0, c) for y0, y1, c in _runs(col) if c[3]]
    return out


def rects(img, along=None):
    """(x, y, w, h, colour) in painting order. `along`: the axis a side stretches on."""
    if _opaque(img):
        return _covered(img)
    if along == "x":
        turned = _columns(img.transpose(Image.Transpose.TRANSPOSE))
        return [(y, x, h, w, c) for x, y, w, h, c in turned]
    return _columns(img)


class Art:
    """The SVG's objects, one below the other."""

    def __init__(self):
        self.names, self.out, self.y, self.w = set(), [], 0, 1
        self.shifts = set()

    def raw(self, name, body, size):
        """`body(x, y)`: SVG drawn from that corner."""
        if name in self.names:
            raise ValueError(f"{name}: drawn twice")
        self.names.add(name)
        w, h = size
        # the clear rectangle fixes the object's bounds, which Kvantum maps to the place it fills
        self.out.append(f'<g id="{name}"><rect x="0" y="{self.y}" width="{w}" height="{h}" fill-opacity="0"/>'
                        f'{body(0, self.y)}</g>')
        self.y += h + 2
        self.w = max(self.w, w)

    def put(self, name, img, along=None):
        img = img.convert("RGBA")
        self.raw(name, lambda x, y: self._paths(img, x, y, along), img.size)

    @staticmethod
    def _paths(img, x0, y0, along=None):
        # (paths: a quarter shorter than <rect>, and quicker to load)
        return "".join(f'<path d="M{x0 + x} {y0 + y}h{w}v{h}H{x0 + x}z" fill="{hexc(c)}"'
                       + ("" if c[3] == 255 else f' fill-opacity="{c[3] / 255:.4f}"') + "/>"
                       for x, y, w, h, c in rects(img, along))

    def wide(self, name, img, narrow):
        """A picture wider than the square Kvantum gives it, centred on it: the parts beside the
        square are drawn inside it and moved out by a filter, which Qt doesn't count in the object's
        bounds. Qt before 6.7 has no filters: it draws the parts where they are, and `narrow`, the
        square's size, over everything; that one a filter moves out of sight."""
        img, narrow = img.convert("RGBA"), narrow.convert("RGBA")
        n, h = narrow.size
        left = (img.width - n) // 2
        right = img.width - n - left

        def moved(part, x, y, dx):
            # Qt draws what it filters at 1x and scales that smoothly: so at FINE times the size, scaled back
            self.shifts.add(dx)
            big = part.resize((part.width * FINE, part.height * FINE), Image.Resampling.NEAREST)
            return (f'<g transform="scale({1 / FINE})"><g filter="url(#shift{dx})">'
                    f'{self._paths(big, x * FINE, y * FINE)}</g></g>')

        def body(x, y):
            return (self._paths(img.crop((left, 0, left + n, h)), x, y)
                    + moved(img.crop((0, 0, left, h)), x, y, -left)
                    + moved(img.crop((left + n, 0, img.width, h)), x + n - right, y, right)
                    + moved(narrow, x, y, AWAY))
        self.raw(name, body, narrow.size)

    def blank(self, *names, size=(1, 1)):
        for name in names:
            self.raw(name, lambda x, y: "", size)

    def frame(self, name, img, sides, interior=None):
        """`img` cut into a frame's sides and corners (left, top, right, bottom) and, unless
        `interior` is False, its inside, as `interior` (default: the same name)."""
        img = img.convert("RGBA")
        l, t, r, b = sides
        w, h = img.size
        for part, box, along in (
                ("top", (l, 0, w - r, t), "x"), ("bottom", (l, h - b, w - r, h), "x"),
                ("left", (0, t, l, h - b), "y"), ("right", (w - r, t, w, h - b), "y"),
                ("topleft", (0, 0, l, t), None), ("topright", (w - r, 0, w, t), None),
                ("bottomleft", (0, h - b, l, h), None), ("bottomright", (w - r, h - b, w, h), None)):
            if box[2] > box[0] and box[3] > box[1]:
                self.put(f"{name}-{part}", img.crop(box), along)
        if interior is not False:
            self.put(interior or name, img.crop((l, t, w - r, h - b)))

    def svg(self):
        # (a filter's region, in parts of what it moves, holds the move and no more; AWAY's leaves it)
        shifts = "".join(f'<filter id="shift{dx}" x="-2" y="0" width="5" height="1"><feOffset dx="{dx * FINE}" dy="0"/>'
                         "</filter>" for dx in sorted(self.shifts))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.y}" '
                f'viewBox="0 0 {self.w} {self.y}">\n<defs>{shifts}</defs>\n' + "\n".join(self.out) + "\n</svg>\n")


# --- pictures both themes draw alike ----------------------------------------------------------

def arrow_glyph(direction, colour, rows=4, box=ARROW):
    """A solid arrow of `rows` rows (its base 2 * rows - 1 wide), centred in the box."""
    img = Image.new("RGBA", (box, box), CLEAR)
    x0, y0 = (box - 2 * rows + 1) // 2, (box - rows) // 2
    for y in range(rows):
        for x in range(y, 2 * rows - 1 - y):
            img.putpixel((x0 + x, y0 + y), rgb(colour) + (255,))
    turn = {"down": None, "up": Image.Transpose.FLIP_TOP_BOTTOM, "right": Image.Transpose.TRANSPOSE,
            "left": Image.Transpose.TRANSVERSE}[direction]
    return img if turn is None else img.transpose(turn)


def glyphs(art, text, gray, menu_text, menu_hot):
    """Arrows, the menus' check marks and bullets, and a tab's close button (XP has none)."""
    for d in ("up", "down", "left", "right"):
        for state in STATES + ("disabled",):
            art.put(f"arrow-{d}-{state}", arrow_glyph(d, gray if state == "disabled" else text))
        if d in ("left", "right"):
            for state, c in (("normal", menu_text), ("focused", menu_hot), ("pressed", menu_hot), ("disabled", gray)):
                art.put(f"menuitem-{d}-{state}", arrow_glyph(d, c))
    for kind, glyph, at in (("checkbox", CHECK, MENU_CHECK_AT), ("radio", MENU_BULLET, MENU_BULLET_AT)):
        for state, c in (("normal", menu_text), ("focused", menu_hot)):
            art.blank(f"menu-{kind}-{state}", size=(BOX, BOX))
            for value in ("checked", "tristate")[:2 if kind == "checkbox" else 1]:
                art.put(f"menu-{kind}-{value}-{state}", mark(glyph, rgb(c), at=at))
    art.blank("tab-tear")                # the edge of a scrolled tab row
    for state in STATES + ("disabled",):
        art.put(f"tab-close-{state}", mark(CLOSE, rgb(gray if state in ("normal", "disabled") else text)))


def focus(art, name, colour):
    """The dotted focus rectangle, one pixel on, one off (tiled: frame.patternsize 2)."""
    dot, gap = rgb(colour) + (255,), CLEAR
    for side, size in (("top", (2, 1)), ("bottom", (2, 1)), ("left", (1, 2)), ("right", (1, 2))):
        img = Image.new("RGBA", size, gap)
        img.putpixel((size[0] - 1, size[1] - 1), dot)
        art.put(f"{name}-{side}", img)
    art.put(f"{name}-topleft", solid(colour))
    art.blank(*(f"{name}-{c}" for c in ("topright", "bottomleft", "bottomright")))


def popup(art, name, img, side):
    """A popup's frame, `side` wide, alone and with XP's shadow (xpcommon.SHADOW: 2px right and
    down, 3px blur, 30% black) around it. The hints tell Kvantum how wide the shadow's room is."""
    art.frame(f"{name}-normal", img, (side,) * 4)
    d = SHADOW_DEPTH
    w, h = img.size
    mask = Image.new("L", (w + 2 * d, h + 2 * d), 0)
    mask.paste(255, (d + 2, d + 2, d + 2 + w, d + 2 + h))
    mask = mask.filter(ImageFilter.GaussianBlur(1.5)).point(lambda v: round(v * 0.3))
    out = Image.merge("RGBA", (Image.new("L", mask.size, 0),) * 3 + (mask,))
    out.paste(img.convert("RGB"), (d, d))
    art.frame(f"{name}-shadow", out, (side + d,) * 4, interior=False)
    for s in ("left", "top", "right", "bottom"):
        art.blank(f"{name}-shadow-hint-{s}", size=(d, d))


def dial(art, face, light, shadow, text):
    """A dial: XP has none, so a plain raised disc."""
    def disc(x, y):
        c = f'cx="{x + 20}" cy="{y + 20}"'
        return (f'<circle {c} r="19" fill="{hexc(shadow)}"/><circle cx="{x + 19.3}" cy="{y + 19.3}" r="18.3" '
                f'fill="{hexc(light)}"/><circle {c} r="17.5" fill="{hexc(face)}"/>')
    art.raw("dial", disc, (40, 40))
    art.raw("dial-handle", lambda x, y: f'<circle cx="{x + 5}" cy="{y + 5}" r="3" fill="{hexc(text)}"/>', (10, 10))
    art.blank("dial-focus", "dial-notches")


def bar_handle(art, light, shadow):
    """A movable toolbar's handle: a thin raised bar, as in Windows Classic."""
    img = Image.new("RGBA", (8, 22), CLEAR)
    img.paste(rgb(light) + (255,), (3, 2, 5, 20))
    img.paste(rgb(shadow) + (255,), (5, 2, 6, 20))
    art.put("toolbar-handle", img, "y")


# --- the configuration ------------------------------------------------------------------------

GENERAL = dict(
    x11drag="none", alt_mnemonic=True, respect_DE=True, click_behavior=0, animate_states=False,
    left_tabs=True, joined_inactive_tabs=False, attach_active_tab=True, mirror_doc_tabs=True,
    group_toolbar_buttons=False, toolbar_item_spacing=0, toolbar_interior_spacing=2, center_toolbar_handle=False,
    combo_as_lineedit=False, square_combo_button=False, combo_menu=False, combo_focus_rect=True,
    composite=True, translucent_windows=False, menu_shadow_depth=SHADOW_DEPTH, tooltip_shadow_depth=SHADOW_DEPTH,
    submenu_overlap=3, spread_menuitems=False, menu_separator_height=9, menubar_mouse_tracking=True,
    transient_scrollbar=False, scroll_arrows=True, scrollbar_in_view=True, scroll_min_extent=20,
    vertical_spin_indicators=True, spin_button_width=16, check_size=BOX, splitter_width=5,
    progressbar_thickness=13, spread_progressbar=False, spread_header=False, tree_branch_line=True,
    groupbox_top_label=False, dialog_button_layout=4, merge_menubar_with_toolbar=False,
    layout_spacing=6, layout_margin=9, small_icon_size=16, button_icon_size=16, toolbar_icon_size=22,
    fill_rubberband=False, no_window_pattern=True)
HACKS = dict(respect_darkness=True, normal_default_pushbutton=True, disabled_icon_opacity=50, tint_on_mouseover=0)


def section(colours, frame=None, sides=0, interior=None, indicator=None, size=ARROW, pad=(0, 0, 0, 0), space=4,
            min_size=(0, 0), tile=(0, 0), dots=0):
    """A widget's section with every key given, since Kvantum fills the missing ones from its dark
    default theme. `colours`: the text's (normal, hover, pressed, toggled), one for all, or None
    for the palette's. `sides`: the frame's left, top, right, bottom; `pad` the text's, likewise."""
    sides = (sides,) * 4 if isinstance(sides, int) else sides
    out = {"frame": bool(frame), "interior": bool(interior)}
    if frame:
        out["frame.element"] = frame
    if interior:
        out["interior.element"] = interior
    out["interior.x.patternsize"], out["interior.y.patternsize"] = tile
    out["frame.patternsize"], out["frame.expansion"] = dots, 0
    for i, side in enumerate(("left", "top", "right", "bottom")):
        out[f"frame.{side}"] = sides[i]
        out[f"text.margin.{side}"] = pad[i]
    out["indicator.element"] = indicator or "none"
    out.update({"indicator.size": size, "text.shadow": False, "text.bold": False, "text.iconspacing": space,
                "min_width": min_size[0], "min_height": min_size[1]})
    if colours:
        colours = (colours,) * 4 if isinstance(colours, str) else colours
        for state, c in zip(("normal", "focus", "press", "toggle"), colours):
            out[f"text.{state}.color"] = hexc(c)
    return out


def sections(text, window, menu, bar, select, select_off, group_text, title, tip, button, field, menu_side, tab, page,
             thumb, scroll, header, field_height, progress, chunk, group=4, menubar_item=0):
    """The sections, from what differs between the themes. Colours: `text`, on buttons;
    `window`, on windows and fields; `menu` and `bar`, a
    menu's and the menu bar's (text, highlighted text); `select` and `select_off`, a selected
    row's text with and without focus; `title` a caption's (inactive, active). Frame widths:
    `button`, `field`, `menu_side`, `tab`, `page`, `thumb`, `header`, `progress`, `group`,
    `menubar_item`. `chunk`: a progress block and its gap."""
    push = dict(frame="button", interior="button", sides=button)
    hot = lambda c: (c[0], c[1], c[1], c[1])  # noqa: E731
    field_text = dict(frame="lineedit", interior="lineedit", sides=field, min_size=(0, field_height))
    out = {
        "PanelButtonCommand": section(text, **push, indicator="arrow", pad=(6, 0, 6, 0), min_size=(0, 23)),
        "PanelButtonTool": section(text, frame="tbutton", interior="tbutton", sides=3, indicator="arrow"),
        "DropDownButton": section(text, frame="tbutton", interior="tbutton", sides=3, indicator="arrow-down"),
        "ToolboxTab": section(text, **push, indicator="arrow", pad=(6, 0, 6, 0)),
        "Dock": section(window),
        "DockTitle": section(window, pad=(3, 3, 3, 3)),
        "RadioButton": section(window, interior="radio", pad=(0, 1, 2, 1)),
        "CheckBox": section(window, interior="checkbox", pad=(0, 1, 2, 1)),
        "Focus": section(text, frame="focus", sides=1, dots=2),
        "GenericFrame": section(text, frame="common", sides=field),
        "LineEdit": section(None, **field_text, pad=(2, 0, 2, 0)),
        "ComboBox": section(window, frame="combobox", interior="combobox", sides=field, indicator="drop", size=20,
                            pad=(3, 0, 2, 0), min_size=(0, field_height)),
        "IndicatorSpinBox": section(text, indicator="spin", size=10),
        "IndicatorArrow": section(text, indicator="arrow"),
        "Tab": section(text, frame="tab", interior="tab", sides=tab, indicator="tab", size=13, pad=(6, 0, 6, 0)),
        "TabFrame": section(text, frame="tabframe", interior="tabpage", sides=page),
        "TabBarFrame": section(text),
        "TreeExpander": section(text, indicator="tree"),
        "HeaderSection": section(text, frame="header", interior="header", sides=header, indicator="sort",
                                 pad=(6, 0, 6, 0)),
        "SizeGrip": section(text, indicator="sizegrip", size=13),
        "Toolbar": section(text, interior="toolbar", indicator="toolbar", size=8),
        "Slider": section(text, frame="slider", interior="slider", sides=2),
        "SliderCursor": section(text, interior="slidercursor"),
        "Progressbar": section(window, frame="progress", interior="progress", sides=progress),
        "ProgressbarContents": section(text, interior="progress-pattern", tile=(chunk, 0)),
        "ItemView": section((window, window, select, select_off), interior="itemview"),
        "Splitter": section(window, indicator="splitter-grip"),
        "Scrollbar": section(text, indicator="scroll", size=scroll),
        "ScrollbarSlider": section(text, frame="scrollthumb", interior="scrollthumb", sides=thumb, indicator="grip",
                                   size=8),
        "ScrollbarGroove": section(text, interior="scrolltrack"),
        "MenuItem": section(hot(menu), interior="menuitem", indicator="menuitem", pad=(4, 0, 4, 0),
                            min_size=(0, 17)),
        "MenuBar": section(bar[0], frame="menubar", interior="menubar", sides=(0, 0, 0, 1)),
        "MenuBarItem": section(hot(bar), interior="menubaritem", pad=(6 - menubar_item, 2, 6 - menubar_item, 3),
                               **(dict(frame="menubaritem", sides=menubar_item) if menubar_item else {})),
        "TitleBar": {**section((title[0], title[1], title[1], title[1]), interior="titlebar", indicator="mdi", size=16,
                               pad=(3, 2, 3, 2)), "text.bold": True},
        "Menu": section(menu[0], frame="menu", interior="menu", sides=menu_side),
        "GroupBox": section(group_text, frame="group", sides=group),
        "ToolTip": section(tip, frame="tooltip", interior="tooltip", sides=2),
        "Window": section(None),
        "Dialog": section(None),
    }
    out["ItemView"]["text.press.inactive.color"] = hexc(select_off)
    return out


def write(folder, name, art, sections, palette, general, comment):
    """Both files. An object a section names but the picture lacks is an error: Kvantum would draw
    its dark default theme's instead."""
    missing = []
    for title, s in sections.items():
        need = []
        if s["interior"]:
            need.append(s["interior.element"] + "-normal")
        if s["frame"] and title != "Focus":
            need += [f"{s['frame.element']}-normal-{side}" for side in ("left", "top", "right", "bottom")
                     if s[f"frame.{side}"]]
        missing += [f"{title}: {n}" for n in need if n not in art.names]
    if missing:
        raise SystemExit("kvantum: not drawn: " + ", ".join(missing))
    value = lambda v: str(v).lower() if isinstance(v, bool) else str(v)  # noqa: E731
    text = []
    for title, keys in {"%General": {"author": "XP themes for Cinnamon", "comment": comment, **GENERAL, **general},
                        "GeneralColors": {k: hexc(v) for k, v in palette.items()}, "Hacks": HACKS, **sections}.items():
        text.append(f"[{title}]\n" + "".join(f"{k}={value(v)}\n" for k, v in keys.items()))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.kvconfig").write_text("\n".join(text))
    (folder / f"{name}.svg").write_text(art.svg())
    print(f"wrote {folder / name}.kvconfig and .svg ({len(art.names)} objects)")
