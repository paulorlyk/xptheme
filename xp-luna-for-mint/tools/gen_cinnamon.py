#!/usr/bin/env python3
"""Generate the XP Luna Cinnamon desktop theme (cinnamon/cinnamon.css and its images).

usage: gen_cinnamon.py <out-dir> --msstyles PATH

Cinnamon's shell is drawn by St, not GTK: one background image per actor, no hard-stop
gradients, and a background image is drawn once (background-repeat doesn't tile). So every
part is one bitmap from luna.msstyles, drawn at the size XP draws it, measured on a real XP's
taskbar (1x), and written as an SVG of pixels (pixel_svg) so St draws it crisp at 2x/3x:
  - the panel: TaskBar.BackgroundBottom, 30px. Its columns are all alike, so stretching it
    across the panel is lossless. St ignores background-size and background-repeat (a
    background image is drawn once, centred), so it is a border image with no slices, which
    St stretches over the whole actor;
  - the menu button: Start::Button states 1-3 (normal, hot, pressed: the menu open), logo only:
    the Cinnamon logo (the menu applet's own cinnamon-symbolic icon, white) takes the flag's
    place, 18px, 8px in, and no "start". XP sizes the button to its content plus ContentMargins'
    24px, so 50px wide, its sizing margins (6, 52) squeezed. XP draws it 32px tall and the screen
    cuts off its bottom 2 rows;
  - Quick Launch (the panel launchers applet): TaskBar::Toolbar.Button, 23 wide, adjacent, QUICK_GAP
    after the start button and before the window buttons, the 16px icon 3px in; hovered state 2
    (its normal state is transparent), stretched to the panel's height at its sizing margins.
    Pressed (3) can't be shown: St never marks a launcher :active;
  - window list buttons: TaskBand::Toolbar.Button, 160x30 side by side after Quick Launch
    (QUICK_GAP); normal 1, hot 2, the focused window 3 (XP draws its active button as pressed;
    5 is the same picture), hot and focused 6; a window asking for attention TaskBand.FlashButton.
    Drawn as a border image (St scales it to the button), so at 160px it is exact; a crowded
    list's narrower buttons get it scaled down whole. The window list makes a button its
    button-width setting plus the CSS padding: its default 150 and the 10px before the icon
    are XP's 160. The icon is TASK_ICON_X - TASK_SHIFT in, the title after it; pressed, both move
    1px right and down, as XP's; a title too long is cut TASK_TEXT_RIGHT - TASK_SHIFT before the edge;
  - the right zone: TrayNotifyHoriz::TrayNotify.Background. St only nine-slices a border image
    over real CSS borders (without them it scales the whole image to the actor, and Cinnamon's
    panel doesn't leave room for borders), so the tray is drawn by XP's rules at TRAY_IMAGE_W
    and pinned to the zone's left edge as a background, which St draws at its own size and
    clips. Its left edge and middle are XP's; its last 10 columns (XP's right sizing margin,
    a slight darkening) fall past the screen edge. Icons start TRAY_ICONS_X in. The clock keeps the panel's
    font, in TrayNotify::Clock's colour; every applet there, tray icons too, is padded APPLET_PAD.
Everything else is Cinnamon's own default theme, imported first. thumbnail.png is the Themes
chooser's picture (thumbnail()).

The settings a theme can't make (README): panel height 30px; 16px colour icons in the left and
right zones; the menu applet's custom icon (cinnamon-symbolic, 18px) and no label; the window
list applet instead of the grouped one.
"""
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I omits the script dir
sys.path.insert(1, str(Path(__file__).resolve().parents[2] / "shared/tools"))
import msstyles  # noqa: E402
from gen_tooltips import INFO_BK, INFO_TEXT  # noqa: E402
from xpcommon import SHADOW  # noqa: E402
from stcss import (BALLOON_PAD, BALLOON_RADIUS,  # noqa: E402,F401
                   DEFAULT_CSS, LOGO_SVG, pixel_svg, st_slices, svg_mask)
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

PANEL_H = 30            # XP's taskbar
START_ICON_X, START_ICON = 8, 18  # the logo in the flag's place
# logo only: XP sizes the button to its content (ContentMargins: 24px after it), squeezing the sizing margins
START_W, START_DRAWN_H = START_ICON_X + START_ICON + 24, 32   # 50; XP draws it 32px tall, cut off at the screen edge
START_GAP = 5           # between the start button and the first window button
QUICK_W = 23            # a Quick Launch button (TaskBar::Toolbar.Button), full height, side by side
QUICK_ICON_X = 3        # its 16px icon, 7px down (centred)
QUICK_GAP = (7, 6)      # start button to the first, the last to the first window button (XP's)
MENU_PANE_W = 160       # the start menu pictures' width (St stretches their middles)
MENU_USER_H, MENU_LOGOFF_H = 64, 40   # StartPanel.UserPane's and .Logoff's DefaultPaneSize heights
MENU_HEAD_H = 100       # the header across the menu: the user box (64px picture, name) and the orange line
MENU_AVATAR = 52        # StartPanel.UserPicture's tile: XP's 48px user picture and 2px of tile round it
MENU_USER_BLOCK = 76    # the user widget: the 52px picture, Cinnamon's 6px spacing, the name (18px in its default font)
MENU_RIGHT_EDGE = 4     # StartPanel.PlacesList's right edge columns
MENU_SEARCH_H = 36      # the search row (Cinnamon's entry), centred on the log-off bar; the system
                        # buttons "alongside the search bar" end it on the right, as XP's Log Off and Turn Off
DIALOG_W = 400          # Cinnamon's modal dialogs, at one fixed width (Cinnamon's are in em): two buttons XP's 75px
DIALOG_SIDE = 3         # a dialog's inset from its edge: the 2px raised edge (menu-edge.svg) and 1px of face
DIALOG_MID = 64         # the end-session picture's middle rows (all alike, so St stretches them exactly)
DIALOG_PAD = 6          # the content's inset: the title here, everything else twice this (XP's ~7 DLU)
# the log-out / restart / shut-down dialog, in the style of XP's "Turn off computer" (msgina's, not in
# luna.msstyles; its look rebuilt from luna.msstyles colours): a dark header with the title and the
# logo where XP has its flag, a light line, the task pane's gradient, a dark footer with the buttons
END_HEAD, END_LINE, END_FOOT = 43, 2, 42
END_BUTTON_H = 30       # the end-session dialog's buttons: the tiles drawn this tall (XP's nine-grid stretch)
END_TILE_SLICE = 6      # the button tiles' rounded ends, kept as they are (the middle stretched)
END_BODY = 110          # the body's least height (XP's, which holds its big icon buttons)
END_LOGO = 30           # the Cinnamon logo, white, END_LOGO_RIGHT from the right edge, centred in the header
END_LOGO_RIGHT = 8
END_TITLE = (11, 11)    # the title's text: x, y in the header
INFO_PAD = (15, 12)     # an info message's text inside its frame: top/bottom, sides
INFO_H = 48             # an info message's least height (one line in Cinnamon's 1.2em bold)
SCROLL_W, SCROLL_PIC = 17, 40   # XP's scroll bar width (SysMetrics ScrollbarWidth); its pictures' height
SCROLL_MIN = 17         # the thumb's least height
PLAYER_BUTTONS = (18, 16)   # the sound applet's player buttons (Cinnamon's sizes: controls, :small)
LEVEL_H, LEVEL_IN = 13, 3   # the OSD level: XP's progress bar height; its track's edge (the fill inside it)
EDGE_PIC = 8            # applet menus' and the switcher's raised edge (XP's tray popups'): its picture
SLIDER_H, SLIDER_TRACK, SLIDER_HANDLE, SLIDER_PIC = 22, 6, 7, 64   # XP's trackbar: its thumb's height, the
                        # track's (XP's 4, made taller: uxtheme stretches its middle); Cinnamon's handle radius (bigger than
                        # XP's 11px thumb); the track picture's width (22, not XP's 21: the fill, SLIDER_FILL
                        # rows centred, then lies on the track's inner rows, whole)
SLIDER_FILL = 4         # the fill's height: the track's inner rows
SLIDER_COLOUR = "Highlight"   # the handle's system colour (the fill is the thumb's green accent)
MENU_GRAY = "ActiveCaption"   # greyed text in applet menus: the title bar's blue (the user's choice; the GTK theme's is GrayText)
BALLOON_CLOSE = 14      # ToolTip.Close
CALENDAR_DAY_RADIUS = 4   # the calendar's today box
CHECK_SIZE = 13         # XP's check box and radio button
MENU_ITEM_PAD = 6       # a popup menu item's sides; its separators are inset by it too (a separator is drawn
                        # inside an item like any other, which CSS can't tell from a disabled one)
OSD_PAD = (12, 18)      # an OSD's contents inside its frame: top/bottom, sides
SWITCHER_PAD = 19       # the Alt-Tab switcher's items inside its frame: the 3px frame and the 16px Cinnamon 6.6's
                        # items can overflow by (a list sized for 64px icons holding 96px ones), as Ambiance-Luna's 20px
PASSWORD_W = 260        # the password field's width (St's: inside its padding)
DIALOG_BUTTON = (75, 23)   # XP's dialog push button
DIALOG_BUTTON_WIDE = 100   # the password dialog's two buttons ("Authenticate")
AUDIO_BUTTON_W = 120    # the audio device chooser's two buttons ("Sound Settings")
DIALOG_BUTTON_GAP = 12  # Cinnamon's button spacing (its JS)
MENU_SYSTEM_ICON = 24   # StartPanel.LogOffButtons' icons, which Cinnamon's 16px icons + 4px padding match
SYSTEM_GLYPH = (5, 19)  # the Turn Off icon's glyph rows/columns
MENU_SYSTEM_PAD = 6     # the system box's tile beside a top search bar reaches this far past its buttons
MENU_SYSTEM_W = 84 + 2 * MENU_SYSTEM_PAD   # the system box: Cinnamon's three 24px buttons, 6px apart
MENU_HEAD_W = 1024      # the bars' picture's width: wider than any menu, so St only shrinks its middle
MENU_STRETCH = 1024     # rows in the start menu pictures' stretched middles (taller than any menu)
TASK_W = 160            # a window button: the window list's default button-width 150 + 10px padding
TASK_ICON_X = 10        # its icon, 16px, vertically centred
TASK_TEXT_GAP = 3       # icon to title (the title's first pixel 30px in)
PROGRESS_ALPHA = 0.5    # a window's progress (Cinnamon's overlay on its button): Chunk's green, this opaque, inside the edge
TASK_TEXT_RIGHT = 8     # a cut title ends this far before the edge: the button's ContentMargins (4)
                        # + the toolbar's padding (4); a real XP's "Untitled - Not..." ends 12px in
