#!/usr/bin/env python3
"""Write luna-decorations.css: the window-border part of the XP-Luna GTK 3 theme.

Cinnamon's window manager (Muffin 6.x) draws server-side decorations with the
*application* GTK 3 theme, using these style nodes (muffin src/ui/theme.c):

    window.background.ssd[.maximized|.tiled][:backdrop]   (top-level flags)
      decoration                                padding  = left/right/bottom frame
        headerbar.titlebar.horizontal.default-decoration
                                                padding  = space around buttons
          label.title                           title text (always centred)
          button.titlebutton[.close|.maximize|.minimize][:hover|:active]
            image                               icon box (we hide the icon)

Muffin facts this layout relies on:
  * button size = max(16, min-width/min-height) + padding + border
  * gap between buttons = margin-right + 6px (hard-coded) + margin-left
  * the window shape is the alpha of what decoration + headerbar paint
    (meta_ui_frame_get_mask), so nothing may paint under the transparent
    corner pixels of the caption bitmaps: no background-color anywhere, no
    border-radius (it would anti-alias the bitmap), side strips that start
    below the caption, and no repeat
  * buttons are centred in (titlebar height - padding - *frame bottom*), so
    with a 3px bottom frame the caption needs 6px/2px top/bottom padding to put
    them at y=5 like XP; maximised (no frame) it is 5px/3px
  * the button icon is drawn on top of the background; -gtk-icon-transform:
    scale(0) hides it so only the bitmap is visible

Stretched and repeated backgrounds (caption middle, frame edges) are emitted as
linear-gradients with hard colour stops instead of repeating bitmaps: GTK 3 renders a repeated bitmap into a scaled tile whose edges
blend with transparency, which made the caption semi-transparent at 2x scaling.
Gradients are resolution independent and stay opaque.

Muffin frames only X11 windows. GTK 3 apps that draw their own frame, which on Wayland is all of
them, get the same one from client_side().

The side frames are XP's 31-row bitmaps stretched over the window's height,
one hard-stop gradient per column (nearest sampling, as uxtheme stretches them).

usage: gen_css.py <assets-dir> <out-file> --msstyles PATH
"""
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))   # python -I omits the script dir
sys.path.insert(1, str(Path(__file__).resolve().parents[2] / "shared/tools"))   # ninegrid, gtkcss
import csd  # noqa: E402
import gen_assets  # noqa: E402
import msstyles  # noqa: E402
import muffin  # noqa: E402
import ninegrid  # noqa: E402
from lunacss import BOOST, save  # noqa: E402

W = "window.ssd"
DECO = f"{W} decoration"
BAR = f"{DECO} headerbar.titlebar.default-decoration"
BTN = f"{BAR} button.titlebutton"


TITLE_H, MAX_TITLE_H = 29, 26
# XP's rounded caption corner (transparent runs 5,3,2,1,1 px in rows 0-4) is
# exactly what Muffin's corner formula (get_visible_region in src/ui/frames.c)
# yields for radius 8.
CORNER_R = 8
BTN_W = 21
# The button boxes are SLACK px wider than the bitmaps, on the left: at 2x/3x Muffin draws them
# whole logical pixels right of where 1x puts them (the decoration's padding goes into its
# button layout unscaled: shared/tools/muffin.py), and the @2/@3 bitmaps are drawn that much
# further left in their boxes (boxed_buttons). The boxes overlap by the slack, so the bitmaps
# keep XP's 2px gaps.
SLACK = 2
# the caption buttons' side margins: 5px bar border - 3 puts the close button 5px from the right
# end; -1 - SLACK leaves XP's 2px gaps between the bitmaps (Muffin adds 6)
BTN_MARGIN_R, BTN_MARGIN_L = -3, -1 - SLACK


