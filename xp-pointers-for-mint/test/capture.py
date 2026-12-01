"""Show every pointer name in a real GTK window and dump the image X then shows.

usage (under Xvfb, with the theme and size in XSETTINGS): capture.py OUT.json NAME...

For each NAME the window's cursor is set by name (Gdk.Cursor.new_from_name, as GTK widgets
do), the pointer is warped onto it, and XFixesGetCursorImage reads back what the server has:
size, hotspot, premultiplied ARGB pixels. Then the pointer goes over a GtkEntry ("entry") and
a GtkLinkButton ("link"), whose cursors GTK picks itself. Runs under the system python3 (GTK),
which has no Pillow: compare.py checks the dump.
"""
import ctypes
import json
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402


class CursorImage(ctypes.Structure):
    _fields_ = [("x", ctypes.c_short), ("y", ctypes.c_short),
                ("width", ctypes.c_ushort), ("height", ctypes.c_ushort),
                ("xhot", ctypes.c_ushort), ("yhot", ctypes.c_ushort),
                ("cursor_serial", ctypes.c_ulong),
                ("pixels", ctypes.POINTER(ctypes.c_ulong)),   # one ARGB value per unsigned long
                ("atom", ctypes.c_ulong), ("name", ctypes.c_char_p)]


x11 = ctypes.CDLL("libX11.so.6")
xfixes = ctypes.CDLL("libXfixes.so.3")
x11.XOpenDisplay.restype = ctypes.c_void_p
x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
x11.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
x11.XFree.argtypes = [ctypes.c_void_p]
xfixes.XFixesGetCursorImage.restype = ctypes.POINTER(CursorImage)
xfixes.XFixesGetCursorImage.argtypes = [ctypes.c_void_p]
xdpy = x11.XOpenDisplay(None)


def settle(times=20):
    for _ in range(times):
        while Gtk.events_pending():
            Gtk.main_iteration()
        GLib.usleep(10000)
    Gdk.Display.get_default().sync()
    x11.XSync(xdpy, 0)


def grab():
    p = xfixes.XFixesGetCursorImage(xdpy)
    c = p.contents
    px = [c.pixels[i] & 0xFFFFFFFF for i in range(c.width * c.height)]
    out = {"w": c.width, "h": c.height, "xhot": c.xhot, "yhot": c.yhot,
           "xname": (c.name or b"").decode(), "pixels": "".join("%08x" % v for v in px)}
    x11.XFree(p)
    return out


def centre(widget):
    win = widget.get_toplevel().get_window()
    ox, oy = win.get_origin()[1:]
    a = widget.get_allocation()
    return ox + a.x + a.width // 2, oy + a.y + a.height // 2


def warp(x, y):
    seat = Gdk.Display.get_default().get_default_seat()
    seat.get_pointer().warp(Gdk.Screen.get_default(), x, y)
    settle()


def main(out, names):
    win = Gtk.Window()
    win.set_decorated(False)
    win.move(0, 0)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
    area = Gtk.EventBox()
    area.set_size_request(200, 100)
    entry = Gtk.Entry()
    link = Gtk.LinkButton.new_with_label("https://example.invalid/", "a link")
    for w in (area, entry, link):
        box.pack_start(w, False, False, 0)
    win.add(box)
    win.show_all()
    settle(50)
    display = Gdk.Display.get_default()
    shots = {}
    for name in names:
        try:
            cursor = Gdk.Cursor.new_from_name(display, name)
        except TypeError:   # PyGObject raises when the constructor returns NULL
            cursor = None
        if cursor is None:
            shots[name] = None
            continue
        area.get_window().set_cursor(cursor)
        warp(*centre(entry))          # leave and re-enter, so X applies the new cursor
        warp(*centre(area))
        shots[name] = grab()
    for label, widget in (("entry", entry), ("link", link)):
        warp(*centre(widget))
        shots[label] = grab()
    json.dump({"scale": win.get_scale_factor(), "shots": shots}, open(out, "w"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
