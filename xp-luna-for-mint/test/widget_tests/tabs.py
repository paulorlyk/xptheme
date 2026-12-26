"""Notebook tabs (gen_tabs): each side's tabs against XP's parts; the tab strip's height with close
and action buttons, and the page border only on show-border notebooks."""
from gi.repository import Gdk, Gtk

from .common import diff, pixels, report, settle

PAGE_BORDER = (0x91, 0x9B, 0x9C)


def page_edges(env, show_border):
    """Colours of the page's left and bottom edge pixels in a top-tab notebook."""
    nb = Gtk.Notebook()
    nb.set_show_border(show_border)
    for title in ("One", "Two"):
        pg = Gtk.Box()
        pg.show()
        nb.append_page(pg, Gtk.Label(label=title))
    nb.set_size_request(200, 100)
    px = pixels(env.render(nb, 200, 100, f"tabs-border-{int(show_border)}"))
    pa = nb.get_nth_page(0).get_allocation()
    # bottom edge: the last rows (XP's own pane, drawn from luna.msstyles, has a 2px shadow below its border)
    bottom = next((px(100, y) for y in range(99, 94, -1) if px(100, y) == PAGE_BORDER), px(100, 99))
    return px(0, pa.y + pa.height // 2), bottom


SIDES = {"top": Gtk.PositionType.TOP, "bottom": Gtk.PositionType.BOTTOM, "left": Gtk.PositionType.LEFT,
         "right": Gtk.PositionType.RIGHT}


def hover_tab(nb, i):
    """Move the pointer over tab i: tabs aren't widgets, so their :hover can't be set."""
    a = nb.get_tab_label(nb.get_nth_page(i)).get_allocation()
    ev = Gdk.Event.new(Gdk.EventType.MOTION_NOTIFY)
    ev.motion.window, ev.motion.send_event = nb.get_window(), True
    ev.motion.x, ev.motion.y = a.x + a.width / 2, a.y + a.height / 2
    ev.set_device(Gdk.Display.get_default().get_default_seat().get_pointer())
    nb.event(ev)


def tab_parts(env):
    """Three blank tabs on each side, the second or the first selected and the third hovered or not:
    each tab's own pixels (the selected one lies over its neighbours) are XP's part at its size."""
    results = []
    for side, pos in SIDES.items():
        for current, hovered in ((1, None), (0, 2)):
            nb = Gtk.Notebook(tab_pos=pos)
            for _ in range(3):
                blank = Gtk.Box()
                blank.set_size_request(40, 14)
                nb.append_page(Gtk.Box(), blank)
            nb.show_all()
            nb.set_current_page(current)
            nb.set_size_request(260, 160)
            win = Gtk.OffscreenWindow()
            win.add(nb)
            win.show_all()
            settle()
            if hovered is not None:
                hover_tab(nb, hovered)
                settle()
            path = env.out / f"tabs-{side}-{current}.png"
            win.get_pixbuf().savev(str(path), "png", [], [])
            got, boxes = pixels(path), []
            # the tab's box: its label's, the padding (gen_tabs) and the 1px border on three sides
            px, py = (10, 2) if side in ("top", "bottom") else (6, 4)
            for i in range(3):
                a = nb.get_tab_label(nb.get_nth_page(i)).get_allocation()
                l, r, t, b = (p + (side != s) for p, s in ((px, "right"), (px, "left"), (py, "bottom"), (py, "top")))
                boxes.append((a.x - l, a.y - t, a.width + l + r, a.height + t + b))
            win.destroy()
            sx, sy, sw, sh = boxes[current]
            for i, (x0, y0, w, h) in enumerate(boxes):
                state = "selected" if i == current else "hot" if i == hovered else "normal"
                name = f"ref-tab-{side}-{'first' if i == 0 else 'other'}-{state}-{w}x{h}.png"
                if not (env.refs / name).exists():
                    results.append(report(False, f"{side} tab {i + 1} {state}: {w}x{h}, no such reference"))
                    continue
                ref = pixels(env.refs / name)
                worst = max(diff(got(x0 + x, y0 + y), ref(x, y)) for y in range(h) for x in range(w)
                            if i == current or not (sx <= x0 + x < sx + sw and sy <= y0 + y < sy + sh))
                results.append(report(worst <= 1, f"{side:6s} tab {i + 1} {state:8s} {w}x{h}: max error {worst}"))
    return results


def filled_page(env):
    """A page whose child fills it (nvidia-settings' scrolled windows) leaves the page's right and
    bottom border and shadow showing: the stack is padded by them."""
    ref = pixels(env.refs / "ref-tab-pane-edges.png")
    right_want, bottom_want = [ref(i, 0) for i in range(4)], [ref(i, 1) for i in range(4)]
    nb = Gtk.Notebook()
    for title in ("One", "Two"):
        area = Gtk.DrawingArea()
        area.connect("draw", lambda w, cr: (cr.set_source_rgb(1, 0, 1), cr.paint()))
        area.show()
        nb.append_page(area, Gtk.Label(label=title))
    nb.set_size_request(200, 100)
    px = pixels(env.render(nb, 200, 100, "tabs-filled-page"))
    a = nb.get_allocation()
    right = [px(a.width - 4 + i, a.height - 30) for i in range(4)]
    bottom = [px(100, a.height - 4 + i) for i in range(4)]
    ok = right == right_want and bottom == bottom_want
    return report(ok, f"filled page keeps its edges  right {right} (want {right_want}), bottom {bottom} (want {bottom_want})")


def run(env):
    box = Gtk.Box(spacing=10, margin=8)
    for pos in (Gtk.PositionType.TOP, Gtk.PositionType.LEFT):
        nb = Gtk.Notebook()
        nb.set_tab_pos(pos)
        for title in ("General", "Hardware", "Advanced"):
            page = Gtk.Box(margin=10)
            page.add(Gtk.Label(label=f"{title} page"))
            page.show_all()     # GtkNotebook ignores set_current_page for hidden pages
            tab = Gtk.Box(spacing=4)
            tab.add(Gtk.Label(label=title))
            if title == "Advanced":     # a close button, like gnome-terminal's tabs
                close = Gtk.Button.new_from_icon_name("window-close-symbolic", Gtk.IconSize.MENU)
                close.get_style_context().add_class("flat")
                tab.add(close)
            tab.show_all()
            nb.append_page(page, tab)
        # like gnome-terminal's "+": flat (relief none), the image added as its child
        action = Gtk.Button(relief=Gtk.ReliefStyle.NONE, focus_on_click=False)
        action.add(Gtk.Image.new_from_icon_name("list-add-symbolic", Gtk.IconSize.MENU))
        action.show_all()
        nb.set_action_widget(action, Gtk.PackType.END)
        nb.set_current_page(1)
        nb.set_size_request(260, 120)
        box.add(nb)
        if pos == Gtk.PositionType.TOP:
            nb_top, action_top = nb, action
    env.render(box, 560, 140, "tabs")
    page = nb_top.get_nth_page(nb_top.get_current_page())
    strip = page.get_allocation().y - nb_top.get_allocation().y - page.get_margin_top()
    strip_ok = report(strip <= 28, f"tab strip height             {strip}px with close/action buttons (XP: 20px with Tahoma 8pt)")
    dialog_edges, plain_edges = page_edges(env, True), page_edges(env, False)
    # show-border notebooks (dialogs) keep XP's page border; borderless ones (gnome-terminal's
    # tabs, which fill a maximised window) must not draw a grey line along the window edges
    border_ok = all(e == PAGE_BORDER for e in dialog_edges) and not any(e == PAGE_BORDER for e in plain_edges)
    border_ok = report(border_ok, f"page border only with show-border  dialog {dialog_edges}  borderless {plain_edges}")
    # the action button keeps the toolbar buttons' padding (gen_tabs' ACTION_PAD): with none its
    # hover and pressed look lay under the icon's own edge
    a = action_top.get_allocation()
    plain = Gtk.Button(relief=Gtk.ReliefStyle.NONE)
    plain.add(Gtk.Image.new_from_icon_name("list-add-symbolic", Gtk.IconSize.MENU))
    holder = Gtk.Box()
    plain.set_halign(Gtk.Align.START)
    plain.set_valign(Gtk.Align.START)
    holder.add(plain)
    env.render(holder, 60, 40, "flat-button")
    want = plain.get_allocation().width
    pad_ok = report(a.width == want and want > 16,
                    f"tab strip action button     {a.width}px wide (a flat button elsewhere: {want})")
    return [strip_ok, border_ok, filled_page(env), pad_ok] + tab_parts(env)