def boxed_buttons(assets, th):
    """box-<name>: the caption button bitmaps (gen_assets' btn-*, max-btn-* and their inactive-
    variants) in BTN_W + SLACK px boxes: at 1x the bitmap at SLACK, at 2x/3x pixel-enlarged and
    moved left by Muffin's offset at that scale (maximised windows have no frame and no offset)."""
    def shift(frame, side, pad):
        return {k: muffin.offsets(1000, frame, (side, side) + pad, (BTN_W + SLACK, BTN_W),
                                  (-1 - SLACK, -3, 0, 0), k) for k in (2, 3)}
    normal = shift((3, 3, 0, 3), 5, (6, 2))
    maxed = shift((0, 0, 0, 0), 5, (2, 3))
    images = gen_assets.buttons(th, 1)
    images.update({f"inactive-{k}": v for k, v in gen_assets.buttons(th, 2).items()})
    for name, img in images.items():
        off = maxed if "max-btn-" in name else normal
        for k in (1, 2, 3):
            # every button the same: Muffin's offset depends on the scale, not on the button
            dx, dy = (0, 0) if k == 1 else off[k][0]
            assert all(o == off[k][0] for o in off[k]) if k > 1 else True
            assert 0 <= SLACK - dx and dy == 0, f"Muffin offset {dx, dy} at {k}x needs more slack"
            box = Image.new("RGBA", ((BTN_W + SLACK) * k, BTN_W * k), (0, 0, 0, 0))
            box.paste(img.resize((img.width * k, img.height * k), Image.NEAREST), ((SLACK - dx) * k, 0))
            box.save(assets / (f"box-{name}.png" if k == 1 else f"box-{name}@{k}.png"))


def a(name):
    """Bitmap reference; -gtk-scaled() picks the 1x/2x/3x copy for the UI scale."""
    urls = [f'url("assets/{name}.png")'] + [f'url("assets/{name}@{k}.png")' for k in (2, 3)]
    return f"-gtk-scaled({', '.join(urls)})"


def rule(selector, **props):
    props = ninegrid.split_layers(props)
    body = "".join(f"  {k.replace('_', '-')}: {v};\n" for k, v in props.items())
    return f"{selector} {{\n{body}}}\n"


def side_frame(png, right):
    """Layers stretching a 3px side-frame bitmap from below the caption to the bottom."""
    img = Image.open(png).convert("RGBA")
    imgs, size, pos = [], [], []
    for i in range(img.width):
        imgs.append(ninegrid.stretched_stops([img.getpixel((i, y)) for y in range(img.height)], "to bottom"))
        size.append(f"1px calc(100% - {TITLE_H}px)")
        pos.append((f"calc(100% - {img.width - 1 - i}px)" if right else f"{i}px") + f" {TITLE_H}px")
    return imgs, size, pos


def bottom_frame(pfx, assets):
    """Bottom frame between its corner bitmaps: one 1px row layer per row, XP's
    centre columns stretched (nearest), or a plain colour."""
    mid = Image.open(assets / f"{pfx}frame-bottom.png").convert("RGBA")
    l = Image.open(assets / f"{pfx}frame-bottom-left.png").width
    r = Image.open(assets / f"{pfx}frame-bottom-right.png").width
    imgs, size, pos = [a(pfx + "frame-bottom-left"), a(pfx + "frame-bottom-right")], ["auto", "auto"], \
        ["left bottom", "right bottom"]
    for y in range(mid.height):
        imgs.append(ninegrid.stretched_stops([mid.getpixel((x, y)) for x in range(mid.width)], "to right"))
        size.append(f"calc(100% - {l + r}px) 1px")
        pos.append(f"{l}px calc(100% - {mid.height - 1 - y}px)")
    return imgs, size, pos


def caption(pfx, kind, assets):
    """A caption's layers (kind: "" or "max-", a maximised window's): end caps and stretched middle."""
    l = Image.open(assets / f"{pfx}{kind}title-left.png").width
    r = Image.open(assets / f"{pfx}{kind}title-right.png").width
    mid = Image.open(assets / f"{pfx}{kind}title-tile.png").convert("RGBA")
    imgs, size, pos = [a(f"{pfx}{kind}title-left"), a(f"{pfx}{kind}title-right")], ["auto", "auto"], \
        ["left top", "right top"]
    flat = []
    for y in range(mid.height):
        row = [mid.getpixel((x, y)) for x in range(mid.width)]
        if len(set(row)) == 1:
            flat.append(row[0])
            continue
        # XP stretches (caption) or tiles (maximised caption) the centre columns:
        # one 1px row layer
        flat.append((0, 0, 0, 0))
        imgs.append(ninegrid.fixed_stops(row, "to right").replace("linear-", "repeating-linear-", 1)
                    if kind == "max-" else ninegrid.stretched_stops(row, "to right"))
        size.append(f"calc(100% - {l + r}px) 1px")
        pos.append(f"{l}px {y}px")
    imgs.append(ninegrid.fixed_stops(flat, "to bottom"))
    size.append(f"calc(100% - {l + r}px) {{h}}")
    pos.append(f"{l}px 0")
    return imgs, size, pos