TASK_SHIFT = 0          # the icon this much left of XP's place and a cut title's "..." this much right (0: XP's,
                        # measured, the user's choice)
TRAY_ICONS_X = 14       # where the first applet's box starts in the tray picture: 5px inside
                        # TrayNotify.Background's content margin (19), for Cinnamon's wider applets
APPLET_PAD = (1, 4)     # each right-zone applet's padding (tray icons, the clock): top, sides
TRAY_IMAGE_W = 2048     # the tray picture's width: wider than any right zone
THUMB_W, THUMB_H = 250, 60      # the Themes chooser shows it 125px wide: exactly half size
THUMB_TASK_W = 62               # its one window button (XP's own rules stretch it); the tray gets the rest


def system_tiles(th):
    """The menu's system buttons as XP's log-off bar icons (StartPanel.LogOffButtons: Undock, Log Off,
    Turn Off, 24px each): the key for log-out, the power button for shut-down. XP has no lock; its
    tile is the Turn Off one with the glyph filled across from its sides and each pixel replaced by
    the Start button's green nearest in brightness, with Cinnamon's white lock icon on it."""
    src = th._source("startpanel", "logoffbuttons", None, 1).convert("RGBA")
    n = MENU_SYSTEM_ICON
    logout, shutdown = src.crop((n, 0, 2 * n, n)), src.crop((2 * n, 0, 3 * n, n))
    lum = lambda p: 0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2]
    start = th.draw("start::button", None, 1, (100, START_DRAWN_H)).convert("RGBA")
    greens = sorted({p[:3] for p in (start.getpixel((40, y)) for y in range(START_DRAWN_H)) if p[1] > max(p[0], p[2]) + 40}, key=lum)   # green, not the button's bluish bottom rows
    lock = shutdown.copy()
    g0, g1 = SYSTEM_GLYPH
    for y in range(g0, g1):
        a, b = shutdown.getpixel((g0 - 1, y)), shutdown.getpixel((g1, y))
        for x in range(g0, g1):
            t = (x - g0 + 1) / (g1 - g0 + 1)
            lock.putpixel((x, y), tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(4)))
    red = lock.copy()           # the Turn Off tile without its glyph
    for y in range(1, n - 1):   # inside its white outline
        for x in range(1, n - 1):
            p = lock.getpixel((x, y))
            if p[3]:
                lock.putpixel((x, y), min(greens, key=lambda c: abs(lum(c) - lum(p))) + (p[3],))
    return {"lock": lock, "logout": logout, "shutdown": shutdown, "blank-red": red, "blank-green": lock}


