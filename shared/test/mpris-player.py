#!/usr/bin/env python3
"""A fake media player on the session bus (MPRIS 2: org.mpris.MediaPlayer2.xptest), playing one
track, so Cinnamon's sound applet shows its player controls. It plays nothing and accepts every
method call. Runs until killed. Needs python3-gi (Gio, GLib)."""
from gi.repository import Gio, GLib

XML = """<node>
  <interface name="org.mpris.MediaPlayer2">
    <method name="Raise"/><method name="Quit"/>
    <property name="CanQuit" type="b" access="read"/><property name="CanRaise" type="b" access="read"/>
    <property name="HasTrackList" type="b" access="read"/><property name="Identity" type="s" access="read"/>
    <property name="DesktopEntry" type="s" access="read"/>
    <property name="SupportedUriSchemes" type="as" access="read"/><property name="SupportedMimeTypes" type="as" access="read"/>
  </interface>
  <interface name="org.mpris.MediaPlayer2.Player">
    <method name="Next"/><method name="Previous"/><method name="Pause"/><method name="PlayPause"/>
    <method name="Stop"/><method name="Play"/>
    <method name="Seek"><arg direction="in" type="x"/></method>
    <method name="SetPosition"><arg direction="in" type="o"/><arg direction="in" type="x"/></method>
    <method name="OpenUri"><arg direction="in" type="s"/></method>
    <signal name="Seeked"><arg type="x"/></signal>
    <property name="PlaybackStatus" type="s" access="read"/><property name="LoopStatus" type="s" access="readwrite"/>
    <property name="Rate" type="d" access="readwrite"/><property name="Shuffle" type="b" access="readwrite"/>
    <property name="Metadata" type="a{sv}" access="read"/><property name="Volume" type="d" access="readwrite"/>
    <property name="Position" type="x" access="read"/>
    <property name="MinimumRate" type="d" access="read"/><property name="MaximumRate" type="d" access="read"/>
    <property name="CanGoNext" type="b" access="read"/><property name="CanGoPrevious" type="b" access="read"/>
    <property name="CanPlay" type="b" access="read"/><property name="CanPause" type="b" access="read"/>
    <property name="CanSeek" type="b" access="read"/><property name="CanControl" type="b" access="read"/>
  </interface>
</node>"""

V = GLib.Variant
PROPS = {
    "CanQuit": V("b", True), "CanRaise": V("b", True), "HasTrackList": V("b", False),
    "Identity": V("s", "Test Player"), "DesktopEntry": V("s", ""),
    "SupportedUriSchemes": V("as", []), "SupportedMimeTypes": V("as", []),
    "PlaybackStatus": V("s", "Playing"), "LoopStatus": V("s", "None"), "Rate": V("d", 1.0),
    "Shuffle": V("b", False), "Volume": V("d", 0.6), "Position": V("x", 75_000_000),
    "MinimumRate": V("d", 1.0), "MaximumRate": V("d", 1.0),
    "Metadata": V("a{sv}", {"mpris:trackid": V("o", "/org/mpris/MediaPlayer2/Track/1"),
                            "mpris:length": V("x", 200_000_000),
                            "xesam:title": V("s", "A Test Track"), "xesam:artist": V("as", ["The Test Artists"]),
                            "xesam:album": V("s", "Test Album")}),
    **{k: V("b", True) for k in ("CanGoNext", "CanGoPrevious", "CanPlay", "CanPause", "CanSeek", "CanControl")},
}


def on_bus(conn, _name):
    for iface in Gio.DBusNodeInfo.new_for_xml(XML).interfaces:
        conn.register_object("/org/mpris/MediaPlayer2", iface,
                             lambda c, s, p, i, m, a, inv: inv.return_value(None),
                             lambda c, s, p, i, prop: PROPS[prop],
                             lambda c, s, p, i, prop, value: True)


Gio.bus_own_name(Gio.BusType.SESSION, "org.mpris.MediaPlayer2.xptest", Gio.BusNameOwnerFlags.NONE, on_bus, None, None)
GLib.MainLoop().run()