def css(assets, th):
    TITLE_ACTIVE = th.sys("CaptionText")
    TITLE_INACTIVE = th.sys("InactiveCaptionText")
    TITLE_SHADOW = msstyles.hexc(th.color("window", key="TextShadowColor"))
    # Window.Caption's CaptionMargins (left, right, top, bottom): the text's gap after the icon
    # and before the buttons
    cap_l, cap_r = msstyles._ints(th.prop("window", "caption", key="CaptionMargins"))[:2]
    out = ["/* XP Luna window borders for Cinnamon (Muffin). Generated by tools/gen_css.py. */\n"]

    # --- frame and caption images, all painted by the decoration ---------------
    # Muffin takes the rounded top corners from the *headerbar's* border-radius:
    # it cuts them out of the window's frame bounds, which is where the compositor
    # draws the drop shadow (with radius 0 the shadow is missing in the corner
    # notches and they look white). GTK would also clip anything the headerbar
    # paints to that radius, anti-aliasing XP's corner pixels, so the headerbar
    # paints nothing and every bitmap is drawn by the (unrounded) decoration.
    # The caption colour spans only the middle (between the end caps), so nothing
    # is painted under the caps' transparent corner pixels.
    for pfx, sel in (("", DECO), ("inactive-", f"{DECO}:backdrop")):
        cimg, csize, cpos = caption(pfx, "", assets)
        limg, lsize, lpos = side_frame(assets / f"{pfx}frame-left.png", False)
        rimg, rsize, rpos = side_frame(assets / f"{pfx}frame-right.png", True)
        bimg, bsize, bpos = bottom_frame(pfx, assets)
        out.append(rule(sel,
            margin="0", border="none", border_radius="0", box_shadow="none", outline="none",
            padding="0 3px 3px 3px",
            background_color="transparent",
            background_image=", ".join(cimg + bimg + limg + rimg),
            background_repeat="no-repeat",
            background_size=", ".join([s.replace("{h}", f"{TITLE_H}px") for s in csize] + bsize + lsize + rsize),
            background_position=", ".join(cpos + bpos + lpos + rpos)))
        # maximised: XP shows a 26px caption (its top rows are off-screen) and no frame
        cimg, csize, cpos = caption(pfx, "max-", assets)
        out.append(rule(sel.replace(f"{W} ", f"{W}.maximized ", 1),
            padding="0",
            background_image=", ".join(cimg),
            background_size=", ".join(s.replace("{h}", f"{MAX_TITLE_H}px") for s in csize),
            background_position=", ".join(cpos)))

    # --- caption: layout only (see above) ---------------------------------------
    for sel in (BAR, f"{BAR}:backdrop"):
        out.append(rule(sel,
            # 5px side borders + padding position the buttons (Muffin layout rules
            # in the module docstring); they are transparent and paint nothing.
            margin="0", box_shadow="none", outline="none", border_radius=f"{CORNER_R}px",
            border_style="solid", border_color="transparent", border_width="0 5px",
            min_height="0", padding="6px 0 2px 0",
            background_color="transparent", background_image="none"))
        # maximised: buttons 2px from the top; no frame, so no bottom-frame skew
        out.append(rule(sel.replace(f"{W} ", f"{W}.maximized ", 1),
            padding="2px 0 3px 0", border_radius="0", border_width="0 5px"))

    out.append(rule(f"{BAR} label.title",
        color=TITLE_ACTIVE, text_shadow=f"1px 1px {TITLE_SHADOW}",
        font_family='"Trebuchet MS", "DejaVu Sans", sans-serif', font_weight="bold", font_size="10pt",
        # Muffin reads only the vertical margins; the side ones place the text for the Classic
        # Caption extension (classic-caption/): CaptionMargins after the icon, and before the
        # leftmost button's bitmap (Muffin's title edge is -BTN_MARGIN_L left of its box, the
        # bitmap SLACK into the box)
        margin=f"0 {cap_r + (-BTN_MARGIN_L - SLACK)}px 0 {cap_l}px", padding="0"))
    # the extension's icon (Muffin's 16px mini icon): 5px from the window's left edge, as far as
    # the close button from the right (the bar's side border less the button's -3px margin), and
    # centred on the buttons rounding down (y 7); its text CaptionMargins after it. Measured on a
    # real XP's Calculator (fixed frame; resizable windows, with XP's 4px frame, are 1px further
    # right). Muffin has no such node; only the extension reads it.
    # (its 16px min size declares the places as the theme's)
    out.append(rule(f"{BAR} image.titlebar-icon", min_width="16px", min_height="16px", margin=f"0 0 0 {BTN_MARGIN_R}px"))
    out.append(rule(f"{BAR}:backdrop label.title, {BAR} label.title:backdrop",
        color=TITLE_INACTIVE, text_shadow="none"))

    # --- caption buttons -----------------------------------------------------------
    out.append(rule(f"{BTN}, {BTN}:hover, {BTN}:active, {BTN}:backdrop, {BTN}:backdrop:hover",
        # right edge: 3px frame + 5px caption border - (-3px) = 5px, as in XP;
        # gap: -3px + 6px (muffin) + -1px = 2px, as in XP, less the boxes' slack (SLACK)
        min_width=f"{BTN_W + SLACK}px", min_height=f"{BTN_W}px", padding="0",
        margin=f"0 {BTN_MARGIN_R}px 0 {BTN_MARGIN_L}px",
        border="none", border_image="none", border_radius="0", outline="none",
        box_shadow="none", text_shadow="none", color="transparent",
        background_color="transparent", background_image="none",
        background_repeat="no-repeat", background_position="0 0", background_size=f"{BTN_W + SLACK}px {BTN_W}px",
        _gtk_icon_shadow="none", _gtk_icon_transform="scale(0)", transition="none"))
    out.append(rule(f"{BTN} image", min_width="0", min_height="0", padding="0", margin="0",
                    _gtk_icon_transform="scale(0)"))

    for cls, fn, fn_max in (("close", "close", "close"), ("minimize", "minimize", "minimize"),
                            ("maximize", "maximize", "restore")):
        # maximised windows have their own button bitmaps: the translucent corners are
        # blended with the maximised caption
        for win, f, m in ((W, fn, ""), (f"{W}.maximized", fn_max, "max-")):
            b = f"{win} decoration headerbar.titlebar.default-decoration button.titlebutton.{cls}"
            out.append(rule(f"{b}", background_image=a(f"box-{m}btn-{f}-normal")))
            out.append(rule(f"{b}:backdrop", background_image=a(f"box-inactive-{m}btn-{f}-normal")))
            # In XP, hovering a button of an inactive window lights it up as if active.
            out.append(rule(f"{b}:hover, {b}:backdrop:hover", background_image=a(f"box-{m}btn-{f}-prelight")))
            out.append(rule(f"{b}:active, {b}:backdrop:active, {b}:hover:active",
                            background_image=a(f"box-{m}btn-{f}-pressed")))

    return "\n".join(out + client_side(assets, th))


