"""The XP frame on GTK 3 windows with GTK's own title bar, client-side. Muffin frames only X11
windows, so on Wayland that is every app without its own header bar.

    .background.csd
      decoration                                the shadow; always the first child
      box, grid...                              the content
      headerbar.titlebar.default-decoration     GTK's own title bar
        box.left > image.titlebutton.icon, box.vertical > label.title, box.right > button.titlebutton

Apps with their own header bar (gedit, Firefox's tabs, on X11 too) keep the base theme's frame. They
have the same `decoration`, and CSS can't tell from it which title bar comes after, so a window's
isn't styled at all. The title bar draws the caption, over the shadow's margin, and the content
draws the sides and the bottom, as shadows outside its box. GTK adds its own title bar last, after
the content, apps mostly put theirs before it: only content next to `decoration` counts. So a
content that draws no CSS (Firefox with the system's title bar) leaves the window a caption only,
one inside a border has the frame inside it too, and a header bar added after the content (but for
OWN_BAR's) gets the frame, all around.

Dialogs (`dialog`, `messagedialog`) have borders around their content, so there `decoration` does
paint the frame, also around dialogs with a header bar. A message box can have a title bar without
buttons (gtk-dialogs-use-header): a box, with the decoration's caption behind it.
"""
from gtkcss import rule

# Muffin's own window shadows (meta-shadow-factory.c, "normal": radius 10 and 8, 3 and 2px down,
# half and a quarter black). Both take the blur as the standard deviation (CSS: half of it).
# GTK counts the shadow in the window's size, so the inactive one has the active one's too,
# transparent, or windows would change size with the focus
SHADOW = "0 3px 10px rgba(0,0,0,0.5)"
SHADOW_INACTIVE = "0 3px 10px transparent, 0 2px 8px rgba(0,0,0,0.25)"
GRIP = 10          # the resize handles around the frame (Adwaita's)
SPACING = 6        # GtkHeaderBar's, between the buttons
BUTTONS = ("close", "minimize", "maximize")
PLAIN = dict(margin="0", border="none", border_radius="0", box_shadow="none", outline="none", transition="none",
             min_height="0", background_color="transparent", background_image="none")
TITLE = " > headerbar.titlebar.default-decoration"
# contents of windows whose own title bar comes after them (gedit, libhandy's)
OWN_BAR = ("overlay", "deck", "leaflet")


