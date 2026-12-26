#!/usr/bin/env python3
"""Generate the XP Classic Cinnamon desktop theme (cinnamon/cinnamon.css and its pictures).

usage: gen_cinnamon.py <out-dir> --scheme PATH

Cinnamon's shell is drawn by St, not GTK (see Luna's gen_cinnamon). Classic has
no bitmaps: every picture is a user32 edge (classic.py's rings) in the scheme's colours, written
as a pixel SVG (stcss.pixel_svg) so St draws it crisp at 2x/3x. An edge's middle rows and columns
are all alike, so St stretches its border images exactly at any size; only the checkerboards
(classic.dither: the focused window button, checked player buttons, the scroll bar track) are drawn
at one size. The layout follows Luna's desktop theme (the same panel applets and settings, the
same choices where XP and Cinnamon differ); the parts are Classic's:
  - the panel: XP Classic's taskbar, PANEL_H tall, ButtonFace under a raised top edge (ButtonLight,
    ButtonHilight); its buttons BUTTON_H tall, BUTTON_Y from the top;
  - the start button: a push button (classic.BUTTON normal; the menu open: pressed in, DFCS_PUSHED,
    the logo 1px down and right), logo only (the Cinnamon logo in ButtonText), START_W wide;
  - Quick Launch: flat toolbar buttons, QUICK_W wide, hovered a thin raised edge;
  - window buttons: push buttons TASK_W - TASK_GAP wide (with a TASK_GAP after each); the focused
    window's pressed in over the checkerboard (classic.BUTTON checked) with a bold title, as XP's; one
    asking for attention a flat Hilight block (no edge) with HilightText;
  - the tray: a thin sunken box (BDR_SUNKENOUTER) round the icons and clock, TRAY_RIGHT from the
    screen edge; the clock in ButtonText.
Measured on a real XP's screenshots: the taskbar, its buttons, Quick Launch's hover and gaps, the tray box,
the flashing button, the balloon's close box (hovered unchanged; pressed, its glyph 1px down and
right), the start menu (header, log-off bar, columns, the system buttons' hover).
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I omits the script dir
import classic  # noqa: E402
import classiccss  # noqa: E402,F401  (puts ../shared/tools on the path)
import scheme  # noqa: E402
from gen_checks import checkbox, radio  # noqa: E402
from gen_thumbnail import label_font  # noqa: E402
from stcss import (BALLOON_PAD, BALLOON_RADIUS,  # noqa: E402
                   DEFAULT_CSS, LOGO_SVG, pixel_svg, st_slices, svg_mask)
from xpcommon import BOX, BUTTON_HEIGHT, BUTTON_WIDTH, SHADOW  # noqa: E402

PANEL_H = 28            # XP Classic's taskbar: its 2px edge, 2px, a 22px button row, 2px
BUTTON_Y, BUTTON_H = 4, 22   # the buttons' rows (the start button, window buttons, the tray box)
BOTTOM = PANEL_H - BUTTON_Y - BUTTON_H   # 2: the taskbar's face below them
START_X = 2             # the start button's place in from the screen edge
START_ICON, START_ICON_X = 16, 6   # the logo (the menu applet's icon: XP Classic's flag size; 18 would fill the
                        # button's face, and pressed it would sit on the edge), in from the button's edge
START_W = START_ICON_X + START_ICON + START_ICON_X   # logo only: 28
QUICK_W = 23            # a Quick Launch button (a flat toolbar button)
QUICK_ICON_X = 3
QUICK_GAP = (5, 4)      # start button to the first, the last to the first window button (measured: XP Classic's)
TASK_W = 163            # a window button (XP's 160) and its gap: the window list's default button-width 150 + 13px padding
TASK_GAP = 3            # the clear columns after each window button
TASK_ICON_X = 4         # its icon, 16px, in from the button's edge: inside the 2px edge and 2px
TASK_TEXT_GAP = 3       # icon to title
PROGRESS_ALPHA = 0.4    # a window's progress (Cinnamon's overlay on its button): Hilight, this opaque, inside the edge
TASK_TEXT_RIGHT = 8     # a cut title ends this far before the picture's edge (the gap, the edge, 3px)
TRAY_RIGHT = 2          # the tray box ends this far from the screen edge
TRAY_PIC = 32           # the tray picture's width (its slices around a uniform middle)
TRAY_ICONS_X = 0        # the first applet's box in from the tray box's left edge
APPLET_PAD = (BUTTON_Y - BOTTOM, 4)   # each right-zone applet's padding: top (centred on the button row), sides
MENU_PANE_W = 160       # the start menu pictures' width (St stretches their middles)
MENU_LOGOFF_H = 40      # the log-off bar (as Luna's: XP's StartPanel.Logoff)
MENU_AVATAR = 48        # the user's picture (XP's user picture size), in a 1px ButtonHilight frame
MENU_USER_BLOCK = MENU_AVATAR + 2 + 6 + 18   # the user widget: the framed picture, Cinnamon's 6px spacing, the name (18px)
MENU_HEAD_H = 3 + 6 + MENU_USER_BLOCK + 6    # the header across the menu: the edge, a row of face, then the caption
                        # gradient (XP's is 40 rows, with no picture: the user's choice to show it), the user box
                        # (MENU_USER_BLOCK) centred on it
MENU_SEARCH_H = 36      # the search row, centred on the log-off bar
MENU_HEAD_W = 1024      # the menu picture's width: wider than any menu, so St only shrinks its middle
MENU_STRETCH = 1024     # rows in the start menu pictures' stretched middles (taller than any menu: St
                        # stretches a slice smoothly, and a short middle blended into the next slice)
MENU_EDGE = 2           # the start menu's raised edge (EDGE_RAISED, as a menu's)
DIALOG_W = 400          # Cinnamon's modal dialogs (as Luna's, which keeps its button row's sums)
DIALOG_SIDE = 3         # a dialog's frame: a fixed-size window's (EDGE_RAISED and 1px of ButtonFace)
DIALOG_PAD = 6          # the content's inset: the title here, everything else twice this
DIALOG_BUTTON_WIDE = 100   # the password dialog's two buttons ("Authenticate")
AUDIO_BUTTON_W = 120    # the audio device chooser's two buttons ("Sound Settings")
DIALOG_BUTTON_GAP = 12  # Cinnamon's button spacing (its JS)
INFO_PAD = (15, 12)     # an info message's text inside its frame: top/bottom, sides
PASSWORD_W = 260        # the password field's width
FIELD_PIC = 16          # a text field's picture (EDGE_SUNKEN round Window)
EDGE_PIC = 8            # applet menus' and the switcher's raised edge: its picture
SCROLL_PIC = 40         # the scroll bar thumb's picture height
SCROLL_TRACK_PIC = 2048 # the scroll bar track's checkerboard: taller than any menu, pinned to the top
SCROLL_MIN = 8          # the thumb's least length (as gen_scrollbars)
PLAYER_BUTTONS = (18, 16)   # the sound applet's player buttons (Cinnamon's sizes: controls, :small)
LEVEL_H, LEVEL_IN = 13, 2   # the OSD level: XP's progress bar height; its edge and gap (the fill inside)
SLIDER_H, SLIDER_TRACK, SLIDER_HANDLE, SLIDER_PIC = 22, 8, 7, 64   # the trackbar's band; its sunken
                        # channel (XP's 4, made taller as Luna's, so the fill has rows inside it); the
                        # handle's radius; the picture's width
SLIDER_FILL = 4         # the fill's height: the channel's inner rows
SLIDER_COLOUR = "ButtonShadow"   # the handle (Cinnamon draws a circle: XP's thumb can't be drawn); the fill is Hilight
MENU_GRAY = "ActiveTitle"   # greyed text in applet menus: the title bar's blue (as Luna's, the user's choice)
BALLOON_CLOSE = 18      # the balloons' close box (XP's: DFCS_FLAT, a ButtonShadow line round ButtonFace)
BALLOON_CLOSE_GLYPH = (["##.....##",   # its x, measured on a real XP's balloon (Marlett's, larger)
                        "###...###",
                        ".###.###.",
                        "..#####..",
                        "...###...",
                        "..#####..",
                        ".###.###.",
                        "###...###",
                        "##.....##"], (4, 5))
CALENDAR_DAY_RADIUS = 4
MENU_ITEM_PAD = 6       # a popup menu item's sides; separators are inset by it too
OSD_PAD = (12, 18)      # an OSD's contents inside its balloon: top/bottom, sides
SWITCHER_PAD = 19       # the Alt-Tab switcher's items inside its edge: the edge and the 16px Cinnamon 6.6's items
                        # can overflow by (a list sized for 64px icons holding 96px ones)
THUMB_W, THUMB_H = 250, 60   # the Themes chooser's picture (shown 125px wide)
THUMB_TASK_W = 70


def rgba(sch, name):
    return sch.color(name) + (255,)


def edge(sch, size, rings, face="ButtonFace", rect=None, open_sides=()):
    """`rings` round `face` as an RGBA image `size`, drawn into `rect` (x0, y0, x1, y1; default
    all of it) and clear outside. `open_sides`: sides left out (the taskbar's top edge only)."""
    w, h = size
    x0, y0, x1, y1 = rect or (0, 0, w, h)
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    part = classic.draw_edge(sch, (x1 - x0, y1 - y0), classic.sided(rings, open_sides), face=face)
    img.paste(part.convert("RGBA"), (x0, y0))
    return img


def button_row(sch, w, rings, face="ButtonFace", gap=0):
    """A panel button `w` wide (`gap` clear columns after it), PANEL_H tall: `rings` in the button rows."""
    return edge(sch, (w + gap, PANEL_H), rings, face, (0, BUTTON_Y, w, BUTTON_Y + BUTTON_H))


def balloon_close(sch, pressed):
    """The balloon's close box, BALLOON_CLOSE square: a ButtonShadow line round ButtonFace (DFCS_FLAT),
    BALLOON_CLOSE_GLYPH in ButtonText."""
    n = BALLOON_CLOSE
    img = classic.draw(sch, (n, n), [classic.ring("ButtonShadow")], "ButtonFace").convert("RGBA")
    rows, (gx, gy) = BALLOON_CLOSE_GLYPH
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == "#":
                img.putpixel((gx + x + pressed, gy + y + pressed), rgba(sch, "ButtonText"))
    return img


def checked(sch, w, gap=0):
    """The focused window button: pressed in (classic.BUTTON checked) over the checkerboard,
    ButtonHilight where x + y is odd from the button's corner (classic.DITHER_POS); returns
    (image with the checkerboard clear, its pixel_svg checkers)."""
    img = button_row(sch, w, classic.BUTTON["checked"], gap=gap)
    n = len(classic.BUTTON["checked"])
    x, y, cw, ch = n, BUTTON_Y + n, w - 2 * n, BUTTON_H - 2 * n
    img.paste((0, 0, 0, 0), (x, y, x + cw, y + ch))
    return img, [(x, y, cw, ch, sch.color("ButtonHilight"), sch.color("ButtonFace"), (1 + x + y) % 2)]


def images(sch, out):
    """Write the pictures (as pixel_svg)."""
    def save(name, img, checkers=()):
        (out / f"{name}.svg").write_text(pixel_svg(img, checkers))

    # the taskbar: ButtonFace under the top edge (EDGE_RAISED's top lines), stretched across the panel
    save("taskbar", edge(sch, (8, PANEL_H), classic.RAISED, open_sides=("left", "bottom", "right")))
    # the start button (with START_X clear columns before it)
    for name, rings in (("normal", classic.BUTTON["normal"]), ("pressed", classic.SUNKEN_SOFT)):
        img = Image.new("RGBA", (START_X + START_W, PANEL_H))
        img.alpha_composite(button_row(sch, START_W, rings), (START_X, 0))
        save(f"start-{name}", img)
    save("quick-hot", button_row(sch, QUICK_W, classic.THIN_RAISED))
    save("task-normal", button_row(sch, TASK_W - TASK_GAP, classic.BUTTON["normal"], gap=TASK_GAP))
    flash = Image.new("RGBA", (TASK_W, PANEL_H))   # a flat Hilight block, no edge (XP's)
    flash.paste(rgba(sch, "Hilight"), (0, BUTTON_Y, TASK_W - TASK_GAP, BUTTON_Y + BUTTON_H))
    save("task-flash", flash)
    save("task-pressed", *checked(sch, TASK_W - TASK_GAP, TASK_GAP))
    # a window's progress (XP has none): the button's face, inside its edge, tinted in Hilight (the
    # progress bar's colour); Cinnamon lays it over the whole button (icon and title too) and clips
    # it at the progress
    n = len(classic.BUTTON["normal"])
    tint = Image.new("RGBA", (TASK_W, PANEL_H))
    tint.paste(rgba(sch, "Hilight")[:3] + (round(255 * PROGRESS_ALPHA),),
               (n, BUTTON_Y + n, TASK_W - TASK_GAP - n, BUTTON_Y + BUTTON_H - n))
    save("task-progress", tint)
    # the tray: a thin sunken box, TRAY_RIGHT clear columns after it
    save("tray", edge(sch, (TRAY_PIC, PANEL_H), classic.THIN_SUNKEN,
                      rect=(0, BUTTON_Y, TRAY_PIC - TRAY_RIGHT, BUTTON_Y + BUTTON_H)))

    # the start menu (XP's under Windows Classic): Menu in its raised edge; the header across it in
    # ActiveTitle (unverified); the log-off bar Menu below an etched line (ButtonShadow over
    # ButtonHilight, a column of face from the edge at each end; a row of face above it, for St's
    # smooth stretch), measured
    h = MENU_HEAD_H + MENU_STRETCH + MENU_LOGOFF_H
    frame = edge(sch, (MENU_HEAD_W, h), classic.RAISED, "Menu")
    e = MENU_EDGE
    # the header: the caption gradient (ActiveTitle to GradientActiveTitle, GradientFill's ramp; St
    # shrinks it smoothly to the menu's width), a column and row of face inside the edge (measured)
    ramp = classic.gradient(sch.color("ActiveTitle"), sch.color("GradientActiveTitle"), MENU_HEAD_W - 2 * e - 2)
    for i, colour in enumerate(ramp):
        frame.paste(tuple(colour[:3]) + (255,), (e + 1 + i, e + 1, e + 2 + i, MENU_HEAD_H))
    y = h - MENU_LOGOFF_H + 1
    frame.paste(rgba(sch, "ButtonShadow"), (e + 1, y, MENU_HEAD_W - e - 1, y + 1))
    frame.paste(rgba(sch, "ButtonHilight"), (e + 1, y + 1, MENU_HEAD_W - e - 1, y + 2))
    save("menu-frame", frame)
    # the sidebar between them: clear (the frame's Menu), an etched line towards the places (measured)
    side = Image.new("RGBA", (MENU_PANE_W, h))
    side.paste(rgba(sch, "ButtonShadow"), (MENU_PANE_W - 2, MENU_HEAD_H, MENU_PANE_W - 1, MENU_HEAD_H + MENU_STRETCH))
    side.paste(rgba(sch, "ButtonHilight"), (MENU_PANE_W - 1, MENU_HEAD_H, MENU_PANE_W, MENU_HEAD_H + MENU_STRETCH))
    save("menu-sidebar", side)
    # its system buttons, hovered: a thin raised edge (a hot toolbar button's)
    # text fields: EDGE_SUNKEN round Window
    save("field", edge(sch, (FIELD_PIC, FIELD_PIC), classic.SUNKEN, "Window"))
    # scroll bars (the start menu's: St's have no arrows): the thumb EDGE_RAISED on ButtonFace; the
    # track Scrollbar, or the checkerboard when that is ButtonFace (as gen_scrollbars)
    sw = sch.need_metrics("scroll bars").scroll_width
    save("scroll-thumb", edge(sch, (sw, SCROLL_PIC), classic.RAISED))
    track = Image.new("RGBA", (sw, SCROLL_TRACK_PIC))
    save("scroll-track", track, [(0, 0, sw, SCROLL_TRACK_PIC, sch.color("ButtonHilight"), sch.color("ButtonFace"), 0)])
    # applet menus: EDGE_RAISED round Menu, as XP's menus
    save("menu-edge", edge(sch, (EDGE_PIC, EDGE_PIC), classic.RAISED, "Menu"))
    save("switcher-edge", edge(sch, (EDGE_PIC, EDGE_PIC), classic.RAISED))   # the same round ButtonFace
    # their separators: etched, ButtonShadow over ButtonHilight (as gen_menus)
    sep = Image.new("RGBA", (4, 2), rgba(sch, "ButtonShadow"))
    sep.paste(rgba(sch, "ButtonHilight"), (0, 1, 4, 2))
    save("menu-separator", sep)
    # sliders: the channel (EDGE_SUNKEN round ButtonFace) centred in the slider's band, its whole width
    track = Image.new("RGBA", (SLIDER_PIC, SLIDER_H))
    track.alpha_composite(edge(sch, (SLIDER_PIC, SLIDER_TRACK), classic.SUNKEN), (0, (SLIDER_H - SLIDER_TRACK) // 2))
    save("slider-track", track)
    # the OSDs' level and the player's position: the progress bar's thin sunken edge round ButtonFace
    save("level-track", edge(sch, (SLIDER_PIC, LEVEL_H), classic.THIN_SUNKEN))
    # the calendar's month arrows (scroll bar arrow buttons)
    for side_, glyph in (("left", classic.arrow("left")), ("right", classic.arrow("right"))):
        for state in ("normal", "pressed"):
            save(f"calendar-{side_}-{state}", classic.glyph_button(sch, (sw, sw), glyph, state).convert("RGBA"))
    # the player's buttons: flat toolbar buttons (hot: thin raised; pressed: thin sunken; checked:
    # thin sunken over the checkerboard), at Cinnamon's two sizes with their 6px padding
    for size in PLAYER_BUTTONS:
        n = size + 12
        save(f"player-{size}-hot", _open_edge(sch, (n, n), classic.THIN_RAISED))
        save(f"player-{size}-pressed", _open_edge(sch, (n, n), classic.THIN_SUNKEN))
        save(f"player-{size}-checked", _open_edge(sch, (n, n), classic.THIN_SUNKEN),
             [(1, 1, n - 2, n - 2, sch.color("ButtonHilight"), sch.color("ButtonFace"), 0)])
    # the notifications' close box: XP's flat one (measured); pressed, the glyph 1px down and right (measured)
    for name in ("normal", "pressed"):
        save(f"balloon-close-{name}", balloon_close(sch, name == "pressed"))
    # check boxes and radio buttons in menus (and switches): XP's 13px (gen_checks)
    for name, value in (("off", False), ("on", True)):
        save(f"popup-check-{name}", checkbox(sch, value, "normal"))
        save(f"popup-radio-{name}", radio(sch, value, "normal"))
    # dialogs: a fixed-size window's frame (EDGE_RAISED, 1px of ButtonFace) all round, no caption
    save("dialog", edge(sch, (16, 16), classic.RAISED + [classic.ring("ButtonFace")]))
    for name, rings in (("normal", classic.BUTTON["normal"]), ("default", classic.BUTTON["default"]),
                        ("pressed", classic.BUTTON["pressed"])):
        save(f"dialog-button-{name}", edge(sch, (16, BUTTON_HEIGHT), rings))


def _open_edge(sch, size, rings):
    """`rings` with a clear middle (a flat button's edge over whatever is under it)."""
    img = edge(sch, size, rings)
    n = len(rings)
    img.paste((0, 0, 0, 0), (n, n, size[0] - n, size[1] - n))
    return img


def thumbnail(sch):
    """The Themes chooser picture: the desktop colour over the taskbar: the start button with the
    Cinnamon logo, a focused window button and the tray with its clock (DejaVu Sans, never Tahoma)."""
    img = Image.new("RGBA", (THUMB_W, THUMB_H), rgba(sch, "Background"))
    top = THUMB_H - PANEL_H
    img.alpha_composite(edge(sch, (THUMB_W, PANEL_H), classic.RAISED, open_sides=("left", "bottom", "right")), (0, top))
    img.alpha_composite(button_row(sch, START_W, classic.BUTTON["normal"]), (START_X, top))
    logo = svg_mask(LOGO_SVG, START_ICON)
    if logo is not None:
        img.paste(rgba(sch, "ButtonText"), (START_X + START_ICON_X, top + BUTTON_Y + (BUTTON_H - START_ICON) // 2), logo)
    tx = START_X + START_W + QUICK_GAP[0]
    task, [(cx, cy, cw, ch, a, b, phase)] = checked(sch, THUMB_TASK_W)
    task = task.copy()
    for y in range(cy, cy + ch):
        for x in range(cx, cx + cw):
            task.putpixel((x, y), (a if (x - cx + y - cy) % 2 == phase % 2 else b) + (255,))
    img.alpha_composite(task, (tx, top))
    draw = ImageDraw.Draw(img)
    draw.text((tx + TASK_ICON_X + 1, top + BUTTON_Y + BUTTON_H // 2 + 1), "XP Classic", fill=rgba(sch, "ButtonText"),
              font=label_font(), anchor="lm")
    tray_x = tx + THUMB_TASK_W + TASK_GAP
    img.alpha_composite(edge(sch, (THUMB_W - tray_x, PANEL_H), classic.THIN_SUNKEN,
                             rect=(0, BUTTON_Y, THUMB_W - tray_x - TRAY_RIGHT, BUTTON_Y + BUTTON_H)), (tray_x, top))
    draw.text((THUMB_W - TRAY_RIGHT - 1 - APPLET_PAD[1], top + BUTTON_Y + BUTTON_H // 2), "12:00 PM",
              fill=rgba(sch, "ButtonText"), font=label_font(), anchor="rm")
    return img


def css(sch):
    sy = sch.hex
    n = len(classic.BUTTON["normal"])
    # the panel buttons' slices: their edges and a column (row) into the uniform middle; the clear rows
    # above and below them in the top and bottom slices, so any panel height stretches the middle only
    top, bottom = BUTTON_Y + n + 1, BOTTOM + n + 1
    task = lambda img, right=n + 1 + TASK_GAP: f'border-image: url("{img}.svg") {st_slices(top, right, bottom, n + 1)};'  # noqa: E731
    menu, wl, gwl = ".menu-cinnamon-org-applet", ".window-list-item-box", ".grouped-window-list-item-box"
    # the window button's right padding makes it TASK_W (button-width 150 + padding); the title's own
    # padding brings its end to TASK_TEXT_RIGHT, never below 0 (a negative padding hid the title on
    # some Cinnamons), so at XP's 163 the title ends a pixel further left
    task_right = TASK_W - 150 - TASK_ICON_X
    title_right = max(0, TASK_TEXT_RIGHT - task_right)
    out = [f'@import url("{DEFAULT_CSS}");', "",
           "/* XP Classic for Cinnamon, generated by tools/gen_cinnamon.py from the colour scheme. */", "",
           "/* the taskbar */",
           f'.panel-bottom {{ background-color: {sy("ButtonFace")}; border-image: url("taskbar.svg") {st_slices(3, 1, 1, 1)}; '
           f"box-shadow: none; font-weight: normal; color: {sy('ButtonText')}; }}",
           ".panel-bottom .panelLeft { padding: 0; spacing: 0; }",
           "",
           "/* the start button, logo only (the applet's icon, its label left empty); pressed while the menu is open */",
           f"{menu}, {menu}:hover {{ background-color: transparent; background-image: none; {task('start-normal', n + 1)} "
           f"width: {START_W - START_ICON_X}px; padding: {BUTTON_Y - BOTTOM}px 0 0 {START_X + START_ICON_X}px; }}",
           f"{menu}:checked, {menu}:checked:hover {{ {task('start-pressed', n + 1)} padding: {BUTTON_Y - BOTTOM + 2}px 0 0 {START_X + START_ICON_X + 1}px; "
           f"width: {START_W - START_ICON_X - 1}px; }}",
           f"{menu} .system-status-icon, {menu} .applet-icon {{ color: {sy('ButtonText')}; }}",
           "",
           "/* Quick Launch (the panel launchers): flat toolbar buttons; St never marks a launcher :active */",
           f".panel-launchers-cinnamon-org-applet {{ padding: 0 {QUICK_GAP[1]}px 0 {QUICK_GAP[0]}px; }}",
           ".panel-launchers { spacing: 0; padding: 0; }",
           f".panel-launchers .launcher {{ padding: {BUTTON_Y - BOTTOM}px {QUICK_W - QUICK_ICON_X - 16}px 0 {QUICK_ICON_X}px; transition-duration: 0; }}",
           '.panel-launchers .launcher:hover { background-color: transparent; background-image: none; '
           f'border-image: url("quick-hot.svg") {st_slices(BUTTON_Y + 2, 2, BOTTOM + 2, 2)}; }}',
           "",
           "/* window list buttons: push buttons; the focused window's pressed in over the checkerboard, its title bold */",
           ".window-list-box { padding: 0; spacing: 0; }",
           f"{wl}, {wl}.bottom {{ {task('task-normal')} border-width: 0; background-color: transparent; "
           f"color: {sy('ButtonText')}; padding: {BUTTON_Y - BOTTOM}px {task_right}px 0 {TASK_ICON_X}px; "
           f"spacing: {TASK_TEXT_GAP}px; font-weight: normal; }}",
           f"{wl}.bottom StLabel {{ padding-left: 0; padding-right: {title_right}px; }}",
           f"{wl}.bottom .grouped-window-list-notifications-badge-label {{ padding: 0; }}",
           f"{wl}:hover {{ {task('task-normal')} background-color: transparent; }}",
           # pressed in: the icon and title 1px right and down (padding on the box would widen it)
           f"{wl}:focus, {wl}:focus:hover {{ {task('task-pressed')} background-color: transparent; "
           f"padding-top: {BUTTON_Y - BOTTOM + 2}px; font-weight: bold; }}",
           f"{wl}:focus > StBin {{ padding-left: 1px; }}",
           f"{wl}.bottom.window-list-item-demands-attention, {wl}.bottom.window-list-item-demands-attention:hover {{ "
           f"{task('task-flash')} background-color: transparent; color: {sy('HilightText')}; }}",
           "",
           "/* the grouped window list: running apps are buttons, pinned ones only when hovered */",
           f"{gwl}, {gwl}.bottom {{ border-width: 0; background-color: transparent; color: {sy('ButtonText')}; }}",
           f"{gwl}:active, {gwl}:hover, {gwl}:active:hover {{ {task('task-normal')} background-color: transparent; }}",
           f"{gwl}:focus, {gwl}:focus:hover {{ {task('task-pressed')} background-color: transparent; }}",
           f"{gwl}.bottom.grouped-window-list-item-demands-attention, {gwl}.bottom.grouped-window-list-item-demands-attention:hover {{ "
           f"{task('task-flash')} background-color: transparent; color: {sy('HilightText')}; }}",
           "",
           "/* a window's progress (Cinnamon's overlay, the whole button clipped at the progress): the face tinted */",
           f"{wl} .progress, {gwl} .progress {{ background-color: transparent; {task('task-progress')} }}",
           "",
           "/* the tray and clock: a thin sunken box */",
           f'.panel-bottom .panelRight, .panel-bottom .panelRight:ltr {{ background-image: none; '
           f'border-image: url("tray.svg") {st_slices(BUTTON_Y + 2, TRAY_RIGHT + 2, BOTTOM + 2, 2)}; '
           f"padding: 0 {TRAY_RIGHT + 1}px 0 {TRAY_ICONS_X + 1}px; spacing: 0; }}",
           ".panel-bottom .panelRight .applet-box:hover { background-color: transparent; }",
           f".panel-bottom .panelRight .applet-box {{ padding: {APPLET_PAD[0]}px {APPLET_PAD[1]}px 0 {APPLET_PAD[1]}px; spacing: 0; }}",
           # Cinnamon bug, linuxmint/cinnamon#14184 (as Luna's): a crowded panel ellipsizes the layout label
           "/* the keyboard layout indicator: keep the panel from squeezing its label to \"...\" */",
           ".panel-status-button .applet-label { min-width: 1.5em; }",
           f".panel-bottom .applet-label, .calendar-cinnamon-org-applet .applet-label {{ color: {sy('ButtonText')}; }}",
           f".panel-bottom .applet-icon, .panel-bottom .system-status-icon {{ color: {sy('ButtonText')}; }}",
           ""] + popups_css(sch) + menu_css(sch) + dialog_css(sch) + switcher_css(sch)
    return "\n".join(out)


def lock_css(text, frame, field_text, inner):
    """Cinnamon 6.8's lock screen (its internal screensaver): the unlock dialog is a .prompt-dialog in
    .screen-shield, whose rules (no padding, 34em wide, a 128px picture, white text, a translucent
    field) outrank the dialogs' one-class ones. It is drawn as the password dialog: the user's picture
    in its ButtonShadow line, the name bold in ButtonText, XP's text field. It has no buttons, so the
    content box has no bottom margin, and the dialog is inset equally all round."""
    s = ".screen-shield .dialog.prompt-dialog"
    entry = ".screen-shield .prompt-dialog-password-entry"
    return [
        f"{s} {{ width: {inner}px; padding: {2 * DIALOG_PAD}px {DIALOG_PAD}px; spacing: 0; }}",
        f"{s} .dialog-content-box {{ margin-bottom: 0; }}",
        f"{s} .user-icon, {s} .user-icon.user-avatar {{ icon-size: 64px; border: 1px solid {frame}; "
        "border-radius: 0; box-shadow: none; }",
        f"{s} .user-widget-label {{ color: {text}; font-weight: bold; font-size: 1em; margin-bottom: 0; }}",
        f"{entry}, {entry}:focus {{ width: {PASSWORD_W}px; background-color: transparent; color: {field_text}; }}",
        f"{s} .prompt-dialog-info-label, {s} .prompt-dialog-error-label {{ color: {text}; text-align: center; "
        f"font-size: 1em; padding: 0; border: 0; border-radius: 0; background-color: transparent; }}",
    ]


def dialog_css(sch):
    """Cinnamon's modal dialogs (confirmations, Run, authentication, log-out) as XP dialog windows
    with no caption: a fixed-size window's frame all round, ButtonFace with ButtonText, the title
    bold in the body, XP's push buttons (default and focused with the WindowFrame ring; disabled
    text embossed, ButtonShadow over ButtonHilight). Every part is an edge round a uniform middle,
    so any size is exact; the dialogs are DIALOG_W wide as Luna's, which sizes two buttons 75px."""
    sy = sch.hex
    inner = DIALOG_W - 2 * DIALOG_PAD
    row = (inner - 2 * BUTTON_WIDTH - DIALOG_BUTTON_GAP) // 2
    text = sy("ButtonText")
    d, b = ".dialog", ".dialog .dialog-button-box .dialog-button"
    e = ".dialog.end-session-dialog"
    kinds = lambda st: ", ".join(f"{b}{st}{k}" for k in ("", ":default", ":destructive-action"))  # noqa: E731
    button = lambda name: f'border-image: url("dialog-button-{name}.svg") {st_slices(4, 4, 4, 4)};'  # noqa: E731
    frame = f'border-image: url("dialog.svg") {st_slices(DIALOG_SIDE + 1, DIALOG_SIDE + 1, DIALOG_SIDE + 1, DIALOG_SIDE + 1)};'
    field = f'border-image: url("field.svg") {st_slices(3, 3, 3, 3)};'
    emboss = f"color: {sy('ButtonShadow')}; text-shadow: 1px 1px 0 {sy('ButtonHilight')};"
    return [
        "",
        "/* modal dialogs: XP dialog windows with no caption, the frame all round */",
        f"{d} {{ width: {inner}px; min-width: 0; padding: {DIALOG_SIDE}px {DIALOG_PAD}px {2 * DIALOG_PAD}px {DIALOG_PAD}px; border: 0; "
        f"border-radius: 0; background-color: transparent; box-shadow: none; color: {text}; {frame} }}",
        f"{d}.prompt-dialog {{ width: {inner}px; min-width: 0; }}",
        # the log-out dialog's 2 to 5 buttons fill its row, and it grows with them
        f"{e} {{ width: auto; min-width: {inner}px; }}",
        f"{e} .dialog-button-box {{ padding: 0 {DIALOG_PAD}px; }}",
        f"{d} .dialog-content-box, .run-dialog .dialog-content-box {{ margin: 0 0 {2 * DIALOG_PAD}px 0; spacing: {2 * DIALOG_PAD}px; max-width: {inner}px; }}",
        f"{d} .message-dialog-content {{ spacing: {2 * DIALOG_PAD}px; }}",
        ".run-dialog .dialog-content-box { margin-bottom: 0; }",
        f".info-osd {{ width: {DIALOG_W - 2 * INFO_PAD[1]}px; padding: {INFO_PAD[0]}px {INFO_PAD[1]}px; border: 0; border-radius: 0; "
        f"background-color: transparent; box-shadow: none; color: {text}; {frame} }}",
        f"{d} .message-dialog-content .message-dialog-title, {d} .confirm-dialog-title {{ color: {text}; "
        f"text-shadow: none; text-align: left; font-weight: bold; font-size: 1em; height: auto; "
        f"padding: {2 * DIALOG_PAD - DIALOG_SIDE}px 0 0 {DIALOG_PAD}px; }}",
        f"{d} .message-dialog-content > *, {d} .dialog-list {{ margin: 0 {DIALOG_PAD}px; }}",
        f"{d} .message-dialog-content > .message-dialog-title {{ margin: 0; }}",
        f"{d} .message-dialog-content .message-dialog-description, {d} .message-dialog-content .message-dialog-caption, "
        f"{d} .run-dialog-description, {d} .prompt-dialog-info-label, {d} .prompt-dialog-null-label, "
        f"{d} .dialog-list .dialog-list-title, {d} .dialog-list .dialog-list-box .dialog-list-item .dialog-list-item-title, "
        f"{d} .polkit-dialog-user-layout {{ color: {text}; text-align: left; }}",
        f".run-dialog-description {{ color: {text}; }}",
        # XP's text field: EDGE_SUNKEN round Window
        f".run-dialog-entry, .prompt-dialog-password-entry, .run-dialog-entry:focus, .prompt-dialog-password-entry:focus {{ "
        f"width: auto; background-color: transparent; color: {sy('WindowText')}; border: 0; border-radius: 0; box-shadow: none; "
        f"padding: 4px 5px; caret-color: {sy('WindowText')}; selection-background-color: {sy('Hilight')}; "
        f"selected-color: {sy('HilightText')}; {field} }}",
        f".prompt-dialog-password-entry, .prompt-dialog-password-entry:focus {{ width: {PASSWORD_W}px; }}",
        f".run-dialog-entry StLabel.hint-text, .prompt-dialog-password-entry StLabel.hint-text {{ color: {sy('GrayText')}; }}",
        f".caps-lock-warning-label {{ color: {text}; }}",
        # the buttons: two at XP's 75x23 (the row's padding)
        f"{d} .dialog-button-box {{ padding: 0 {row}px; }}",
        f"{d}.prompt-dialog .dialog-button-box {{ padding: 0 {(inner - 2 * DIALOG_BUTTON_WIDE - DIALOG_BUTTON_GAP) // 2}px; }}",
        f"{d}.audio-device-selection-dialog .dialog-button-box {{ padding: 0 {(inner - 2 * AUDIO_BUTTON_W - DIALOG_BUTTON_GAP) // 2}px; }}",
        f".polkit-dialog-user-combo, .polkit-dialog-user-combo:focus, .polkit-dialog-user-combo:insensitive {{ "
        f"background-color: transparent; box-shadow: none; border-radius: 0; color: {text}; padding: 2px 8px; }}",
        f".polkit-dialog-user-combo:hover, .polkit-dialog-user-combo:active, .polkit-dialog-user-combo:selected {{ "
        f"background-color: {sy('Hilight')}; color: {sy('HilightText')}; }}",
        f".prompt-dialog .user-icon, .prompt-dialog .user-icon.user-avatar {{ border: 1px solid {sy('ButtonShadow')}; "
        "border-radius: 0; box-shadow: none; }",
        *lock_css(text, sy('ButtonShadow'), sy('WindowText'), inner),
        f"{kinds('')} {{ {button('normal')} background-color: transparent; box-shadow: none; border-radius: 0; "
        f"color: {text}; text-shadow: none; font-weight: normal; padding: 0 4px; height: {BUTTON_HEIGHT}px; min-width: {BUTTON_WIDTH - 8}px; }}",
        f"{kinds(':hover')} {{ {button('normal')} background-color: transparent; color: {text}; }}",
        f"{kinds(':focus')}, {kinds(':focus:hover')}, {b}:default {{ {button('default')} background-color: transparent; box-shadow: none; color: {text}; }}",
        # pressed: flat (WindowFrame and ButtonShadow rings), the label 1px down and right
        f"{kinds(':active')}, {kinds(':checked')}, {kinds(':hover:active')}, {kinds(':focus:active')} {{ {button('pressed')} background-color: transparent; "
        f"color: {text}; padding: 1px 3px 0 5px; }}",
        f"{kinds(':insensitive')} {{ {button('normal')} background-color: transparent; {emboss} }}",
        # Cinnamon's greys on the dialogs
        f"{d} .dialog-list .dialog-list-box .dialog-list-item .dialog-list-item-description {{ color: {sy(MENU_GRAY)}; }}",
    ]


def popups_css(sch):
    """Cinnamon's other popups as Luna's (gen_cinnamon there) in Classic's parts: applet and
    context menus as XP's menus (EDGE_RAISED round Menu, items Hilight with HilightText, etched
    separators, greyed text MENU_GRAY), check boxes and radio buttons gen_checks'; tooltips in
    InfoWindow and InfoText with a WindowFrame line (gen_tooltips); notifications, the OSDs and the
    resize popup as XP's balloon tips in those colours, the calendar on one with its tail; sliders
    on the trackbar's sunken channel (the fill Hilight, the handle SLIDER_COLOUR); a level and the
    player's position as the progress bar (Hilight in its thin sunken edge); the player's buttons
    flat toolbar buttons."""
    sy = sch.hex
    text, menu, hil, hil_text = sy("MenuText"), sy("Menu"), sy("Hilight"), sy("HilightText")
    shadow, gray, gray_menu = sy("ButtonShadow"), sy("GrayText"), sy(MENU_GRAY)
    info_bk, info_text, info_line = sy("InfoWindow"), sy("InfoText"), sy("WindowFrame")
    edge_ = f'border-image: url("menu-edge.svg") {st_slices(3, 3, 3, 3)};'
    item = ".popup-menu-item"
    level = f'border-image: url("level-track.svg") {st_slices(LEVEL_H // 2, LEVEL_IN, LEVEL_H // 2, LEVEL_IN)};'
    checks = []
    for cls, kind in ((".check-box", "check"), (".check-box-2", "check"), (".radiobutton", "radio")):
        checks += [f'{cls} StBin {{ width: {BOX}px; height: {BOX}px; background-image: url("popup-{kind}-off.svg"); }}',
                   f'{cls}:checked StBin, {cls}:focus:checked StBin, {cls}:hover:checked StBin {{ background-image: url("popup-{kind}-on.svg"); }}']
    balloon = (f"background-color: {info_bk}; color: {info_text}; border: 1px solid {info_line}; border-radius: {BALLOON_RADIUS}px; "
               f"box-shadow: {SHADOW}; border-image: none;")
    play = lambda size, state: f'background-image: url("player-{size}-{state}.svg");'  # noqa: E731
    return [
        "",
        "/* applet and context menus: XP's menus, items highlighted in Hilight */",
        f".popup-menu-content, .popup-combo-menu {{ background-color: transparent; border: 0; border-radius: 0; box-shadow: none; "
        f"padding: {DIALOG_SIDE + 2}px; color: {text}; {edge_} }}",
        f".menu {{ color: {text}; padding: 0; }}",
        f".popup-menu-boxpointer, .popup-combo-menu-boxpointer {{ -arrow-border-radius: 0; -arrow-background-color: {menu}; "
        f"-arrow-border-color: {shadow}; -arrow-base: 0; -arrow-rise: 0; -boxpointer-gap: 0; }}",
        f"{item}, .popup-combobox-item, .popup-sub-menu {item} {{ padding: 3px {MENU_ITEM_PAD}px; margin: 0; border-radius: 0; "
        f"spacing: 6px; color: {text}; background-color: transparent; transition-duration: 0; }}",
        f"{item}:active, .popup-combobox-item:active, .popup-sub-menu {item}:active {{ background-color: {hil}; color: {hil_text}; }}",
        f"{item}:active StLabel, {item}:active StIcon {{ color: {hil_text}; }}",
        f"{item}:insensitive, {item}:insensitive StLabel {{ color: {gray_menu}; background: none; }}",
        ".popup-sub-menu { border: 0; border-radius: 0; margin: 0; background-color: transparent; }",
        f".popup-sub-menu {item}:first-child, .popup-sub-menu {item}:last-child, .popup-sub-menu {item}:only-child {{ border-radius: 0; }}",
        f".popup-sub-menu {item} {{ padding-left: 18px; }}",
        # etched (a 2-row picture: Cinnamon's own line drawn clear), 3px above and 4px below as gen_menus'
        f".popup-separator-menu-item {{ -gradient-height: 0; -gradient-start: transparent; -gradient-end: transparent; "
        f'-margin-horizontal: 0; height: 2px; margin: 3px 1px 4px 1px; border-image: url("menu-separator.svg") 0; }}',
        f".popup-device-menu-item, .popup-device-menu-item:insensitive, .popup-device-menu-item .popup-inactive-menu-item {{ color: {text}; }}",
        # sliders: the channel as the background picture across the slider, Cinnamon's fill in its inner rows
        f".popup-slider-menu-item, .slider {{ height: {SLIDER_H}px; -slider-height: {SLIDER_FILL}px; -slider-border-width: 0; "
        f"-slider-background-color: transparent; -slider-active-background-color: {hil}; "
        f"-slider-border-color: transparent; -slider-active-border-color: transparent; "
        f"-slider-handle-radius: {SLIDER_HANDLE}px; color: {sy(SLIDER_COLOUR)}; background-color: transparent; "
        f'border-image: url("slider-track.svg") {st_slices(SLIDER_H // 2, 3, SLIDER_H // 2, 3)}; }}',
        f'.toggle-switch {{ width: {BOX}px; height: {BOX}px; background-image: url("popup-check-off.svg"); }}',
        '.toggle-switch:checked { background-image: url("popup-check-on.svg"); }',
    ] + checks + [
        # the calendar as XP's month calendar (gen_labels' colours) in an applet menu
        f".calendar, .calendar-main-box, .calendar-events-main-box, .calendar-month-label, .calendar-today-day-label, "
        f".calendar-today-date-label, .calendar-events-date-label, .calendar-events-no-events-label, .calendar-event-summary {{ color: {text}; }}",
        f".calendar-day-base {{ border-radius: 0; color: {sy('WindowText')}; }}",
        f".calendar-work-day, .calendar-nonwork-day {{ color: {sy('WindowText')}; }}",
        f".calendar-other-month-day {{ color: {gray}; }}",
        f".calendar-day-heading {{ color: {sy('ActiveTitle')}; }}",
        ".calendar-day-base:hover, .calendar-today:hover { background-color: transparent; }",
        f".calendar-today, .calendar-today:hover, .calendar-not-today:selected {{ background-color: {sy('ActiveTitle')}; "
        f"color: {sy('TitleText')}; box-shadow: none; border-radius: {CALENDAR_DAY_RADIUS}px; }}",
        # its month and year arrows: scroll bar arrow buttons (Classic has no hover)
        *(f'.calendar-change-month-{cls}{p} {{ width: {sch.need_metrics("scroll bars").scroll_width}px; '
          f'height: {sch.need_metrics("scroll bars").scroll_width}px; margin: 0 2px; color: transparent; '
          f'background-image: url("calendar-{side}-{state}.svg"); }}'
          for cls, side in (("back", "left"), ("forward", "right"))
          for state, p in (("normal", ""), ("normal", ":hover"), ("pressed", ":active"), ("pressed", ":hover:active"))),
        *(f'.calendar-change-month-{cls}:rtl{p} {{ background-image: url("calendar-{side}-{state}.svg"); }}'
          for cls, side in (("back", "right"), ("forward", "left"))
          for state, p in (("normal", ""), ("normal", ":hover"), ("pressed", ":active"), ("pressed", ":hover:active"))),
        f".calendar-today-home-button, .calendar-today-home-button-enabled, .calendar-event-button, "
        f".calendar-events-no-events-button {{ border-radius: 0; color: {text}; }}",
        f".calendar-today-home-button:hover, .calendar-today-home-button-enabled:hover, .calendar-event-button:hover, "
        f".calendar-events-no-events-button:hover {{ background-color: {hil}; color: {hil_text}; border-color: {hil}; }}",
        f".calendar-events-main-box {{ border-color: {shadow}; }}",
        f".calendar-events-no-events-icon {{ color: {gray}; }}",
        f".calendar-event-time-present, .calendar-event-time-future {{ color: {text}; }}",
        f".calendar-event-time-present:all-day, .calendar-event-countdown:soon, .calendar-event-countdown:imminent {{ color: {sy('ActiveTitle')}; }}",
        ".calendar-event-countdown:imminent { font-weight: bold; }",
        # Cinnamon's other greyed text (its greys are for dark menus)
        f".device-box .device-labels .status-label, .calendar-event-time-past, .calendar-event-countdown, "
        f".calendar-events-no-events-button, .workspace-button, .notification-icon-button:insensitive, .notification-button:insensitive, "
        f".sound-player StButton:insensitive, .popup-inactive-menu-item, .popup-subtitle-menu-item {{ color: {gray_menu}; }}",
        # the sound applet's player: flat toolbar buttons on ButtonFace
        f".sound-player StButton, .sound-player StButton:small, .sound-player StButton:focus, .sound-player StButton:focus:small {{ "
        f"border-radius: 0; background-color: transparent; box-shadow: none; color: {sy('ButtonText')}; }}",
        *(f".sound-player StButton{sm}{p} {{ background-color: transparent; box-shadow: none; color: {sy('ButtonText')}; {play(size, state)} }}"
          for size, sm in zip(PLAYER_BUTTONS, ("", ":small"))
          for state, p in (("hot", ":hover"), ("pressed", ":active"), ("checked", ":checked"), ("pressed", ":hover:active"))),
        f".sound-player StButton:insensitive, .sound-player StButton:insensitive:small {{ background-color: transparent; color: {gray_menu}; }}",
        f".sound-player-overlay {{ background-color: {sy('ButtonFace')}; color: {sy('ButtonText')}; }}",
        f".sound-player-overlay StIcon, .sound-player-overlay StLabel {{ color: {sy('ButtonText')}; }}",
        ".sound-player-generic-coverart { background-color: transparent; }",
        f".sound-player .slider {{ height: {LEVEL_H - 2 * LEVEL_IN}px; padding: {LEVEL_IN}px; background-color: transparent; {level} "
        f"-slider-height: {LEVEL_H - 2 * LEVEL_IN}px; -slider-border-width: 0; -slider-handle-radius: 0; "
        f"-slider-active-background-color: {hil}; -slider-background-color: {sy('ButtonFace')}; "
        f"-slider-border-color: transparent; -slider-active-border-color: transparent; }}",
        *(f".audio-device-selection-dialog .audio-selection-box .audio-selection-device{p} {{ border-radius: 0; box-shadow: none; "
          f"background-color: {bg}; color: {fg}; }}"
          for p, bg, fg in (("", "transparent", sy("ButtonText")), (":focus", "transparent", sy("ButtonText")),
                            (":insensitive", "transparent", gray_menu), (":hover", hil, hil_text), (":active", hil, hil_text),
                            (":selected", hil, hil_text), (":checked", hil, hil_text))),
        ".audio-device-selection-dialog .audio-selection-device StIcon { color: inherit; }",
        "/* tooltips (gen_tooltips' colours), notifications as XP's balloon tips */",
        f"#Tooltip {{ background-color: {info_bk}; color: {info_text}; border: 1px solid {info_line}; border-radius: 0; "
        f"padding: 1px 2px; box-shadow: {SHADOW}; font-weight: normal; text-align: left; }}",
        f"#notification {{ {balloon} padding: {' '.join(f'{v}px' for v in BALLOON_PAD)}; spacing-rows: 6px; spacing-columns: 6px; }}",
        f'#notification StButton {{ width: {BALLOON_CLOSE}px; height: {BALLOON_CLOSE}px; padding: 0; background-image: url("balloon-close-normal.svg"); }}',
        '#notification StButton:active { background-image: url("balloon-close-pressed.svg"); }',
        "#notification StButton StIcon { color: transparent; }",
        f"#notification StLabel, #notification.multi-line-notification {{ color: {info_text}; }}",
        f"#notification .notification-button, #notification .notification-icon-button {{ color: {info_text}; }}",
        "/* OSDs: balloons; the level as the progress bar */",
        f".media-keys-osd, .resize-popup, .workspace-switch-osd {{ {balloon} padding: {OSD_PAD[0]}px {OSD_PAD[1]}px; }}",
        f".media-keys-osd StIcon {{ color: {info_text}; }}",
        f".media-keys-osd .level {{ height: {LEVEL_H - 2 * LEVEL_IN}px; padding: {LEVEL_IN}px; {level} "
        f"-barlevel-height: {LEVEL_H - 2 * LEVEL_IN}px; -barlevel-background-color: transparent; "
        f"-barlevel-active-background-color: {hil}; -barlevel-amplify-color: {hil}; -barlevel-border-width: 0; }}",
        f".media-keys-osd .level-bar {{ border-radius: 0; background-color: {hil}; }}",
        f".workspace-switch-osd-indicator {{ background-color: {shadow}; border-radius: 0; }}",
        f".workspace-switch-osd-indicator:active {{ background-color: {hil}; }}",
    ]


def switcher_css(sch):
    """The Alt-Tab switcher (its icon list, the thumbnail list, the 3D styles' title) as the applet
    menus: XP's raised edge round ButtonFace; the selected item outlined in Hilight; titles bold."""
    sy = sch.hex
    sl = ".switcher-list"
    return [
        "",
        "/* the Alt-Tab switcher: as the applet menus */",
        f'{sl} {{ border: 0; border-radius: 0; box-shadow: none; background-color: transparent; padding: {SWITCHER_PAD}px; '
        f'color: {sy("ButtonText")}; border-image: url("switcher-edge.svg") {st_slices(3, 3, 3, 3)}; }}',
        f"{sl} .switcher-list-item-container {{ spacing: {DIALOG_PAD}px; }}",
        f"{sl} .item-box {{ padding: {DIALOG_PAD - 2}px; border: 2px solid transparent; border-radius: 0; background-color: transparent; color: {sy('ButtonText')}; }}",
        f"{sl} .item-box:outlined, {sl} .item-box:selected {{ border-color: {sy('Hilight')}; background-color: transparent; }}",
        f"{sl} .item-box StLabel {{ color: {sy('ButtonText')}; font-weight: bold; }}",
        f".switcher-arrow {{ color: {sy('ButtonText')}; }}",
        # no scroll fades (Cinnamon's 60px, when more windows than fit scroll the list): XP's lists don't
        # fade, and they lay over the raised edge, which they are allocated across
        ".thumbnail-scroll-gradient-left, .thumbnail-scroll-gradient-right { width: 0; background-gradient-direction: none; }",
    ]


def menu_css(sch):
    """The start menu: Cinnamon's Menu applet in the layout of Luna's (a header and a log-off bar
    across the menu, the sidebar between them, the right box beside it), in the colours XP's start
    menu has under Windows Classic (measured, but the header): Menu in a raised edge, the header
    ActiveTitle with TitleText, the log-off bar below an etched line, the programs list (the
    sidebar) and the places (the right box) split by an etched line; items highlighted in Hilight."""
    sy = sch.hex
    hi, hi_text = sy("Hilight"), sy("HilightText")
    title = sy("TitleText")
    m = ".appmenu-background"
    e = MENU_EDGE
    system_pad = (MENU_LOGOFF_H - 24) // 2
    sw = sch.need_metrics("scroll bars").scroll_width
    if sch.color("Scrollbar") == sch.color("ButtonFace"):
        track = 'background-image: url("scroll-track.svg"); background-position: 0 0; background-color: transparent;'
    else:
        track = f"background-image: none; background-color: {sy('Scrollbar')};"
    return [
        "/* the start menu, flush with the screen edge and the taskbar: no room for a shadow */",
        f"{m}, {m}.menu-bottom {{ padding: 0; }}",
        f"{m} .popup-menu-content {{ background-color: transparent; border: 0; border-image: none; border-radius: 0; padding: 0; box-shadow: none; }}",
        f'{m} .appmenu-main-box {{ spacing: 0; padding: 0 {e}px; border-image: url("menu-frame.svg") {st_slices(MENU_HEAD_H, e + 2, MENU_LOGOFF_H, e + 2)}; }}',
        f'{m} .appmenu-sidebar {{ border-image: url("menu-sidebar.svg") {st_slices(MENU_HEAD_H, 3, MENU_LOGOFF_H, 1)}; '
        f"background-color: transparent; border-radius: 0; border-width: 0; padding: 0 0 {system_pad}px 0; }}",
        f"{m} .appmenu-sidebar-user-box {{ height: {MENU_USER_BLOCK}px; "
        f"padding: {(MENU_HEAD_H - MENU_USER_BLOCK) // 2}px 0 {MENU_HEAD_H - MENU_USER_BLOCK - (MENU_HEAD_H - MENU_USER_BLOCK) // 2}px 0; }}",
        # the user's picture (XP's Classic start menu has none; the user's choice): MENU_AVATAR in a 1px
        # ButtonHilight frame, square, on Window when there is no picture (Cinnamon's placeholder icon in
        # ButtonShadow); Cinnamon sets a picture as an inline background, which St clips inside the border.
        # The name below it: TitleText, bold italic and large (XP's; Cinnamon centres it in the sidebar)
        f"{m} .user-icon, {m} .user-icon.user-avatar {{ icon-size: {MENU_AVATAR}px; border: 1px solid {sy('ButtonHilight')}; "
        f"border-radius: 0; padding: 0; background-color: {sy('Window')}; box-shadow: none; }}",
        f"{m} .user-icon StIcon, {m} .user-icon StIcon.highlighted {{ border: 0; border-radius: 0; padding: 0; color: {sy('ButtonShadow')}; }}",
        f"{m} .user-widget, {m} .user-widget.vertical {{ spacing: 6px; }}",
        f"{m} .user-widget-label {{ color: {title}; text-shadow: none; font-weight: bold; font-style: italic; font-size: 1.4em; }}",
        f"{m} .popup-separator-menu-item {{ margin: 3px 1px 4px 1px; }}",
        f"{m} .appmenu-sidebar-button {{ color: {sy('MenuText')}; border-radius: 0; }}",
        f"{m} .appmenu-sidebar-button:hover {{ background-color: {hi}; color: {hi_text}; }}",
        f"{m} .appmenu-system-box {{ spacing: 6px; }}",
        f"{m} .appmenu-sidebar .appmenu-system-box {{ padding-top: {system_pad}px; }}",
        # the system buttons: Cinnamon's icons in MenuText on the log-off bar's Menu, hovered a flat
        # Hilight block with HilightText (measured)
        *(f"{m} {s}, {m} .appmenu-sidebar {s}, {m} {s}:hover, {m} .appmenu-sidebar {s}:hover {{ background-color: transparent; "
          f"border: 0; border-radius: 0; padding: 4px; color: {sy('MenuText')}; }}"
          for s in (".appmenu-system-button", ".appmenu-system-button-lock", ".appmenu-system-button-logout", ".appmenu-system-button-shutdown")),
        *(f"{m} {s}:hover, {m} .appmenu-sidebar {s}:hover, {m} {s}:hover StIcon {{ background-color: {hi}; color: {hi_text}; }}"
          for s in (".appmenu-system-button", ".appmenu-system-button-lock", ".appmenu-system-button-logout", ".appmenu-system-button-shutdown")),
        f"{m} .appmenu-system-button StIcon {{ color: {sy('MenuText')}; }}",
        f"{m} .appmenu-right-box {{ color: {sy('MenuText')}; padding: {MENU_HEAD_H + 6}px 6px {(MENU_LOGOFF_H - MENU_SEARCH_H) // 2}px 6px; }}",
        f"{m} .appmenu-categories-applications-box {{ spacing: 6px; "
        f"margin-bottom: {MENU_LOGOFF_H + 6 - (MENU_LOGOFF_H - MENU_SEARCH_H) // 2}px; }}",
        f"{m} .appmenu-categories-applications-box:top {{ margin-bottom: 0; }}",
        f"{m} .appmenu-category-button, {m} .appmenu-category-button-selected, {m} .appmenu-category-button-greyed, "
        f"{m} .appmenu-application-button, {m} .appmenu-application-button-selected {{ border-radius: 0; color: {sy('MenuText')}; }}",
        f"{m} .appmenu-category-button:hover, {m} .appmenu-category-button-selected, {m} .appmenu-application-button-selected "
        f"{{ background-color: {hi}; color: {hi_text}; }}",
        f"{m} .appmenu-right-box .appmenu-category-button, {m} .appmenu-right-box .appmenu-category-button-selected, "
        f"{m} .appmenu-right-box .appmenu-category-button-greyed {{ font-weight: bold; }}",
        f"{m} .appmenu-category-button-greyed {{ color: {sy(MENU_GRAY)}; }}",
        f"{m} .appmenu-application-button-description {{ color: {sy(MENU_GRAY)}; }}",
        f"{m} .appmenu-application-button-selected .appmenu-application-button-description {{ color: {hi_text}; }}",
        f"{m} #appmenu-search-entry, {m} #appmenu-search-entry:focus {{ background-color: transparent; color: {sy('WindowText')}; "
        f'border: 0; border-radius: 0; box-shadow: none; border-image: url("field.svg") {st_slices(3, 3, 3, 3)}; '
        f"selection-background-color: {hi}; selected-color: {hi_text}; caret-color: {sy('WindowText')}; }}",
        f"{m} #appmenu-search-entry StLabel.hint-text {{ color: {sy('GrayText')}; }}",
        f"{m} .appmenu-search-entry-icon {{ color: {sy('WindowText')}; }}",
        # XP's scroll bar (gen_scrollbars): the track, and the thumb EDGE_RAISED
        f"{m} StScrollBar {{ min-width: {sw}px; width: {sw}px; }}",
        f"{m} StScrollBar StBin#trough {{ border-radius: 0; border-image: none; {track} }}",
        f"{m} StScrollView.vfade {{ -st-vfade-offset: 0; }}",
    ] + [f'{m} StScrollBar StButton#vhandle{st} {{ background-color: transparent; background-image: none; border: 0; border-radius: 0; '
         f'min-height: {SCROLL_MIN}px; border-image: url("scroll-thumb.svg") {st_slices(3, 3, 3, 3)}; }}'
         for st in ("", ":hover", ":active")] + [""]


def main():
    args, sch = scheme.from_argv(sys.argv[1:])
    out = Path(args[0])
    out.mkdir(parents=True, exist_ok=True)
    images(sch, out)
    thumbnail(sch).save(out / "thumbnail.png")
    if not Path(LOGO_SVG).exists():
        print(f"gen_cinnamon: no {LOGO_SVG} (Cinnamon not installed): the thumbnail has no logo", file=sys.stderr)
    (out / "cinnamon.css").write_text(css(sch))


if __name__ == "__main__":
    main()