def images(th, out):
    """Write the bitmaps (as pixel_svg); return {name: size}."""
    sizes = {}

    def save(name, img):
        (out / f"{name}.svg").write_text(pixel_svg(img))
        sizes[name] = img.size
    save("taskbar", th.draw("taskbar", "backgroundbottom", 1, (50, PANEL_H)))
    for name, state in (("normal", 1), ("hot", 2), ("pressed", 3)):
        save(f"start-{name}", th.draw("start::button", None, state, (START_W, START_DRAWN_H)).crop((0, 0, START_W, PANEL_H)))
    for name, state in (("normal", 1), ("hot", 2), ("pressed", 3), ("hotpressed", 6)):
        save(f"task-{name}", th.draw("taskband::toolbar", "button", state, (TASK_W, PANEL_H)))
    save("task-flash", th.draw("taskband", "flashbutton", 1, (TASK_W, PANEL_H)))
    # a window's progress (XP has none): the button's face, inside its outer line, tinted in Chunk's
    # green; Cinnamon lays it over the whole button (icon and title too) and clips it at the progress
    face = Image.new("L", (TASK_W + 2, PANEL_H + 2))   # (a clear border, so the picture's edges erode too)
    face.paste(th.draw("taskband::toolbar", "button", 1, (TASK_W, PANEL_H)).getchannel("A").point(lambda a: 255 if a else 0), (1, 1))
    face = face.filter(ImageFilter.MinFilter(3)).crop((1, 1, TASK_W + 1, PANEL_H + 1))
    tint = Image.new("RGBA", (TASK_W, PANEL_H), (0, 0, 0, 0))
    tint.paste(th.color("progress", "chunk", None, "FillColorHint") + (round(255 * PROGRESS_ALPHA),), mask=face)
    save("task-progress", tint)
    save("quick-hot", th.draw("taskbar::toolbar", "button", 2, (QUICK_W, PANEL_H)))
    save("tray", th.draw("traynotifyhoriz::traynotify", "background", 1, (TRAY_IMAGE_W, PANEL_H)))

    # the start menu (StartPanel): the user pane over the orange line that tops XP's two lists, and the
    # sidebar: the places list's colour, its line towards the programs list on the right (Cinnamon's
    # sidebar is on the left), and the log-off bar along its bottom
    # Their stretched middles are MENU_STRETCH rows tall (drawn by XP's rules), so St only ever shrinks
    # them: St stretches a slice smoothly, and a short middle blended into the next slice (a 24px
    # gradient above the log-off bar).
    # The header and the log-off bar span the whole menu (on the main box, behind both columns): the
    # user pane, XP's stretch of it to MENU_HEAD_H - 2, and the orange line; the places list's light
    # blue (behind the right box: XP's places are on the right); the log-off bar. Both bars' middles
    # are one source column, so any slice stretches them as XP does.
    places = th.draw("startpanel", "placeslist", 1, (MENU_PANE_W, 8))
    progs = th.draw("startpanel", "proglist", 1, (MENU_PANE_W, 8))
    # (the light blue only between the bars: the user pane's rounded corners stay clear)
    frame = Image.new("RGBA", (MENU_HEAD_W, MENU_HEAD_H + MENU_STRETCH + MENU_LOGOFF_H))
    frame.paste(places.getpixel((MENU_PANE_W // 2, 4)), (0, MENU_HEAD_H - 2, MENU_HEAD_W, frame.height - MENU_LOGOFF_H))
    frame.alpha_composite(th.draw("startpanel", "userpane", 1, (MENU_HEAD_W, MENU_HEAD_H - 2)))
    frame.alpha_composite(places.crop((0, 1, 1, 3)).resize((MENU_HEAD_W, 2)), (0, MENU_HEAD_H - 2))   # its orange rows
    frame.alpha_composite(th.draw("startpanel", "logoff", 1, (MENU_HEAD_W, MENU_LOGOFF_H)), (0, frame.height - MENU_LOGOFF_H))
    # the edges between the bars: the lists' 1px outer line on the left, the places list's right edge
    # (two pale columns, two blue) on the right, as on XP's menu
    edge = places.getpixel((MENU_PANE_W - 1, 4))
    rows = (MENU_HEAD_H, frame.height - MENU_LOGOFF_H)
    frame.paste(edge, (0, rows[0], 1, rows[1]))
    for i in range(MENU_RIGHT_EDGE):
        x = MENU_HEAD_W - MENU_RIGHT_EDGE + i
        frame.paste(places.getpixel((MENU_PANE_W - MENU_RIGHT_EDGE + i, 4)), (x, rows[0], x + 1, rows[1]))
    save("menu-frame", frame)
    # the sidebar between them: the programs list (white, on the left as on XP): its two left edge
    # columns, and the places list's line towards it on the right
    side = Image.new("RGBA", (MENU_PANE_W, MENU_HEAD_H + MENU_STRETCH + MENU_LOGOFF_H))
    body = (0, MENU_HEAD_H, MENU_PANE_W, MENU_HEAD_H + MENU_STRETCH)
    side.paste(progs.getpixel((MENU_PANE_W // 2, 4)), body)
    for x in range(2):
        side.paste(progs.getpixel((x, 4)), (x, body[1], x + 1, body[3]))
    side.paste(places.getpixel((0, 4)), (MENU_PANE_W - 1,) + body[1:])
    save("menu-sidebar", side)
    # the system buttons alongside the search bar: behind them the log-off bar's own pixels at their
    # place on it (the search row centred on the bar, MENU_SYSTEM_W at the right box's end), so they
    # are invisible on the bar (search at the bottom) and a piece of it under the header (at the top)
    bar = th.draw("startpanel", "logoff", 1, (MENU_HEAD_W, MENU_LOGOFF_H))
    top = (MENU_LOGOFF_H - MENU_SEARCH_H) // 2
    right = MENU_HEAD_W - 6 - MENU_RIGHT_EDGE
    save("menu-system", bar.crop((right - MENU_SYSTEM_W, top, right, top + MENU_SEARCH_H)))
    # the start menu's scroll bar (St's: no arrow buttons): XP's shaft and thumb (normal, hot, pressed),
    # drawn SCROLL_PIC tall to be stretched as border images, and the gripper at its own size
    for name, state in (("normal", 1), ("hot", 2), ("pressed", 3)):
        save(f"scroll-thumb-{name}", th.draw("scrollbar", "thumbbtnvert", state, (SCROLL_W, SCROLL_PIC)))
        # St centres a background image exactly (a half pixel blurs it): one transparent column before
        # the 8x8 gripper makes it 9 wide, which centres whole in the 17px bar, where XP puts it (rounding
        # up). Its height can't be fixed for a thumb of any length: exact when the thumb's is even.
        grip = th._source("scrollbar", "grippervert", None, state)
        padded = Image.new("RGBA", (grip.width + 1, grip.height))
        padded.paste(grip, (1, 0))
        save(f"scroll-grip-{name}", padded)
    save("scroll-track", th.draw("scrollbar", "lowertrackvert", 1, (SCROLL_W, SCROLL_PIC)))
    # sliders: XP's track (TrackBar.Track, SLIDER_TRACK tall) centred in the slider's SLIDER_H, its whole width
    # (Cinnamon's fill starts at the slider's edge, not the handle's first place)
    track = Image.new("RGBA", (SLIDER_PIC, SLIDER_H))
    track.alpha_composite(th.draw("trackbar", "track", 1, (SLIDER_PIC, SLIDER_TRACK)), (0, -(-(SLIDER_H - SLIDER_TRACK) // 2)))
    save("slider-track", track)
    # applet menus: Btnface in XP's 2px raised edge (EDGE_RAISED, as XP's tray popups:
    # Light3d and BtnHighlight top and left, DkShadow3d and BtnShadow bottom and right)
    edge = Image.new("RGBA", (EDGE_PIC, EDGE_PIC), th.color("sysmetrics", key="Btnface") + (255,))
    d = ImageDraw.Draw(edge)
    n = EDGE_PIC - 1
    for i, (tl, br) in enumerate((("Light3d", "DkShadow3d"), ("BtnHighlight", "BtnShadow"))):
        tl, br = th.color("sysmetrics", key=tl) + (255,), th.color("sysmetrics", key=br) + (255,)
        d.line([(i, n - i), (i, i), (n - i, i)], fill=tl)
        d.line([(i, n - i), (n - i, n - i), (n - i, i)], fill=br)
    save("menu-edge", edge)
    # the calendar's month and year arrows: XP's scroll bar arrow buttons (ScrollBar.ArrowBtn, left and right)
    for side, base in (("left", 8), ("right", 12)):
        for state, i in (("normal", 1), ("hot", 2), ("pressed", 3)):
            save(f"calendar-{side}-{state}", th.draw("scrollbar", "arrowbtn", base + i, (SCROLL_W, SCROLL_W)))
    # the sound applet's player buttons: XP's toolbar buttons (Toolbar.Button hot, pressed, checked) at
    # the buttons' sizes (Cinnamon's 18px and small 16px, 6px padding), drawn once at their own size
    for size in PLAYER_BUTTONS:
        for state, i in (("hot", 2), ("pressed", 3), ("checked", 5)):
            save(f"player-{size}-{state}", th.draw("toolbar", "button", i, (size + 12, size + 12)))
    # the OSDs' level: XP's progress bar track (Progress.Bar at its 13px), Cinnamon's fill drawn inside it
    save("level-track", th.draw("progress", "bar", 1, (SLIDER_PIC, LEVEL_H)))
    # the notifications' close button: XP's balloon close box (ToolTip.Close: normal, hot, pressed)
    for name, state in (("normal", 1), ("hot", 2), ("pressed", 3)):
        save(f"balloon-close-{name}", th.draw("tooltip", "close", state, (BALLOON_CLOSE, BALLOON_CLOSE)))
    # check boxes and radio buttons in menus (and switches, which XP hasn't): XP's, at their 13px
    # (over the menus' face with XP's blend: GL's rounding of the radio button's soft edge is a level off)
    face = Image.new("RGBA", (CHECK_SIZE, CHECK_SIZE), th.color("sysmetrics", key="Btnface") + (255,))
    for kind, part in (("check", "checkbox"), ("radio", "radiobutton")):
        for name, state in (("off", 1), ("off-hot", 2), ("on", 5), ("on-hot", 6)):
            save(f"popup-{kind}-{name}", msstyles.over(th.draw("button", part, state, (CHECK_SIZE, CHECK_SIZE)), face))
    # the dialogs (but the end-session one) are menu-edge.svg's raised edge round Btnface: their buttons
    for name, state in (("normal", 1), ("hot", 2), ("pressed", 3), ("disabled", 4), ("default", 5)):
        # over the body (they always are) with XP's blend: GL's rounding is 1-2 levels off in their corners
        blue = Image.new("RGBA", DIALOG_BUTTON, run_colour(th) + (255,))
        save(f"dialog-button-{name}", msstyles.over(th.draw("button", "pushbutton", state, DIALOG_BUTTON), blue))
    # the end-session dialog (see END_HEAD)
    dark, line = end_colours(th)
    left, centre = th.color("explorerbar", None, None, "GradientColor2"), th.color("explorerbar", None, None, "GradientColor1")
    h = END_HEAD + END_LINE + DIALOG_MID + END_FOOT
    end = Image.new("RGBA", (DIALOG_W, h), dark + (255,))
    end.paste(line + (255,), (0, END_HEAD, DIALOG_W, END_HEAD + END_LINE))
    half = (DIALOG_W - 1) / 2
    for x in range(DIALOG_W):   # the task pane's gradient, its light colour in the middle
        t = 1 - abs(x - half) / half
        c = tuple(round(a + (b - a) * t) for a, b in zip(left, centre))
        end.paste(c + (255,), (x, END_HEAD + END_LINE, x + 1, h - END_FOOT))
    logo = svg_mask(LOGO_SVG, END_LOGO)
    if logo is not None:
        end.paste((255, 255, 255, 255), (DIALOG_W - END_LOGO_RIGHT - END_LOGO, (END_HEAD - END_LOGO) // 2), logo)
    save("end-session", end)
    for name, tile in system_tiles(th).items():
        if name.startswith("blank-"):   # the end-session dialog's buttons (see dialog_css)
            name = "end-" + name[6:]
            tile = end_tile(tile)
        else:
            name = "system-" + name
        save(name, tile)
        hot = tile.copy()   # hovered: a quarter white over it, as the other menu buttons
        hot.alpha_composite(Image.new("RGBA", tile.size, (255, 255, 255, 64)))
        hot.putalpha(tile.getchannel("A"))
        save(f"{name}-hot", hot)
        if name.startswith("end-"):   # pressed, as XP's Turn Off dialog: the bevel reversed (the tile
            # upside down, its light edge at the bottom) and a quarter black over it
            down = tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            alpha = down.getchannel("A")
            down.alpha_composite(Image.new("RGBA", tile.size, (0, 0, 0, 64)))
            down.putalpha(alpha)
            save(f"{name}-pressed", down)
    return sizes


def font(bold=False, italic=False, px=None):
    """XP's taskbar font (Tahoma), or what fontconfig substitutes for it; Pillow's own if neither."""
    name = "Tahoma" + (":bold" if bold else "") + (":italic" if italic else "")
    try:
        path = subprocess.run(["fc-match", "-f", "%{file}", name], capture_output=True, text=True, check=True).stdout.strip()
        return ImageFont.truetype(path, px or (13 if bold else 11))
    except (OSError, subprocess.CalledProcessError):
        return ImageFont.load_default()


def thumbnail(th):
    """The Themes chooser picture: XP's desktop colour over its taskbar, at 1x: the start button with
    the Cinnamon logo, a focused window button and the tray with its clock."""
    img = Image.new("RGBA", (THUMB_W, THUMB_H), th.color("sysmetrics", key="Background") + (255,))
    top = THUMB_H - PANEL_H
    img.alpha_composite(th.draw("taskbar", "backgroundbottom", 1, (THUMB_W, PANEL_H)), (0, top))
    img.alpha_composite(th.draw("start::button", None, 1, (START_W, START_DRAWN_H)).crop((0, 0, START_W, PANEL_H)), (0, top))
    white = th.color("start::button", None, None, "TextColor") + (255,)
    logo = svg_mask(LOGO_SVG, START_ICON)
    if logo is not None:
        img.paste(white, (START_ICON_X, top + (PANEL_H - START_ICON) // 2), logo)
    draw = ImageDraw.Draw(img)
    tray_w = THUMB_W - START_W - START_GAP - THUMB_TASK_W
    tx = START_W + START_GAP
    img.alpha_composite(th.draw("taskband::toolbar", "button", 3, (THUMB_TASK_W, PANEL_H)), (tx, top))
    draw.text((tx + TASK_ICON_X + 1, top + PANEL_H // 2 + 1), "XP Luna", fill=(255, 255, 255, 255), font=font(), anchor="lm")
    img.alpha_composite(th.draw("traynotifyhoriz::traynotify", "background", 1, (tray_w, PANEL_H)), (THUMB_W - tray_w, top))
    clock = th.color("traynotify::clock", None, None, "TextColor") + (255,)
    draw.text((THUMB_W - APPLET_PAD[1], top + PANEL_H // 2 + APPLET_PAD[0]), "12:00 PM", fill=clock, font=font(bold=True, px=11), anchor="rm")
    return img


def css(th):
    rgb = lambda c: "rgb(%d, %d, %d)" % tuple(c[:3])  # noqa: E731
    task_l, task_r = msstyles._ints(th.prop("taskband::toolbar", "button", None, "SizingMargins"))[:2]
    ql, qr, qt, qb = msstyles._ints(th.prop("taskbar::toolbar", "button", None, "SizingMargins"))
    quick_m = (qt, qr, qb, ql)
    flash_l, flash_r = msstyles._ints(th.prop("taskband", "flashbutton", None, "SizingMargins"))[:2]
    start_text = rgb(th.color("start::button", None, None, "TextColor"))
    clock = rgb(th.color("traynotify::clock", None, None, "TextColor"))
    fill = rgb(th.color("taskbar", "backgroundbottom", None, "FillColorHint"))
    # St's border-image painter reads the slices in the wrong order (st_theme_node_paint_sliced_border_image
    # passes &left, &right, &top, &bottom to st_border_image_get_borders, which fills top, right, bottom,
    # left; 6.6.9 and master): CSS's top slice is used as the left one and its left as the bottom. With
    # "l r 0 l" the sides are right either way, buggy or fixed; the extra vertical slice (bottom or top)
    # changes nothing at XP's 30px and keeps a lower panel's buttons sharp-edged too. Written "0 r 0 l",
    # the left edge was squeezed with the middle, which blurred a narrowed (crowded) button's edge.
    task = lambda img, l, r: f'border-image: url("{img}.svg") {l} {r} 0 {l};'  # noqa: E731
    menu, wl, gwl = ".menu-cinnamon-org-applet", ".window-list-item-box", ".grouped-window-list-item-box"
    out = [f'@import url("{DEFAULT_CSS}");', "",
           "/* XP Luna for Cinnamon, generated by tools/gen_cinnamon.py from luna.msstyles. */", "",
           "/* the taskbar */",
           f'.panel-bottom {{ background-color: {fill}; border-image: url("taskbar.svg") 0; '
           f"box-shadow: none; font-weight: normal; }}",
           # (no zone spacing: the Quick Launch applet's padding alone sets its gaps, which may be
           # less than START_GAP; the start button then meets the window list directly without it)
           f".panel-bottom .panelLeft {{ padding: 0; spacing: 0; }}",
           "",
           "/* the start button, logo only: the logo is the applet's icon (its label left empty) */",
           f'{menu} {{ background-image: url("start-normal.svg"); background-size: {START_W}px {PANEL_H}px; '
           f"background-position: 0 0; background-color: transparent; width: {START_W - START_ICON_X}px; "
           f"padding: 0 0 0 {START_ICON_X}px; }}",
           f'{menu}:hover {{ background-image: url("start-hot.svg"); background-color: transparent; }}',
           f'{menu}:checked, {menu}:checked:hover {{ background-image: url("start-pressed.svg"); }}',
           f"{menu} .system-status-icon, {menu} .applet-icon {{ color: {start_text}; }}",
           "",
           "/* Quick Launch (the panel launchers): normal is the bare taskbar (state 1 is transparent);",
           "   pressed (state 3) can't be shown: a launcher is an StBin, which St never marks :active */",
           f".panel-launchers-cinnamon-org-applet {{ padding: 0 {QUICK_GAP[1]}px 0 {QUICK_GAP[0]}px; }}",
           ".panel-launchers { spacing: 0; padding: 0; }",
           f".panel-launchers .launcher {{ padding: 0 {QUICK_W - QUICK_ICON_X - 16}px 0 {QUICK_ICON_X}px; transition-duration: 0; }}",
           # (a border image at its sizing margins, so it follows the panel's height as XP stretches it)
           '.panel-launchers .launcher:hover { background-color: transparent; background-image: none; '
           f'border-image: url("quick-hot.svg") {st_slices(*quick_m)}; }}',
           "",
           "/* window list buttons (the titles keep the panel's font, as the clock does) */",
           ".window-list-box { padding: 0; spacing: 0; }",
           f"{wl}, {wl}.bottom {{ {task('task-normal', task_l, task_r)} border-width: 0; background-color: transparent; "
           # (TASK_SHIFT: the icon that much left, the title's start kept, a cut title's "..." that much right;
           # the button keeps its width: the shift moves to its right padding)
           f"color: white; padding: 0 {TASK_SHIFT}px 0 {TASK_ICON_X - TASK_SHIFT}px; spacing: {TASK_TEXT_GAP + TASK_SHIFT}px; }}",
           f"{wl}.bottom StLabel {{ padding-left: 0; padding-right: {TASK_TEXT_RIGHT - 2 * TASK_SHIFT}px; }}",
           # ... but not the notification count's: its label's natural width sizes the round badge,
           # and the padding put the digit left of the circle
           f"{wl}.bottom .grouped-window-list-notifications-badge-label {{ padding: 0; }}",
           f"{wl}:hover {{ {task('task-hot', task_l, task_r)} background-color: transparent; }}",
           # pressed, the icon and title move 1px right and down; padding on the box would widen it
           f"{wl}:focus {{ {task('task-pressed', task_l, task_r)} background-color: transparent; padding-top: 1px; }}",
           f"{wl}:focus > StBin {{ padding-left: 1px; }}",
           f"{wl}:focus:hover {{ {task('task-hotpressed', task_l, task_r)} }}",
           f"{wl}.bottom.window-list-item-demands-attention, {wl}.bottom.window-list-item-demands-attention:hover {{ "
           f"{task('task-flash', flash_l, flash_r)} background-color: transparent; }}",
           "",
           "/* the grouped window list: running apps are buttons, pinned ones only when hovered */",
           f"{gwl}, {gwl}.bottom {{ border-width: 0; background-color: transparent; color: white; }}",
           f"{gwl}:active {{ {task('task-normal', task_l, task_r)} }}",
           f"{gwl}:hover, {gwl}:active:hover {{ {task('task-hot', task_l, task_r)} background-color: transparent; }}",
           f"{gwl}:focus {{ {task('task-pressed', task_l, task_r)} background-color: transparent; }}",
           f"{gwl}:focus:hover {{ {task('task-hotpressed', task_l, task_r)} }}",
           f"{gwl}.bottom.grouped-window-list-item-demands-attention, {gwl}.bottom.grouped-window-list-item-demands-attention:hover {{ {task('task-flash', flash_l, flash_r)} background-color: transparent; }}",
           "",
           "/* a window's progress (Cinnamon's overlay, the whole button clipped at the progress): the face tinted */",
           f"{wl} .progress, {gwl} .progress {{ background-color: transparent; {task('task-progress', task_l, task_r)} }}",
           "",
           "/* the tray and clock */",
           f'.panel-bottom .panelRight, .panel-bottom .panelRight:ltr {{ background-image: url("tray.svg"); '
           f"background-position: 0 0; padding: 0 0 0 {TRAY_ICONS_X}px; }}",
           ".panel-bottom .panelRight .applet-box:hover { background-color: transparent; }",
           # the clock keeps the panel's font; only its colour is XP's
           # every applet there (each tray icon is one too): 2 x 4px between icons, the clock 4px from the edge
           f".panel-bottom .panelRight .applet-box {{ padding: {APPLET_PAD[0]}px {APPLET_PAD[1]}px 0 {APPLET_PAD[1]}px; spacing: 0; }}",   # an icon's label (the battery's 90%) right beside it
           ".panel-bottom .panelRight, .panel-bottom .panelRight:ltr { spacing: 0; }",
           # Cinnamon bug, linuxmint/cinnamon#14184: a crowded panel ellipsizes the layout label
           # (6.6.x and master since 171b8c7). Remove this rule once that is fixed.
           "/* the keyboard layout indicator: keep the panel from squeezing its label to \"...\" */",
           ".panel-status-button .applet-label { min-width: 1.5em; }",
           f".calendar-cinnamon-org-applet .applet-label {{ color: {clock}; }}",
           ""] + popups_css(th) + menu_css(th) + dialog_css(th) + switcher_css(th)
    return "\n".join(out)


def run_colour(th):
    """The dialogs' body: XP's window colour (Btnface)."""
    return th.color("sysmetrics", key="Btnface")[:3]


def dialog_text(th):
    """The dialogs' text: XP's WindowText (black; not in luna.msstyles' [SysMetrics]: Windows' default,
    as gen_labels' TEXT)."""
    return (0, 0, 0)


def end_colours(th):
    """The end-session dialog's dark blue (header, footer) and its line: the luna.msstyles colours
    nearest XP's Turn Off dialog's (msgina's own aren't in it)."""
    return (th.color("taskbar::rebar", "gripper", None, "FillColorHint"),
            th.color("explorerbar", "headerpin", None, "FillColorHint"))


def end_tile(tile):
    """A glyph-less power tile END_BUTTON_H tall, stretched as uxtheme would (END_TILE_SLICE kept)."""
    k = END_TILE_SLICE
    return msstyles.Theme._stretch(tile, tile.width, END_BUTTON_H, (k, k, k, k))


def end_buttons(eb):
    """The end-session dialog's buttons as the start menu's power tiles (system_tiles' glyph-less
    green and red, END_TILE_SLICE kept at each side, the middle stretched): green, the last one (the
    default action: Shut Down, Restart or Log Out) red; hovered a quarter white; pressed upside down
    (the bevel reversed) with a quarter black, as XP's Turn Off dialog's pressed buttons.
    Each rule lists every combination of the states Cinnamon's own rules key on, to out-rank them."""
    import itertools
    flags = [":focus", ":default", ":destructive-action"]
    combos = ["".join(c) for k in range(len(flags) + 1) for c in itertools.combinations(flags, k)]
    sel = lambda pre: ", ".join(f"{eb}{pre}{c}" for c in combos)  # noqa: E731
    tile = lambda name: f'border-image: url("end-{name}.svg") {END_TILE_SLICE};'  # noqa: E731
    return [
        f"{sel('')} {{ {tile('green')} background-color: transparent; box-shadow: none; border-radius: 0; "
        f"color: white; font-weight: bold; padding: 0 8px; height: {END_BUTTON_H}px; min-width: {DIALOG_BUTTON[0] - 16}px; }}",
        f"{sel(':hover')} {{ {tile('green-hot')} color: white; }}",
        f"{sel(':active')}, {sel(':checked')}, {sel(':hover:active')} {{ {tile('green-pressed')} color: white; }}",
        f"{sel(':last-child')} {{ {tile('red')} color: white; }}",
        f"{sel(':last-child:hover')} {{ {tile('red-hot')} color: white; }}",
        f"{sel(':last-child:active')}, {sel(':last-child:hover:active')} {{ {tile('red-pressed')} color: white; }}",
        f"{sel(':insensitive')} {{ color: rgba(255, 255, 255, 0.5); }}",
    ]


def lock_css(text, edit, avatar_tile, inner):
    """Cinnamon 6.8's lock screen (its internal screensaver): the unlock dialog is a .prompt-dialog in
    .screen-shield, whose rules (no padding, 34em wide, a 128px picture, white text, a translucent
    field) outrank the dialogs' one-class ones. It is drawn as the password dialog: the user's picture
    on UserPicture's tile, the name bold in the dialog's text, XP's text field. It has no buttons, so
    the content box has no bottom margin, and the dialog is inset equally all round."""
    s = ".screen-shield .dialog.prompt-dialog"
    entry = ".screen-shield .prompt-dialog-password-entry"
    return [
        f"{s} {{ width: {inner}px; padding: {2 * DIALOG_PAD}px {DIALOG_PAD}px; spacing: 0; }}",
        f"{s} .dialog-content-box {{ margin-bottom: 0; }}",
        f"{s} .user-icon, {s} .user-icon.user-avatar {{ icon-size: 64px; border: 2px solid {avatar_tile}; "
        f"border-radius: 5px; background-color: {avatar_tile}; box-shadow: 2px 2px 3px rgba(0, 0, 0, 0.3); }}",
        f"{s} .user-widget-label {{ color: {text}; font-weight: bold; font-size: 1em; margin-bottom: 0; }}",
        f"{entry}, {entry}:focus {{ width: {PASSWORD_W}px; background-color: white; color: black; border: 1px solid {edit}; }}",
        f"{s} .prompt-dialog-info-label, {s} .prompt-dialog-error-label {{ color: {text}; text-align: center; "
        f"font-size: 1em; padding: 0; border: 0; border-radius: 0; background-color: transparent; }}",
    ]


def dialog_css(th):
    """Cinnamon's modal dialogs (confirmations, Run, authentication) as XP dialog windows with no
    caption or frame: the applet menus' 2px raised edge (menu-edge.svg) round XP's window colour (Btnface), the title bold in the body, XP's push buttons. The log-out and shut-down
    dialog is XP's Turn Off dialog instead (END_HEAD). Every dialog is DIALOG_W wide (Cinnamon's widths are in em). Cinnamon's JS stretches the buttons across the row
    (homogeneous, x_expand); the row's padding makes two of them XP's 75px (at 1x: its 12px
    spacing isn't scaled), except in the log-out dialog, whose 2 to 5 buttons fill the row."""
    rgb = lambda c: "rgb(%d, %d, %d)" % tuple(c[:3])  # noqa: E731
    sm = lambda key: rgb(th.color("sysmetrics", key=key))  # noqa: E731
    edit = rgb(th.color("edit", None, None, "BorderColor"))
    bl, br, bt, bb = msstyles._ints(th.prop("button", "pushbutton", None, "SizingMargins"))
    inner = DIALOG_W - 2 * DIALOG_PAD                       # St's width excludes padding
    row = (inner - 2 * DIALOG_BUTTON[0] - DIALOG_BUTTON_GAP) // 2
    places_text = rgb(dialog_text(th))
    avatar_tile = rgb(th.color("startpanel", "userpicture", None, "FillColorHint"))
    d, b = ".dialog", ".dialog .dialog-button-box .dialog-button"
    e = ".dialog.end-session-dialog"
    eb = f"{e} .dialog-button-box .dialog-button"
    kinds = lambda st, base=b: ", ".join(f"{base}{st}{k}" for k in ("", ":default", ":destructive-action"))  # noqa: E731
    # each side slice one column into the middle (all alike): St samples smoothly across a stretched
    # slice's edge, which blended XP's edge column into a wider button's middle
    button = lambda name: f'border-image: url("dialog-button-{name}.svg") {st_slices(bt, br + 1, bb, bl + 1)};'  # noqa: E731
    frame = lambda: 'border-image: url("menu-edge.svg") 3;'   # the 2px edge and a column into the uniform face  # noqa: E731
    return [
        "",
        "/* modal dialogs: XP's raised edge round its window colour, no caption */",
        f'{d} {{ width: {inner}px; min-width: 0; padding: {DIALOG_SIDE}px {DIALOG_PAD}px {2 * DIALOG_PAD}px {DIALOG_PAD}px; border: 0; '
        f'border-radius: 0; background-color: transparent; box-shadow: none; color: {places_text}; {frame()} }}',
        f"{d}.end-session-dialog, {d}.prompt-dialog {{ width: {inner}px; min-width: 0; }}",
        f"{d} .dialog-content-box, .run-dialog .dialog-content-box {{ margin: 0 0 {2 * DIALOG_PAD}px 0; spacing: {2 * DIALOG_PAD}px; max-width: {inner}px; }}",
        f"{d} .message-dialog-content {{ spacing: {2 * DIALOG_PAD}px; }}",
        f".run-dialog .dialog-content-box {{ margin-bottom: 0; }}",   # no buttons below it
        # Cinnamon's info messages ("Restarting Cinnamon...", placing a panel) look the same, DIALOG_W wide
        f'.info-osd {{ width: {DIALOG_W - 2 * INFO_PAD[1]}px; min-height: {INFO_H - 2 * INFO_PAD[0]}px; padding: {INFO_PAD[0]}px {INFO_PAD[1]}px; border: 0; border-radius: 0; '
        f'background-color: transparent; box-shadow: none; color: {places_text}; {frame()} }}',
        # the title in the body, bold, in the places list's text colour
        f"{d} .message-dialog-content .message-dialog-title, {d} .confirm-dialog-title {{ color: {places_text}; "
        f"text-shadow: none; text-align: left; font-weight: bold; font-size: 1em; height: auto; "
        f"padding: {2 * DIALOG_PAD - DIALOG_SIDE}px 0 0 {DIALOG_PAD}px; }}",
        f"{d} .message-dialog-content > *, {d} .dialog-list {{ margin: 0 {DIALOG_PAD}px; }}",
        f"{d} .message-dialog-content > .message-dialog-title {{ margin: 0; }}",
        f"{d} .message-dialog-content .message-dialog-description, {d} .message-dialog-content .message-dialog-caption, "
        f"{d} .run-dialog-description, {d} .prompt-dialog-info-label, {d} .prompt-dialog-null-label, "
        f"{d} .dialog-list .dialog-list-title, {d} .polkit-dialog-user-layout {{ color: {places_text}; text-align: left; }}",
        f"{d} .dialog-list .dialog-list-box .dialog-list-item .dialog-list-item-description {{ color: {sm('GrayText')}; }}",
        f".run-dialog-description {{ color: {places_text}; }}",
        # XP's text field
        f".run-dialog-entry, .prompt-dialog-password-entry {{ width: auto; background-color: white; color: black; "
        f"border: 1px solid {edit}; border-radius: 0; padding: 3px 4px; caret-color: black; "
        f"selection-background-color: {sm('Highlight')}; selected-color: {sm('HighlightText')}; }}",
        f".prompt-dialog-password-entry {{ width: {PASSWORD_W}px; }}",   # Cinnamon's is its natural width
        f".run-dialog-entry:focus, .prompt-dialog-password-entry:focus {{ background-color: white; color: black; border-color: {edit}; }}",
        f".run-dialog-entry StLabel.hint-text, .prompt-dialog-password-entry StLabel.hint-text {{ color: {sm('GrayText')}; }}",
        # the buttons: two at XP's 75x23 (the row's padding), focused or default with XP's ring
        f"{d} .dialog-button-box {{ padding: 0 {row}px; }}",
        # the password dialog's two ("Authenticate" didn't fit 75px)
        f"{d}.prompt-dialog .dialog-button-box {{ padding: 0 {(inner - 2 * DIALOG_BUTTON_WIDE - DIALOG_BUTTON_GAP) // 2}px; }}",
        f"{d}.audio-device-selection-dialog .dialog-button-box {{ padding: 0 {(inner - 2 * AUDIO_BUTTON_W - DIALOG_BUTTON_GAP) // 2}px; }}",
        # its user name (a drop-down of the admin users): plain text, highlighted as a start menu item
        f".polkit-dialog-user-combo, .polkit-dialog-user-combo:focus, .polkit-dialog-user-combo:insensitive {{ "
        f"background-color: transparent; box-shadow: none; border-radius: 0; color: {places_text}; padding: 2px 8px; }}",
        f".polkit-dialog-user-combo:hover, .polkit-dialog-user-combo:active, .polkit-dialog-user-combo:selected {{ "
        f"background-color: {sm('MenuHilight')}; color: {sm('HighlightText')}; }}",
        # its picture as the start menu's (UserPicture's tile)
        f".prompt-dialog .user-icon, .prompt-dialog .user-icon.user-avatar {{ border: 2px solid {avatar_tile}; "
        f"border-radius: 5px; background-color: {avatar_tile}; box-shadow: 2px 2px 3px rgba(0, 0, 0, 0.3); }}",
        *lock_css(places_text, edit, avatar_tile, inner),
        # the log-out and shut-down dialog has 2 to 5 buttons (CSS can't count them): Cinnamon spreads them
        # ... and is drawn as XP's Turn Off dialog (END_HEAD): the title in the dark header, white text on
        # the gradient, the buttons on the dark footer
        # it grows with its buttons (a fifth, longer labels, a larger font): its body is a smooth gradient,
        # which St may stretch, and the logo is in the picture's right slice, which it doesn't
        f'{e} {{ width: auto; min-width: {inner}px; padding: 0 {DIALOG_PAD}px {END_FOOT + 2 * DIALOG_PAD}px {DIALOG_PAD}px; '
        # (slices a row into the body, whose rows are all alike: St blends across a stretched slice's edge)
        f'border-image: url("end-session.svg") {st_slices(END_HEAD + END_LINE + 1, END_LOGO + END_LOGO_RIGHT + 4, END_FOOT + 1, 1)}; }}',
        # the buttons in the body, below the text; the footer is a plain band
        f"{e} .dialog-content-box {{ margin-bottom: {2 * DIALOG_PAD}px; "
        f"min-height: {END_HEAD + END_LINE + END_BODY - 4 * DIALOG_PAD - END_BUTTON_H}px; }}",
        f"{e} .dialog-button-box {{ padding: 0 {DIALOG_PAD}px; }}",
        f"{e} .message-dialog-content .message-dialog-title {{ color: white; text-shadow: none; font-weight: normal; "
        f"font-size: 1.364em; height: {END_HEAD - END_TITLE[1]}px; padding: {END_TITLE[1]}px 0 0 {END_TITLE[0] - DIALOG_PAD}px; }}",
        f"{e} .message-dialog-content .message-dialog-description, {e} .dialog-list .dialog-list-title, "
        f"{e} .dialog-list .dialog-list-box .dialog-list-item .dialog-list-item-title, "
        f"{e} .dialog-list .dialog-list-box .dialog-list-item .dialog-list-item-description {{ color: white; }}",
        f"{kinds('')} {{ {button('normal')} background-color: transparent; box-shadow: none; border-radius: 0; "
        f"color: black; font-weight: normal; padding: 0 4px; height: {DIALOG_BUTTON[1]}px; min-width: {DIALOG_BUTTON[0] - 8}px; }}",
        f"{kinds(':focus')}, {b}:default {{ {button('default')} background-color: transparent; box-shadow: none; color: black; }}",
        f"{kinds(':hover')} {{ {button('hot')} background-color: transparent; color: black; }}",
        f"{kinds(':active')}, {kinds(':checked')} {{ {button('pressed')} background-color: transparent; color: black; }}",
        f"{kinds(':insensitive')} {{ {button('disabled')} background-color: transparent; color: {sm('GrayText')}; }}",
    ] + end_buttons(eb)


def popups_css(th):
    """Cinnamon's other popups in XP's parts. Applet and context menus (.popup-menu-content,
    .popup-combo-menu; every applet's, as no applet but the calendar names its menu) as XP's tray
    popups: Btnface in a 2px raised edge (menu-edge.svg); items as XP's menus (gen_menus):
    MenuHilight with HighlightText (St marks the item under the pointer :active), 1px BtnShadow
    separators, MENU_GRAY when disabled; check boxes, radio buttons and switches XP's 13px check
    box and radio button. Tooltips (#Tooltip) as XP's, Windows' fixed colours (gen_tooltips).
    Notifications (#notification), the volume, brightness and workspace OSDs and the resize popup
    as XP's balloon tips in those colours (rounded corners, no tail). St's slider and level are
    drawn by code (bars and a round handle): a slider's track is XP's TrackBar.Track as its
    picture, Cinnamon's fill in the thumb's green, the handle SLIDER_COLOUR; a level (and the sound
    player's position) XP's progress track, Chunk's green inside. The calendar applet's popup as
    XP's month calendar in its system colours (as gen_labels), in an applet menu's raised edge,
    the month arrows XP's scroll bar arrow buttons."""
    rgb = lambda c: "rgb(%d, %d, %d)" % tuple(c[:3])  # noqa: E731
    sy = th.sys
    col = lambda cls, part, key: rgb(th.color(cls, part, None, key))  # noqa: E731
    text = rgb(dialog_text(th))
    menu, hil, hil_text, shadow, gray = sy("Menu"), sy("MenuHilight"), sy("HighlightText"), sy("BtnShadow"), sy("GrayText")
    edge = f'border-image: url("menu-edge.svg") 3;'   # the 2px edge and a column into the uniform face
    item = ".popup-menu-item"
    checks = []
    for cls, kind in ((".check-box", "check"), (".check-box-2", "check"), (".radiobutton", "radio")):
        checks += [f'{cls} StBin {{ width: {CHECK_SIZE}px; height: {CHECK_SIZE}px; background-image: url("popup-{kind}-off.svg"); }}',
                   f'{cls}:focus StBin, {cls}:hover StBin {{ background-image: url("popup-{kind}-off-hot.svg"); }}',
                   f'{cls}:checked StBin, {cls}:focus:checked StBin {{ background-image: url("popup-{kind}-on.svg"); }}',
                   f'{cls}:hover:checked StBin {{ background-image: url("popup-{kind}-on-hot.svg"); }}']
    return [
        "",
        "/* applet and context menus: XP's raised popups, items highlighted as XP's menus */",
        f".popup-menu-content, .popup-combo-menu {{ background-color: transparent; border: 0; border-radius: 0; box-shadow: none; "
        f"padding: {DIALOG_SIDE + 2}px; color: {text}; {edge} }}",
        f".menu {{ color: black; padding: 0; }}",
        f".popup-menu-boxpointer, .popup-combo-menu-boxpointer {{ -arrow-border-radius: 0; -arrow-background-color: {menu}; "
        f"-arrow-border-color: {shadow}; -arrow-base: 0; -arrow-rise: 0; -boxpointer-gap: 0; }}",
        f"{item}, .popup-combobox-item, .popup-sub-menu {item} {{ padding: 3px {MENU_ITEM_PAD}px; margin: 0; border-radius: 0; "
        f"spacing: 6px; color: black; background-color: transparent; transition-duration: 0; }}",
        f"{item}:active, .popup-combobox-item:active, .popup-sub-menu {item}:active {{ background-color: {hil}; color: {hil_text}; }}",
        f"{item}:active StLabel, {item}:active StIcon {{ color: {hil_text}; }}",
        f"{item}:insensitive, {item}:insensitive StLabel {{ color: {sy(MENU_GRAY)}; background: none; }}",
        f".popup-sub-menu {{ border: 0; border-radius: 0; margin: 0; background-color: transparent; }}",
        f".popup-sub-menu {item}:first-child, .popup-sub-menu {item}:last-child, .popup-sub-menu {item}:only-child {{ border-radius: 0; }}",
        f".popup-sub-menu {item} {{ padding-left: 18px; }}",
        f".popup-separator-menu-item {{ -gradient-height: 1px; -gradient-start: {shadow}; -gradient-end: {shadow}; "
        f"-margin-horizontal: 1px; height: 9px; }}",
        f".popup-device-menu-item, .popup-device-menu-item:insensitive, .popup-device-menu-item .popup-inactive-menu-item {{ color: black; }}",
        # sliders (St.DrawingAreas Cinnamon paints with cairo: a bar and a round handle, colours only): XP's
        # track as the background picture, across the slider (the handle overhangs it at the ends), Cinnamon's bar clear, the handle in SLIDER_COLOUR
        # (the part left of the handle filled in the thumb's green accent along the track's inner rows: XP has no fill)
        f".popup-slider-menu-item, .slider {{ height: {SLIDER_H}px; -slider-height: {SLIDER_FILL}px; -slider-border-width: 0; "
        f"-slider-background-color: transparent; -slider-active-background-color: {col('trackbar', 'thumb', 'AccentColorHint')}; "
        f"-slider-border-color: transparent; -slider-active-border-color: transparent; "
        f"-slider-handle-radius: {SLIDER_HANDLE}px; color: {th.sys(SLIDER_COLOUR)}; background-color: transparent; "
        f'border-image: url("slider-track.svg") {st_slices(SLIDER_H // 2, 3, SLIDER_H // 2, 3)}; }}',
        f'.toggle-switch {{ width: {CHECK_SIZE}px; height: {CHECK_SIZE}px; background-image: url("popup-check-off.svg"); }}',
        f'.toggle-switch:checked {{ background-image: url("popup-check-on.svg"); }}',
    ] + checks + [
        # the calendar applet's popup as XP's month calendar (MonthCal: system colours, as gen_labels'):
        # the days black, the neighbouring months' GrayText, the weekday names ActiveCaption, today and
        # the selected day ActiveCaption with white text (XP circles today in red, not in luna.msstyles)
        f".calendar, .calendar-main-box, .calendar-events-main-box, .calendar-month-label, .calendar-today-day-label, "
        f".calendar-today-date-label, .calendar-events-date-label, .calendar-events-no-events-label, .calendar-event-summary {{ color: black; }}",
        f".calendar-day-base {{ border-radius: 0; color: black; }}",
        f".calendar-work-day, .calendar-nonwork-day {{ color: black; }}",
        f".calendar-other-month-day {{ color: {gray}; }}",
        f".calendar-day-heading {{ color: {sy('ActiveCaption')}; }}",
        f".calendar-day-base:hover, .calendar-today:hover {{ background-color: transparent; }}",
        f".calendar-today, .calendar-today:hover, .calendar-not-today:selected {{ background-color: {sy('ActiveCaption')}; "
        f"color: {sy('Window')}; box-shadow: none; border-radius: {CALENDAR_DAY_RADIUS}px; }}",
        # the month and year arrows: XP's scroll bar arrow buttons (St.Buttons: :hover, :active held)
        *(f'.calendar-change-month-{cls}{p} {{ width: {SCROLL_W}px; height: {SCROLL_W}px; margin: 0 2px; color: transparent; '
          f'background-image: url("calendar-{side}-{state}.svg"); }}'
          for cls, side, rtl_side in (("back", "left", "right"), ("forward", "right", "left"))
          for state, p in (("normal", ""), ("hot", ":hover"), ("pressed", ":active"), ("pressed", ":hover:active"))),
        *(f'.calendar-change-month-{cls}:rtl{p} {{ background-image: url("calendar-{side}-{state}.svg"); }}'
          for cls, side in (("back", "right"), ("forward", "left"))
          for state, p in (("normal", ""), ("hot", ":hover"), ("pressed", ":active"), ("pressed", ":hover:active"))),
        f".calendar-today-home-button, .calendar-today-home-button-enabled, .calendar-event-button, "
        f".calendar-events-no-events-button {{ border-radius: 0; color: black; }}",
        f".calendar-today-home-button:hover, .calendar-today-home-button-enabled:hover, .calendar-event-button:hover, "
        f".calendar-events-no-events-button:hover {{ background-color: {hil}; color: {hil_text}; border-color: {hil}; }}",
        f".calendar-events-main-box {{ border-color: {shadow}; }}",
        f".calendar-events-no-events-icon {{ color: {gray}; }}",
        # Cinnamon's other greyed text (its greys are for dark menus) in MENU_GRAY
        f".device-box .device-labels .status-label, .calendar-event-time-past, .calendar-event-countdown, "
        f".calendar-events-no-events-button, .workspace-button, .notification-icon-button:insensitive, .notification-button:insensitive, "
        f".sound-player StButton:insensitive, .popup-inactive-menu-item, .popup-subtitle-menu-item, "
        f".dialog .dialog-list .dialog-list-box .dialog-list-item .dialog-list-item-description {{ color: {sy(MENU_GRAY)}; }}",
        # the sound applet's player: its buttons XP's flat toolbar buttons (hot and pressed pictures, the
        # icons in the toolbar's text colour), the track info under the cover on the toolbar's face
        f".sound-player StButton, .sound-player StButton:small, .sound-player StButton:focus, .sound-player StButton:focus:small {{ "
        f"border-radius: 0; background-color: transparent; box-shadow: none; color: {col('toolbar', None, 'TextColor')}; }}",
        *(f'.sound-player StButton{sm}{p} {{ background-color: transparent; box-shadow: none; color: {col("toolbar", None, "TextColor")}; '
          f'background-image: url("player-{size}-{state}.svg"); }}'
          for size, sm in zip(PLAYER_BUTTONS, ("", ":small"))
          for state, p in (("hot", ":hover"), ("pressed", ":active"), ("checked", ":checked"), ("pressed", ":hover:active"))),
        f".sound-player StButton:insensitive, .sound-player StButton:insensitive:small {{ background-color: transparent; color: {sy(MENU_GRAY)}; }}",
        f".sound-player-overlay {{ background-color: {col('toolbar', None, 'FillColor')}; color: {col('toolbar', None, 'TextColor')}; }}",
        f".sound-player-overlay StIcon, .sound-player-overlay StLabel {{ color: {col('toolbar', None, 'TextColor')}; }}",
        f".sound-player-generic-coverart {{ background-color: transparent; }}",
        # its position: a flat slider (Cinnamon fills the whole box, then paints the rest over it), so XP's
        # progress bar as the OSDs' level: the track picture, Chunk's green inside, the rest the track's white
        f".sound-player .slider {{ height: {LEVEL_H - 2 * LEVEL_IN}px; padding: {LEVEL_IN}px; background-color: transparent; "
        f'border-image: url("level-track.svg") {st_slices(LEVEL_H // 2, LEVEL_IN, LEVEL_H // 2, LEVEL_IN)}; '
        f"-slider-height: {LEVEL_H - 2 * LEVEL_IN}px; -slider-border-width: 0; -slider-handle-radius: 0; "
        f"-slider-active-background-color: {col('progress', 'chunk', 'FillColorHint')}; -slider-background-color: {col('progress', 'bar', 'FillColorHint')}; "
        f"-slider-border-color: transparent; -slider-active-border-color: transparent; }}",
        # Cinnamon's other light text (for its dark menus) on the light popups: the calendar's events
        # (the time black, all-day and starting-soon ActiveCaption, imminent bold), the password
        # dialogs' caps lock warning; the audio device chooser's devices as menu items
        f".calendar-event-time-present, .calendar-event-time-future {{ color: {INFO_TEXT}; }}",
        f".calendar-event-time-present:all-day, .calendar-event-countdown:soon, .calendar-event-countdown:imminent {{ color: {sy('ActiveCaption')}; }}",
        f".calendar-event-countdown:imminent {{ font-weight: bold; }}",
        f".caps-lock-warning-label {{ color: {INFO_TEXT}; }}",
        *(f".audio-device-selection-dialog .audio-selection-box .audio-selection-device{p} {{ border-radius: 0; box-shadow: none; "
          f"background-color: {bg}; color: {fg}; }}"
          for p, bg, fg in (("", "transparent", INFO_TEXT), (":focus", "transparent", INFO_TEXT), (":insensitive", "transparent", sy(MENU_GRAY)),
                            (":hover", hil, hil_text), (":active", hil, hil_text), (":selected", hil, hil_text), (":checked", hil, hil_text))),
        f".audio-device-selection-dialog .audio-selection-device StIcon {{ color: inherit; }}",
        "/* tooltips: XP's (Windows' fixed colours), notifications as its balloon tips */",
        f"#Tooltip {{ background-color: {INFO_BK}; color: {INFO_TEXT}; border: 1px solid {INFO_TEXT}; border-radius: 0; "
        f"padding: 1px 2px; box-shadow: {SHADOW}; font-weight: normal; text-align: left; }}",
        # as a real XP's tray balloon (no tail: St can't draw one): its rounded corners and padding, the
        # close box ToolTip.Close (Cinnamon's code keeps the button at half opacity until hovered)
        f"#notification {{ background-color: {INFO_BK}; color: {INFO_TEXT}; border: 1px solid {INFO_TEXT}; "
        f"border-radius: {BALLOON_RADIUS}px; box-shadow: {SHADOW}; padding: {' '.join(f'{v}px' for v in BALLOON_PAD)}; "
        f"spacing-rows: 6px; spacing-columns: 6px; }}",
        f'#notification StButton {{ width: 16px; height: 16px; padding: 0; background-image: url("balloon-close-normal.svg"); }}',
        f'#notification StButton:hover {{ background-image: url("balloon-close-hot.svg"); }}',
        f'#notification StButton:active {{ background-image: url("balloon-close-pressed.svg"); }}',
        f"#notification StButton StIcon {{ color: transparent; }}",
        f"#notification StLabel, #notification.multi-line-notification {{ color: {INFO_TEXT}; }}",
        f"#notification .notification-button, #notification .notification-icon-button {{ color: {INFO_TEXT}; }}",
        "/* OSDs */",
        # the OSDs as the notifications, XP's tray balloon
        f".media-keys-osd, .resize-popup, .workspace-switch-osd {{ background-color: {INFO_BK}; color: {INFO_TEXT}; border: 1px solid {INFO_TEXT}; "
        f"border-radius: {BALLOON_RADIUS}px; box-shadow: {SHADOW}; border-image: none; padding: {OSD_PAD[0]}px {OSD_PAD[1]}px; }}",
        f".media-keys-osd StIcon {{ color: {INFO_TEXT}; }}",
        # the level: XP's progress track as its border image, Cinnamon's (rounded) fill in Chunk's green
        # inside the track's edge (a DrawingArea paints its content box)
        f".media-keys-osd .level {{ height: {LEVEL_H - 2 * LEVEL_IN}px; padding: {LEVEL_IN}px; "
        f'border-image: url("level-track.svg") {st_slices(LEVEL_H // 2, LEVEL_IN, LEVEL_H // 2, LEVEL_IN)}; '
        f"-barlevel-height: {LEVEL_H - 2 * LEVEL_IN}px; -barlevel-background-color: transparent; "
        f"-barlevel-active-background-color: {col('progress', 'chunk', 'FillColorHint')}; -barlevel-amplify-color: {col('progress', 'chunk', 'FillColorHint')}; "
        f"-barlevel-border-width: 0; }}",
        f".media-keys-osd .level-bar {{ border-radius: 0; background-color: {col('progress', 'chunk', 'FillColorHint')}; }}",
        f".workspace-switch-osd-indicator {{ background-color: {shadow}; border-radius: 0; }}",
        f".workspace-switch-osd-indicator:active {{ background-color: {sy('Highlight')}; }}",
    ]


def switcher_css(th):
    """Cinnamon's Alt-Tab window switcher (its icon list and the thumbnail list under it; the 3D
    styles' title) as the applet menus: XP's raised edge on Btnface, the titles bold black;
    the selected item outlined in MenuHilight, as XP's Alt-Tab outlines the selected icon (the
    thumbnail list's one item is always selected, so a filled highlight would fill it)."""
    rgb = lambda c: "rgb(%d, %d, %d)" % tuple(c[:3])  # noqa: E731
    sm = lambda key: rgb(th.color("sysmetrics", key=key))  # noqa: E731
    text = rgb(dialog_text(th))
    sl = ".switcher-list"
    return [
        "",
        "/* the Alt-Tab switcher: as the applet menus, XP's raised edge on Btnface */",
        f'{sl} {{ border: 0; border-radius: 0; box-shadow: none; background-color: transparent; padding: {SWITCHER_PAD}px; color: {text}; '
        'border-image: url("menu-edge.svg") 3; }',
        f"{sl} .switcher-list-item-container {{ spacing: {DIALOG_PAD}px; }}",
        f"{sl} .item-box {{ padding: {DIALOG_PAD - 2}px; border: 2px solid transparent; border-radius: 0; background-color: transparent; color: {text}; }}",
        f"{sl} .item-box:outlined, {sl} .item-box:selected {{ border-color: {sm('MenuHilight')}; background-color: transparent; }}",
        # the titles bold in the dialogs' black text
        f"{sl} .item-box StLabel {{ color: {text}; font-weight: bold; }}",
        f".switcher-arrow {{ color: {text}; }}",
        # no scroll fades (Cinnamon's 60px, when more windows than fit scroll the list): XP's lists don't
        # fade, and they lay over the raised edge, which they are allocated across
        ".thumbnail-scroll-gradient-left, .thumbnail-scroll-gradient-right { width: 0; background-gradient-direction: none; }",
    ]


def menu_css(th):
    """The start menu: Cinnamon's Menu applet (sidebar on the left; categories, applications and
    search on the right) in StartPanel's colours. A theme can't move its boxes, so it isn't XP's
    layout: the user pane and the log-off bar span the menu, the sidebar between them is XP's white
    programs list and the right box its light-blue places list, on the same sides as XP's. Items are highlighted as XP's start menu does
    (MenuHilight, HighlightText)."""
    rgb = lambda c: "rgb(%d, %d, %d)" % tuple(c[:3])  # noqa: E731
    col = lambda part, key: rgb(th.color("startpanel", part, None, key))  # noqa: E731
    sm = lambda key: rgb(th.color("sysmetrics", key=key))  # noqa: E731
    hi, hi_text = sm("MenuHilight"), sm("HighlightText")
    sep = th._source("startpanel", "placeslistseparator", None, 1).getpixel((60, 0))
    psep = th._source("startpanel", "proglistseparator", None, 1).getpixel((80, 0))
    ul, ur, _, _ = msstyles._ints(th.prop("startpanel", "userpane", None, "SizingMargins"))
    ll, lr, _, _ = msstyles._ints(th.prop("startpanel", "logoff", None, "SizingMargins"))
    tile = rgb(th.color("startpanel", "userpicture", None, "FillColorHint"))
    edit = rgb(th.color("edit", None, None, "BorderColor"))
    m, bg = ".appmenu-background", "background-color: transparent;"
    system_pad = (MENU_LOGOFF_H - 24) // 2      # XP's log-off buttons are 24px
    return [
        "/* the start menu (StartPanel), flush with the screen edge and the taskbar as XP's: no room for a shadow */",
        f"{m}, {m}.menu-bottom {{ padding: 0; }}",
        # no box of its own: the pictures' edges are the frame, and the user pane's rounded top corners show
        f"{m} .popup-menu-content {{ background-color: transparent; border: 0; border-image: none; border-radius: 0; padding: 0; box-shadow: none; }}",
        f"{m} .appmenu-main-box {{ spacing: 0; }}",
        f'{m} .appmenu-main-box {{ border-image: url("menu-frame.svg") {st_slices(MENU_HEAD_H, max(ur, lr), MENU_LOGOFF_H, max(ul, ll))}; }}',
        f'{m} .appmenu-sidebar {{ border-image: url("menu-sidebar.svg") {st_slices(MENU_HEAD_H, 1, MENU_LOGOFF_H, 1)}; '
        f"background-color: transparent; border-radius: 0; border-width: 0; padding: 0 0 {system_pad}px 0; }}",
        # over the header (St's height excludes padding): the picture and name (MENU_USER_BLOCK) centred on
        # the blue, above the orange line
        f"{m} .appmenu-sidebar-user-box {{ height: {MENU_USER_BLOCK}px; "
        f"padding: {(MENU_HEAD_H - 2 - MENU_USER_BLOCK) // 2}px 0 {MENU_HEAD_H - MENU_USER_BLOCK - (MENU_HEAD_H - 2 - MENU_USER_BLOCK) // 2}px 0; }}",
        # XP's user picture: UserPicture's tile, 2px of it round the 48px picture, rounded 5px, with its
        # shadow, as CSS: St clips the picture (Cinnamon's inline background, "cover") inside the border.
        # (As a border image the tile would be painted over the picture, and St paints no background
        # colour under a border image.)
        f"{m} .user-icon, {m} .user-icon.user-avatar {{ icon-size: {MENU_AVATAR}px; border: 2px solid {tile}; "
        f"border-radius: 5px; background-color: {tile}; box-shadow: 2px 2px 3px rgba(0, 0, 0, 0.3); }}",
        f"{m} .user-icon StIcon, {m} .user-icon StIcon.highlighted {{ border: 0; border-radius: 0; padding: 0; color: {col('userpane', 'TextColor')}; }}",
        f"{m} .user-widget-label {{ color: {col('userpane', 'TextColor')}; "
        f"text-shadow: 1px 1px 0 {col('userpane', 'TextShadowColor')}; }}",
        # the sidebar is XP's programs list (white), the right box its places list (light blue)
        f"{m} .appmenu-sidebar .popup-separator-menu-item {{ -gradient-start: {rgb(psep)}; -gradient-end: {rgb(psep)}; }}",
        f"{m} .popup-separator-menu-item {{ -gradient-start: {rgb(sep)}; -gradient-end: {rgb(sep)}; }}",
        f"{m} .appmenu-sidebar-button {{ color: {col('proglist', 'TextColor')}; border-radius: 0; }}",
        f"{m} .appmenu-sidebar-button:hover {{ background-color: {hi}; color: {hi_text}; }}",
        f"{m} .appmenu-system-box {{ spacing: 6px; }}",
        f"{m} .appmenu-sidebar .appmenu-system-box {{ padding-top: {system_pad}px; }}",   # in the search row it is centred
        f'{m} .appmenu-search-box .appmenu-system-box {{ width: {MENU_SYSTEM_W - 2 * MENU_SYSTEM_PAD}px; padding: 0 {MENU_SYSTEM_PAD}px; background-image: url("menu-system.svg"); }}',
        f"{m} .appmenu-system-button, {m} .appmenu-sidebar .appmenu-system-button {{ {bg} border: 0; padding: 4px; "
        f"color: {col('logoff', 'TextColor')}; }}",
        f"{m} .appmenu-sidebar .appmenu-system-button-shutdown, {m} .appmenu-sidebar .appmenu-system-button-lock:hover, "
        f"{m} .appmenu-sidebar .appmenu-system-button-logout:hover, {m} .appmenu-sidebar .appmenu-system-button-shutdown:hover "
        f"{{ {bg} }}",
        # (in the sidebar too: the rules above, which clear Cinnamon's coloured hovers there, out-rank a plain :hover)
        f"{m} .appmenu-system-button:hover, {m} .appmenu-sidebar .appmenu-system-button-lock:hover, "
        f"{m} .appmenu-sidebar .appmenu-system-button-logout:hover, {m} .appmenu-sidebar .appmenu-system-button-shutdown:hover "
        f"{{ background-color: rgba(255, 255, 255, 0.25); border-radius: 3px; }}",
        # XP's icons: the log-out and shut-down tiles carry their own glyphs, so Cinnamon's icons are hidden
        *(f'{m} .appmenu-system-button-{n}, {m} .appmenu-sidebar .appmenu-system-button-{n} {{ '
          f'background-color: transparent; background-image: url("system-{n}.svg"); border-radius: 0; }} '
          f'{m} .appmenu-system-button-{n}:hover, {m} .appmenu-sidebar .appmenu-system-button-{n}:hover {{ '
          f'background-color: transparent; background-image: url("system-{n}-hot.svg"); border-radius: 0; }}'
          for n in ("lock", "logout", "shutdown")),
        f"{m} .appmenu-system-button-logout StIcon, {m} .appmenu-system-button-shutdown StIcon {{ color: transparent; }}",
        f"{m} .appmenu-right-box {{ color: {col('placeslist', 'TextColor')}; padding: {MENU_HEAD_H + 6}px {6 + MENU_RIGHT_EDGE}px {(MENU_LOGOFF_H - MENU_SEARCH_H) // 2}px 6px; }}",   # below the header, the search row on the log-off bar
        # with the search bar at the top the lists end above the log-off bar (Cinnamon marks them :top
        # when they are at the top, the search bar below them on the bar)
        f"{m} .appmenu-categories-applications-box {{ spacing: 6px; "
        f"margin-bottom: {MENU_LOGOFF_H + 6 - (MENU_LOGOFF_H - MENU_SEARCH_H) // 2}px; }}",
        f"{m} .appmenu-categories-applications-box:top {{ margin-bottom: 0; }}",
        f"{m} .appmenu-category-button, {m} .appmenu-category-button-selected, {m} .appmenu-category-button-greyed, "
        f"{m} .appmenu-application-button, {m} .appmenu-application-button-selected {{ border-radius: 0; }}",
        f"{m} .appmenu-category-button:hover, {m} .appmenu-category-button-selected, {m} .appmenu-application-button-selected "
        f"{{ background-color: {hi}; color: {hi_text}; }}",
        # the categories in bold, as XP's places list; the applications regular
        f"{m} .appmenu-right-box .appmenu-category-button, {m} .appmenu-right-box .appmenu-category-button-selected, "
        f"{m} .appmenu-right-box .appmenu-category-button-greyed {{ font-weight: bold; }}",
        f"{m} .appmenu-application-button-description {{ color: {col('proglist', 'CaptionText')}; }}",
        f"{m} .appmenu-application-button-selected .appmenu-application-button-description {{ color: {hi_text}; }}",
        f"{m} #appmenu-search-entry, {m} #appmenu-search-entry:focus {{ background-color: white; color: black; "
        f"border: 1px solid {edit}; border-radius: 0; }}",
        f"{m} #appmenu-search-entry StLabel.hint-text {{ color: {col('proglist', 'CaptionText')}; }}",
        f"{m} .appmenu-search-entry-icon {{ color: black; }}",
        # XP's scroll bar: the shaft (its rows all alike) and the thumb (SizingMargins 5, a slice a row
        # into its uniform middle: St blends across a stretched slice's edge) with its gripper centred
        f"{m} StScrollBar {{ min-width: {SCROLL_W}px; width: {SCROLL_W}px; }}",
        f'{m} StScrollBar StBin#trough {{ background-color: transparent; border-radius: 0; '
        f'border-image: url("scroll-track.svg") {st_slices(1, 1, 1, 1)}; }}',
        f"{m} StScrollView.vfade {{ -st-vfade-offset: 0; }}",   # XP's lists don't fade (it reached the scroll bar)
    ] + [f'{m} StScrollBar StButton#vhandle{st} {{ background-color: transparent; border: 0; border-radius: 0; min-height: {SCROLL_MIN}px; '
         f'border-image: url("scroll-thumb-{name}.svg") {st_slices(6, 6, 6, 6)}; '
         f'background-image: url("scroll-grip-{name}.svg"); background-position: center; }}'
         for st, name in (("", "normal"), (":hover", "hot"), (":active", "pressed"))] + [
        ""]


def main():
    args, th = msstyles.from_argv(sys.argv[1:])
    out = Path(args[0])
    out.mkdir(parents=True, exist_ok=True)
    images(th, out)
    thumbnail(th).save(out / "thumbnail.png")
    if not Path(LOGO_SVG).exists():
        print(f"gen_cinnamon: no {LOGO_SVG} (Cinnamon not installed): the thumbnail has no logo", file=sys.stderr)
    (out / "cinnamon.css").write_text(css(th))


if __name__ == "__main__":
    main()