def ring(img, f, top=False):
    """box-shadow drawing the sides and bottom (top: and top) of a rendered window's f px frame around
    a box: the box moved by (x, y) in the colour of the frame's pixel that far out. A nearer one covers
    a further one's inside, and GTK draws the last on top."""
    w, h = img.size
    out = []
    for n in range(2 * f, 0, -1):
        for y in range(max(0, n - f), min(n, f) + 1):
            for x in {n - y, y - n}:
                px = f + x if x < 0 else (w - f + x - 1 if x > 0 else w // 2)
                py = (f - y if top else h - f + y - 1) if y else h // 2
                r, g, b = img.getpixel((px, py))[:3]
                out.append(f"{x}px {-y if top else y}px rgb({r},{g},{b})")
    return ", ".join(out)


# The title bar's inside, which holds its children and which GIMP's CSS colours and makes 36px high,
# is out of sight: ABOVE px over the window (more than its shadow) and starting FAR px left of it
# (more than windows are wide). The children are moved down into the caption, and the box with the
# icon fills the part at the left. That puts the title at the left: GTK centres it in the bar, but
# keeps it right of that box. Without an icon (transient windows, GNOME's button layout without
# `menu`) the title's box fills it, and the title is centred in the window.
INSIDE, ABOVE, FAR = 36, 100, 4096


def widened(img):
    """The caption's picture with the transparent part for a bar that starts that far off."""
    return img.crop((-FAR, -1, img.width, img.height))


def caption_image(image, left, right, height, repeat="stretch"):
    """Properties drawing a caption, a widened() picture of one with `left` and `right` px ends, at
    the title bar's bottom. A border image, as GIMP's CSS resets the background and the shadow. GTK
    leaves a border image's centre out: the top slice, the transparent row, is all the rest."""
    return dict(border_image_source=image, border_image_slice=f"1 {right} {height} {FAR + left}",
                border_image_width=f"calc(100% - {height}px) {right}px {height}px {FAR + left}px",
                border_image_repeat=f"{repeat} stretch")


def rules(boost, frame, caption, deco, maxbar, rings, top_rings, bars, button, gaps, image, title, title_inactive,
          title_gap, radius=0):
    """The rules, each argument with the theme's own part:
    frame: the frame's thickness; caption, maxbar: (active, inactive) caption_image()s of the title
    bar, the frame's top included, and of a maximized window's; deco: of a dialog's decoration;
    rings, top_rings: (active, inactive) ring()s; bars: (normal, maximized) (height with the frame, the buttons' top, their
    distance from the bar's right end, inside the frame); button: their size; gaps: the space
    before {button: px}; image(button, state, maximized): a bitmap, state normal, inactive, hover or
    pressed; title, title_inactive: the title's text properties; title_gap: its margin after the icon's 20px and SPACING;
    radius: a dialog's top corners', to let the shadow into transparent ones."""
    win = f".background.csd{boost}:not(.popup)"

    def on(*suffixes):
        return ", ".join(win + s for s in suffixes)

    out = ["/* the same frame on GTK windows with GTK's own title bar (Wayland) */\n"]
    dialogs = [f"{n}{win}" for n in ("dialog", "messagedialog")]

    def on_dialogs(*suffixes):
        return ", ".join(d + s for d in dialogs for s in suffixes)

    for state, shadow, props in (("", SHADOW, deco[0]), (":backdrop", SHADOW_INACTIVE, deco[1])):
        out.append(rule(on_dialogs(f" > decoration{state}"), margin=f"{GRIP}px", border="none", outline="none",
                        transition="none", border_radius=f"{radius}px {radius}px 0 0", box_shadow=shadow,
                        padding=f"{frame}px", **props))
    # square inside the frame
    out.append(rule(on_dialogs("", *(f" {b}{s}" for b in ("headerbar", "> .titlebar") for s in ("", ":backdrop"))),
                    border_radius="0"))
    # (some apps name their window node: terminal-window)
    other = ":not(dialog):not(messagedialog)"
    content = ":not(.maximized):not(.fullscreen):not(.unified) > decoration + :not(.titlebar)" \
        + "".join(f":not({n})" for n in OWN_BAR)
    after = content + " ~ .titlebar:not(.default-decoration)"
    for state, sides, top in zip(("", ":backdrop"), rings, top_rings):
        out.append(rule(f"{win}{other}{content}{state}", box_shadow=sides))
        out.append(rule(f"{win}{other}{after}{state}", box_shadow=top))

    (w, h), half, titles = button, SPACING // 2, []
    for m, (height, top, right) in zip(("", ".maximized"), bars):
        bar = m + TITLE
        side = 0 if m else frame       # over the frame's place, in the shadow's margin
        out.append(rule(on(bar, f"{bar}:backdrop"), background_clip="content-box",
                        **{**PLAIN, "min_height": f"{INSIDE}px", "margin": f"-{INSIDE + ABOVE + side}px -{side}px 0 -{FAR + side}px"},
                        # (a border, drawn as the border image: GIMP's CSS resets the padding)
                        border_style="solid", border_width=f"0 0 {ABOVE + height}px 0",
                        padding=f"0 {right + half + side}px 0 {2 + side}px"))
        down = INSIDE + ABOVE + top - (INSIDE - h) // 2
        out.append(rule(on(f"{bar} > box.left"), margin=f"{down}px 0 -{down}px -2px", padding=f"0 0 0 {FAR}px"))
        out.append(rule(on(f"{bar} > box.right"), margin=f"{down}px 0 -{down}px 0"))
        # GIMP's CSS gives the box around the title its windows' colour: it's made 1px high (GTK
        # draws nothing in one of 0) and moved below the bar, where it doesn't show
        below = height // 2 + 2
        out.append(rule(on(f"{bar} > box.vertical"), margin=f"{down + below}px 0 -{down + below}px 0"))
        out.append(rule(on(f"{bar} > box.vertical:first-child"), margin_left=f"{FAR}px"))
        titles.append((bar, f"-{32 + below}px 4px -{32 - below}px"))
        for state, props in zip(("", ":backdrop"), maxbar if m else caption):
            out.append(rule(on(bar + state), **props))
        btn = f"{bar} button.titlebutton"
        out.append(rule(on(*(f"{btn}{s}" for s in ("", ":hover", ":active", ":backdrop", ":backdrop:hover"))),
                        **{**PLAIN, "min_height": f"{h}px"}, min_width=f"{w}px", padding="0", border_image="none",
                        text_shadow="none", color="transparent"))
        # the bitmap is on the button's image, in place of its icon: apps with their own CSS (GIMP)
        # reset the button's background, which would leave no button at all. The icon still takes 16px:
        # margins keep it from enlarging a smaller button
        out.append(rule(on(*(f"{btn}.{b} image" for b in BUTTONS)), **{**PLAIN, "min_height": f"{h}px",
                        "margin": f"0 {min(0, w - 16)}px {min(0, h - 16)}px 0"}, min_width=f"{w}px", padding="0",
                        background_repeat="no-repeat", background_position="0 0",
                        background_size=f"{w}px {h}px", _gtk_icon_transform="scale(0)", _gtk_icon_shadow="none"))
        for b in BUTTONS:
            out.append(rule(on(f"{btn}.{b}"), margin=f"0 {-half}px 0 {gaps.get(b, 0) - half}px"))
            for state, sel in (("normal", ("",)), ("inactive", (":backdrop",)), ("hover", (":hover", ":backdrop:hover")),
                               ("pressed", (":active", ":backdrop:active", ":hover:active"))):
                out.append(rule(on(*(f"{btn}.{b}{s} image" for s in sel)), background_image=image(b, state, bool(m))))
    # The app's icon at the left (GNOME's setting calls GTK's `icon` menu, and its `menu` appmenu).
    # `icon`: 20px, whatever its margins (GTK sets the size); its box puts its centre where XP's 16px
    # icon has it. Shown at 16px: a smooth scaling, but GTK has already scaled the app's icon to 20
    up = INSIDE // 2 - (INSIDE - h) // 2 - h // 2
    out.append(rule(on(f"{TITLE} image.titlebutton.icon"), margin=f"-{up}px 0 {up}px 0", _gtk_icon_transform="scale(0.8)", _gtk_icon_shadow="none"))
    # `menu`, on apps that have one: a button with the 16px icon, at XP's place
    menu = f"{TITLE} button.titlebutton.appmenu"
    out.append(rule(on(menu), margin=f"0 0 0 {2 - (w - 16) // 2}px"))
    out.append(rule(on(f"{menu} image"), margin=f"{min(0, (h - 16) // 2)}px 0"))
    box = f"messagedialog{win} > box.titlebar"
    out.append(rule(f"{box}, {box}:backdrop", padding=f"0 0 {frame}px 0",
                    **{**PLAIN, "min_height": f"{bars[0][0] - 2 * frame}px"}))
    texts = [win + TITLE, box]
    out.append(rule(", ".join(f"{b} label.title" for b in texts), padding="0", margin="0 4px", **title))
    out.append(rule(f"{box} label.title", margin="-16px 4px"))   # (its label has margins)
    for bar, margin in titles:
        out.append(rule(on(f"{bar} label.title"), margin=f"{margin} 4px"))
        out.append(rule(on(f"{bar} > box.left ~ box.vertical label.title"), margin=f"{margin} {title_gap}px"))
    out.append(rule(", ".join(f"{b}:backdrop label.title, {b} label.title:backdrop" for b in texts), **title_inactive))
    # GtkHeaderBar takes its height from a copy of its labels outside any window (init_sizing_box),
    # in the app's font, which would make the bar taller than XP's: negative margins keep it out.
    # Titles in windows (.background) aren't touched, nor bars with a subtitle (apps' own)
    sizing = "box.vertical > label.title:only-child"
    out.append(rule(sizing, margin="-32px 0"))
    out.append(rule(f".background {sizing}", margin="0"))
    # base themes round a message box's outer buttons, to follow its corners
    out.append(rule(f"messagedialog{win} .dialog-action-area button", border_radius="0", _gtk_outline_radius="0"))
    return out