NOTCH_R = 5        # the largest corner radius that leaves XP's opaque pixels whole


def client_side(assets, th):
    """The same frame on GTK windows with GTK's own title bar (shared/tools/csd.py). GTK places the
    buttons without Muffin's offsets, so they are plain bitmaps."""
    for pfx, state in (("", 1), ("inactive-", 2)):
        for name, img in gen_assets.buttons(th, state).items():
            save(img, assets, pfx + name)

    def painted(*parts, height):
        imgs, size, pos = (sum((q[i] for q in parts), []) for i in range(3))
        return dict(background_color="transparent", background_image=", ".join(imgs), background_repeat="no-repeat",
                    background_size=", ".join(s.replace("{h}", f"{height}px") for s in size),
                    background_position=", ".join(pos), background_clip="border-box", background_origin="border-box")

    def image(button, state, maximized):
        name = f"max-btn-{'restore' if button == 'maximize' else button}" if maximized else f"btn-{button}"
        return a(f"inactive-{name}-normal" if state == "inactive" else f"{name}-{'prelight' if state == 'hover' else state}")

    def bar(state, kind):
        """The caption: XP stretches its middle, widened here so that scaling it stays sharp, and
        tiles a maximized one's (GTK centres the tiles: up to 6 levels off)."""
        left, mid, right = (Image.open(assets / f"{state}{kind}title-{n}.png").convert("RGBA") for n in ("left", "tile", "right"))
        if not kind:
            mid = mid.resize((mid.width * 400, mid.height), Image.NEAREST)
        img = Image.new("RGBA", (left.width + mid.width + right.width, left.height))
        for part, x in ((left, 0), (mid, left.width), (right, left.width + mid.width)):
            img.paste(part, (x, 0))
        save(csd.widened(img), assets, f"{state}csd-{kind}title")
        return csd.caption_image(a(f"{state}csd-{kind}title"), left.width, right.width, img.height,
                                 "repeat" if kind else "stretch")

    def framed(state):
        """A small window with the frame's middle colours on every side (the sides' vary by a few levels)."""
        f, size = gen_assets.SIDE, 40
        img = Image.new("RGBA", (size, size))
        part = lambda n: Image.open(assets / f"{state}{n}.png").convert("RGBA")  # noqa: E731
        left, right, mid = part("frame-left"), part("frame-right"), part("frame-bottom")
        bl, br = part("frame-bottom-left"), part("frame-bottom-right")
        for i in range(f):
            img.paste(left.getpixel((i, left.height // 2)), (i, 0, i + 1, size))
            img.paste(right.getpixel((i, right.height // 2)), (size - f + i, 0, size - f + i + 1, size))
        for y in range(f):
            img.paste(mid.getpixel((mid.width // 2, y)), (f, size - f + y, size - f, size - f + y + 1))
        img.paste(bl.crop((0, bl.height - f, f, bl.height)), (0, size - f))
        img.paste(br.crop((br.width - f, br.height - f, br.width, br.height)), (size - f, size - f))
        cap = th.draw("window", "caption", 1 if not state else 2, (size, TITLE_H)).convert("RGBA").crop((0, 0, size, f))
        for y in range(f):
            img.paste(cap.getpixel((size // 2, y)), (0, y, size, y + 1))
        return img

    states = ("", "inactive-")
    return csd.rules(
        BOOST, frame=gen_assets.SIDE, radius=NOTCH_R,
        caption=[bar(s, "") for s in states],
        deco=[painted(caption(s, "", assets), bottom_frame(s, assets),
                      side_frame(assets / f"{s}frame-left.png", False),
                      side_frame(assets / f"{s}frame-right.png", True), height=TITLE_H) for s in states],
        rings=[csd.ring(framed(s), gen_assets.SIDE) for s in states],
        top_rings=[csd.ring(framed(s), gen_assets.SIDE, top=True) for s in states],
        maxbar=[bar(s, "max-") for s in states], title_gap=-4,
        # the close button 5px from the frame's right edge, 2px from the screen's when maximised
        bars=((TITLE_H, gen_assets.BTN_Y, 5 - gen_assets.SIDE), (MAX_TITLE_H, gen_assets.MAX_BTN_Y, 2)),
        button=(BTN_W, BTN_W), gaps={"maximize": 2, "close": 2}, image=image,
        title=dict(color=th.sys("CaptionText"),
                   text_shadow=f"1px 1px {msstyles.hexc(th.color('window', key='TextShadowColor'))}",
                   font_family='"Trebuchet MS", "DejaVu Sans", sans-serif', font_weight="bold", font_size="10pt"),
        title_inactive=dict(color=th.sys("InactiveCaptionText"), text_shadow="none"))


if __name__ == "__main__":
    args, theme = msstyles.from_argv(sys.argv[1:])
    boxed_buttons(Path(args[0]), theme)
    with open(args[1], "w") as fh:
        fh.write(css(Path(args[0]), theme))
