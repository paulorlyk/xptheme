"""The XP frame on GTK 3 windows that draw their own (client-side), which Muffin leaves alone: dialogs
with a header bar, and some apps with one.

    .background.csd
      decoration                 the shadow; always the first child
      box, grid...               the content
      headerbar.titlebar         the app's or dialog's header bar, before or after the content

Apps with their own header bar (gedit, Firefox's tabs) keep the base theme's frame. Apps mostly put
the bar before the content: only content next to `decoration` counts. It draws the sides and the
bottom, as shadows outside its box, and a header bar added after it (but for OWN_BAR's) the rest.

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
PLAIN = dict(margin="0", border="none", border_radius="0", box_shadow="none", outline="none", transition="none",
             min_height="0", background_color="transparent", background_image="none")
# contents of windows that keep the base theme's frame though their bar comes after (gedit, libhandy's)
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


def rules(boost, frame, height, deco, rings, top_rings, title, title_inactive, radius=0):
    """The rules, each argument with the theme's own part:
    frame: the frame's thickness; height: the caption's, with the frame; deco: (active, inactive)
    properties of a dialog's decoration; rings, top_rings: (active, inactive) ring()s; title,
    title_inactive: the title's text properties; radius: a dialog's top corners', to let the shadow
    into transparent ones."""
    win = f".background.csd{boost}:not(.popup)"
    out = ["/* the same frame on GTK dialogs and windows that draw their own */\n"]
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
    after = content + " ~ .titlebar"
    for state, sides, top in zip(("", ":backdrop"), rings, top_rings):
        out.append(rule(f"{win}{other}{content}{state}", box_shadow=sides))
        out.append(rule(f"{win}{other}{after}{state}", box_shadow=top))

    box = f"messagedialog{win} > box.titlebar"
    out.append(rule(f"{box}, {box}:backdrop", padding=f"0 0 {frame}px 0",
                    **{**PLAIN, "min_height": f"{height - 2 * frame}px"}))
    # (its label has margins)
    out.append(rule(f"{box} label.title", padding="0", margin="-16px 4px", **title))
    out.append(rule(f"{box}:backdrop label.title, {box} label.title:backdrop", **title_inactive))
    # base themes round a message box's outer buttons, to follow its corners
    out.append(rule(f"messagedialog{win} .dialog-action-area button", border_radius="0", _gtk_outline_radius="0"))
    return out
