#!/bin/bash
# Run Cinnamon on Xvfb with a theme's desktop theme, an XP-like panel (menu, Quick Launch,
# window list, tray, clock), two windows, the second focused, its title cut, and two tray icons;
# screenshot the screen. Each theme's test/cinnamon-shot.sh calls it with THEME_DIR (the built
# theme) and PANEL_H (the panel height its README asks for).
# usage: THEME_DIR=DIR [PANEL_H=30] [MENU_ICON=18] [SCALE=2] cinnamon-shot.sh OUT.png [STATE]   STATE: normal (default) | hover-start | hover-launcher | crowded | drag | menu-open | attention | dialog | run-dialog | end-session | password-dialog | lock-screen (Cinnamon 6.8+) | restart-osd | alt-tab | panel-menu | tooltip | notification | volume-osd | badge | calendar | menu-slider | workspace-osd | resize-popup | menu-checks | sound-devices | sound-player | audio-chooser (Cinnamon 6.6) | calendar-events | progress | alt-tab-STYLE | crowded-alt-tab
#   (alt-tab-STYLE: Alt-Tab in another switcher style, + written -: icons, thumbnails, icons-preview, preview, coverflow, timeline)
# SCALE (1, 2 or 3): Cinnamon's UI scale, on a SCREEN (default 1024x768, logical pixels) x SCALE screen; other
#   sizes only for crowded-alt-tab (the other states click at 1024x768 places). WINDOWS: crowded-alt-tab's windows (30).
# Needs: cinnamon xvfb imagemagick xdotool x11-utils dbus (system bus started if missing; sudo); the sound-* states
# pulseaudio pulseaudio-utils, calendar-events evolution-data-server gir1.2-ecal-2.0 gir1.2-edataserver-1.2.
set -euo pipefail
OUT=$(realpath -m "$1"); STATE=${2:-normal}; export SCALE=${SCALE:-1} PANEL_H=${PANEL_H:-30} MENU_ICON=${MENU_ICON:-18}
THEME=$(realpath "${THEME_DIR:?THEME_DIR: the built theme}"); NAME=$(basename "$THEME")
[ -f "$THEME/cinnamon/cinnamon.css" ] || { echo "build first: no $THEME/cinnamon" >&2; exit 1; }
rm -f "$OUT"   # the session's status is lost in the log filter below: no shot is the failure
HOMEDIR=$(mktemp -d); trap 'rm -rf "$HOMEDIR"' EXIT
mkdir -p "$HOMEDIR/.local/share/themes" "$HOMEDIR/.config/cinnamon/spices"
ln -s "$THEME" "$HOMEDIR/.local/share/themes/$NAME"
# applet settings: each applet's schema with its defaults, plus the README's settings
spice() {   # uuid id key=json...
  local uuid=$1 id=$2; shift 2
  mkdir -p "$HOMEDIR/.config/cinnamon/spices/$uuid"
  python3 - "/usr/share/cinnamon/applets/$uuid/settings-schema.json" "$HOMEDIR/.config/cinnamon/spices/$uuid/$id.json" "$@" <<'EOF'
import hashlib, json, os, sys
raw = open(sys.argv[1]).read()
schema = json.loads(raw)
# the schema's checksum, as Cinnamon stores it: the file is then loaded as a user's saved settings,
# not "upgraded" (its upgrade resets a spin button set to its minimum, menu-icon-size 16, to the
# default: settings.js's _checkSanity wants min < value < max)
md5 = hashlib.md5(raw.encode()).hexdigest()
override = os.path.join(os.path.dirname(sys.argv[1]), "settings-override.json")
if os.path.exists(override):
    md5 += hashlib.md5(open(override).read().encode()).hexdigest()
schema["__md5__"] = md5
for k, v in schema.items():
    if isinstance(v, dict) and "default" in v:
        v["value"] = v["default"]
for kv in sys.argv[3:]:
    k, v = kv.split("=", 1)
    schema[k]["value"] = json.loads(v)
json.dump(schema, open(sys.argv[2], "w"))
EOF
}
spice menu@cinnamon.org 0 menu-custom=true 'menu-icon="cinnamon-symbolic"' menu-icon-size=$MENU_ICON 'menu-label=""' 'system-position="search"'
spice panel-launchers@cinnamon.org 5 'launcherList=["firefox-esr.desktop", "nemo.desktop"]'   # Quick Launch
spice window-list@cinnamon.org 1   # its default button width, 150 + the 10px padding: XP's 160
# a system bus (a dead one leaves its socket and pid file behind: ask it, and restart it if it doesn't answer)
dbus-send --system --print-reply --dest=org.freedesktop.DBus / org.freedesktop.DBus.GetId >/dev/null 2>&1 \
  || { sudo mkdir -p /run/dbus; sudo rm -f /run/dbus/pid /run/dbus/system_bus_socket; sudo dbus-daemon --system --fork; }

SCREEN=${SCREEN:-1024x768}
# a free display, so shots can run side by side: Xvfb picks it and writes its number once it listens
Xvfb -displayfd 3 -screen 0 $((${SCREEN%x*} * SCALE))x$((${SCREEN#*x} * SCALE))x24 +extension GLX 3>"$HOMEDIR/display" >/dev/null 2>&1 &
XVFB=$!
trap 'kill $XVFB 2>/dev/null; rm -rf "$HOMEDIR"' EXIT
for _ in $(seq 200); do [ -s "$HOMEDIR/display" ] && break; sleep 0.05; done
DISP=:$(cat "$HOMEDIR/display")
for _ in $(seq 100); do xdpyinfo -display $DISP >/dev/null 2>&1 && break; sleep 0.05; done
export DISPLAY=$DISP HOME=$HOMEDIR XDG_CONFIG_HOME=$HOMEDIR/.config XDG_DATA_HOME=$HOMEDIR/.local/share \
       XDG_CACHE_HOME=$HOMEDIR/.cache LIBGL_ALWAYS_SOFTWARE=1 XDG_SESSION_TYPE=x11 XDG_CURRENT_DESKTOP=X-Cinnamon \
       GTK_THEME=$NAME NAME STATE OUT CINNAMON_2D=1   # software rendering by choice: Cinnamon 6.8 warns about drivers otherwise (6.6 ignores it)
export SHARED=$(dirname "$(realpath "$0")")

# The session: no fixed sleeps; each step waits until Cinnamon (asked through org.Cinnamon.Eval)
# shows what the next one needs.
cat > "$HOMEDIR/session.sh" <<'SESSION'
FIND='function find(c) { let r = []; (function w(a) { if (a.has_style_class_name && a.has_style_class_name(c)) r.push(a); for (let ch of a.get_children()) w(ch); })(global.stage); return r; }
function trayIcons() { let r = []; (function w(a) { if (a instanceof imports.gi.Cinnamon.TrayIcon && a.visible && a.opacity == 255) r.push(a); for (let ch of a.get_children()) w(ch); })(global.stage); return r.length; }
function items() { return find("window-list-item-box").filter(a => a.visible); }
function switcherItems() { /* Cinnamon 6.8 adds a hidden sliding highlight, also an item-box:selected */ return find("item-box").filter(b => b.visible); }
function windowList() { return imports.ui.appletManager.getRunningInstancesForUuid("window-list@cinnamon.org")[0]; }
function centre(a) { let [x, y] = a.get_transformed_position(); return Math.round(x + a.width / 2) + " " + Math.round(y + a.height / 2); }'
eval_js() { gdbus call --session --dest org.Cinnamon --object-path /org/Cinnamon --method org.Cinnamon.Eval "$FIND
$1" 2>/dev/null; }
wait_js() {   # JS condition [what]: poll until true, up to 30s
  for _ in $(seq 600); do [ "$(eval_js "$1")" = "(true, 'true')" ] && return; sleep 0.05; done
  echo "cinnamon-shot: timed out waiting for ${2:-$1}" >&2; exit 1
}
gsettings set org.cinnamon.desktop.interface scaling-factor $SCALE
gsettings set org.cinnamon panels-height "[\"1:$PANEL_H\"]"
gsettings set org.cinnamon panels-enabled '["1:0:bottom"]'
APPLETS='"panel1:left:0:menu@cinnamon.org:0", "panel1:left:1:panel-launchers@cinnamon.org:5", "panel1:left:2:window-list@cinnamon.org:1", "panel1:right:0:systray@cinnamon.org:2", "panel1:right:1:calendar@cinnamon.org:3"'
case "$STATE" in sound-*)   # a sound server with two outputs and a microphone (fakes), and the sound applet
  export XDG_RUNTIME_DIR=$HOME/run; mkdir -p -m 700 "$XDG_RUNTIME_DIR"
  pulseaudio -n --daemonize=yes --exit-idle-time=-1 --use-pid-file=no -L module-native-protocol-unix \
    -L "module-null-sink sink_name=speakers sink_properties=device.description=Speakers" \
    -L "module-null-sink sink_name=headphones sink_properties=device.description=Headphones" \
    -L "module-null-source source_name=mic description=Microphone"
  for _ in $(seq 600); do [ "$(pactl list short sinks 2>/dev/null | wc -l)" = 2 ] && break; sleep 0.05; done
  APPLETS="$APPLETS, \"panel1:right:2:sound@cinnamon.org:4\""
  if [ "$STATE" = sound-player ]; then python3 "$SHARED/mpris-player.py" & fi ;;
esac
case "$STATE" in calendar-events)   # today's events in the local calendar (evolution-data-server's own):
  # one past, one in 10 minutes (Cinnamon's "soon" countdown), one later, one all day
  mkdir -p "$XDG_DATA_HOME/evolution/calendar/system"
  python3 - "$XDG_DATA_HOME/evolution/calendar/system/calendar.ics" <<'ICS'
import datetime, sys
now = datetime.datetime.now().replace(second=0, microsecond=0)
day = now.replace(hour=0, minute=0)
f = lambda t: t.strftime("%Y%m%dT%H%M%S")
def clamp(t):   # within today (a run near midnight keeps its events on the day shown)
    return min(max(t, day), day + datetime.timedelta(hours=23, minutes=59))
ev = [("Past meeting", clamp(now - datetime.timedelta(hours=2)), 30), ("Soon meeting", clamp(now + datetime.timedelta(minutes=10)), 30),
      ("Later meeting", clamp(now + datetime.timedelta(hours=3)), 60)]
out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//xp-for-mint//test//EN"]
for i, (name, start, mins) in enumerate(ev):
    out += ["BEGIN:VEVENT", f"UID:xptest-{i}", f"DTSTAMP:{f(now)}", f"DTSTART:{f(start)}",
            f"DTEND:{f(start + datetime.timedelta(minutes=mins))}", f"SUMMARY:{name}", "END:VEVENT"]
out += ["BEGIN:VEVENT", "UID:xptest-allday", f"DTSTAMP:{f(now)}", f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
        f"DTEND;VALUE=DATE:{day + datetime.timedelta(days=1):%Y%m%d}", "SUMMARY:All-day event", "END:VEVENT", "END:VCALENDAR"]
open(sys.argv[1], "w").write("\r\n".join(out) + "\r\n")
ICS
  # evolution-data-server's source registry and calendar factory (the applet waits for the factory's name)
  for n in Sources5 Calendar8; do
    gdbus call --session --dest org.gnome.evolution.dataserver.$n --object-path / --method org.freedesktop.DBus.Peer.Ping >/dev/null
  done
  # Cinnamon 6.8 reads calendar events from Clockenstein unless told otherwise (6.6 has only EDS)
  if gsettings range org.cinnamon calendar-backend >/dev/null 2>&1; then gsettings set org.cinnamon calendar-backend eds; fi ;;
esac
case "$STATE" in alt-tab-*) s=${STATE#alt-tab-}; gsettings set org.cinnamon alttab-switcher-style "${s//-/+}" ;; esac
gsettings set org.cinnamon enabled-applets "[$APPLETS]"
gsettings set org.cinnamon panel-zone-icon-sizes '[{"panelId": 1, "left": 16, "center": 0, "right": 16}]'   # XP: 16px icons
gsettings set org.cinnamon.theme name "$NAME"
gsettings set org.cinnamon development-tools true
gsettings set org.cinnamon.desktop.interface clock-use-24h false
cinnamon --replace > "$HOME/cinnamon.log" 2>&1 &
wait_js 'find("menu-cinnamon-org-applet").length == 1 && find("launcher").length == 2 && find("window-list-box").length == 1 && find("calendar-cinnamon-org-applet").length == 1' "the panel"
# start-up over (RUNNING): until then Cinnamon 6.8's start-up cover swallows every click and key
wait_js 'let M = imports.ui.main; M.runState == M.RunState.RUNNING' "Cinnamon's start-up"
n=0
for t in "untitled - Paint" "Untitled - Notepad, a title too long for its button"; do
  python3 -c '
import gi, sys; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk
w = Gtk.Window(title=sys.argv[1]); w.set_default_size(500, 400); w.move(100, 100); w.set_icon_name("text-editor"); w.connect("destroy", Gtk.main_quit); w.show_all(); Gtk.main()' "$t" &
  n=$((n + 1))
  wait_js "items().length == $n && items()[$n - 1].has_style_pseudo_class(\"focus\")" "window $n"
done
python3 -c '
import gi, warnings; warnings.simplefilter("ignore"); gi.require_version("Gtk", "3.0"); from gi.repository import Gtk
icons = [Gtk.StatusIcon.new_from_icon_name(n) for n in ("dialog-information", "dialog-warning")]; Gtk.main()' &   # two tray icons
wait_js 'trayIcons() == 2' "the tray icons (they fade in after 1.4s)"
at() {   # an actor's centre (JS expression), device pixels: "x y"
  eval_js "centre($1)" | sed "s/^(true, '\"//; s/\"')\$//"
}
hover() {   # Cinnamon notices the pointer only once it moves over the panel
  set -- $(at 'find("menu-cinnamon-org-applet")[0]')
  for _ in $(seq 50); do
    xdotool mousemove $(($1 - 5 * SCALE)) $(($2 - 2 * SCALE)) mousemove $1 $2
    for _ in 1 2 3 4; do [ "$(eval_js 'find("menu-cinnamon-org-applet")[0].has_style_pseudo_class("hover")')" = "(true, 'true')" ] && return; sleep 0.05; done
  done
  echo "cinnamon-shot: no hover" >&2; exit 1
}
open_menu() {   # x y button (device pixels): click there until a menu is open. Cinnamon 6.8 can close the
  # session's first menu on the release of the click that opened it (Clutter's pointer actor left on the
  # stage, outside the menu): then the next click opens it
  for _ in 1 2 3 4 5; do
    xdotool mousemove $(($1 - 2 * SCALE)) $(($2 - SCALE)) mousemove $1 $2 click $3
    for _ in $(seq 20); do [ "$(eval_js 'find("popup-menu-content").some(m => m.get_paint_visibility())')" = "(true, 'true')" ] && return; sleep 0.05; done
  done
}
# the picture of a dragged window button: a clone of it on the stage's UI group
DRAGGED='let d = imports.ui.main.uiGroup.get_children().filter(a => a instanceof imports.gi.Clutter.Clone && a.source == global._xpDrag)'
case "$STATE" in
  hover-start) hover ;;
  hover-launcher)   # the second Quick Launch button
    set -- $(at 'find("launcher")[1]')
    for _ in $(seq 50); do
      xdotool mousemove $(($1 - 5 * SCALE)) $(($2 - 2 * SCALE)) mousemove $1 $2
      [ "$(eval_js 'find("launcher")[1].has_style_pseudo_class("hover")')" = "(true, 'true')" ] && break; sleep 0.05
    done ;;
  crowded)   # six more windows: Cinnamon narrows the buttons (XP keeps their edges and stretches the middle)
    for t in w3 w4 w5 w6 w7 w8; do
      python3 -c '
import gi, sys; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk
w = Gtk.Window(title=sys.argv[1]); w.set_default_size(300, 200); w.set_icon_name("text-editor"); w.connect("destroy", Gtk.main_quit); w.show_all(); Gtk.main()' "$t" &
    done
    wait_js 'items().length == 8 && items()[7].has_style_pseudo_class("focus")' "8 windows"
    xdotool mousemove $((600 * SCALE)) $((300 * SCALE)) ;;
  drag)   # the focused window's button dragged 200px right, onto the bare taskbar, and held there
    set -- $(at 'items()[1]')
    for _ in $(seq 50); do
      xdotool mousemove $(($1 - 5 * SCALE)) $(($2 - 2 * SCALE)) mousemove $1 $2
      [ "$(eval_js 'items()[1].has_style_pseudo_class("hover")')" = "(true, 'true')" ] && break; sleep 0.05
    done
    eval_js 'global._xpDrag = items()[1]; global._xpDragX = global._xpDrag.get_transformed_position()[0]; true' >/dev/null
    # begun inside the button: begun outside it, Cinnamon centres the picture on the pointer, maybe at a half pixel
    xdotool mousedown 1 mousemove $(($1 + 20 * SCALE)) $2
    wait_js "$DRAGGED; d.length == 1" "the drag's start"
    xdotool mousemove $(($1 + 220 * SCALE)) $2
    wait_js "$DRAGGED"'; d.length == 1 && Math.round(d[0].x - global._xpDragX) == '$((200 * SCALE))' && !global._xpDrag.visible && find("drag-placeholder").length == 1' "the drag" ;;
  menu-open) hover; xdotool click 1
    wait_js 'find("menu-cinnamon-org-applet")[0].has_style_pseudo_class("checked")' "the menu" ;;
  attention)   # through Muffin itself; the window list flashes it 5 times and ends lit
    eval_js 'for (let a of global.get_window_actors()) if (a.meta_window.get_title() == "untitled - Paint") a.meta_window.set_demands_attention(); true' >/dev/null
    wait_js 'items()[0].has_style_class_name("window-list-item-demands-attention") && windowList()._windows.every(w => !w._flashTimer)' "the flashing" ;;
  badge)   # a window button's notification count (set here as Cinnamon does for an app's notifications)
    xdotool mousemove $((600 * SCALE)) $((300 * SCALE))
    eval_js 'for (let w of windowList()._windows) { w.notificationsBadgeLabel.text = "2"; w.notificationsBadge.show(); w.actor.queue_relayout(); } true' >/dev/null
    wait_js 'windowList()._windows.every(w => w.notificationsBadge.visible && w.notificationsBadge.width > 0)' "the badges" ;;
  progress)   # windows' progress (an app's _NET_WM_XAPP_PROGRESS, as Nemo's copies): the first at 40%, the focused one at 70%
    xdotool mousemove $((600 * SCALE)) $((300 * SCALE))
    xprop -id "$(xdotool search --name '^untitled - Paint$' | head -1)" -f _NET_WM_XAPP_PROGRESS 32c -set _NET_WM_XAPP_PROGRESS 40
    xprop -id "$(xdotool search --name '^Untitled - Notepad' | head -1)" -f _NET_WM_XAPP_PROGRESS 32c -set _NET_WM_XAPP_PROGRESS 70
    wait_js 'windowList()._windows.every(w => w.progressOverlay.visible)' "the progress" ;;
  calendar)   # the clock's popup (the calendar applet), opened by a click
    open_menu $((992 * SCALE)) $((753 * SCALE)) 1
    wait_js 'find("calendar").some(c => c.get_paint_visibility()) && find("popup-menu-content").some(m => m.get_paint_visibility() && m.get_parent().opacity == 255)' "the calendar"
    xdotool mousemove $((600 * SCALE)) $((100 * SCALE)) ;;
  menu-slider)   # a slider in an applet menu (as the sound applet's volume): the panel menu with one added, at 60%
    open_menu $((705 * SCALE)) $((753 * SCALE)) 3
    wait_js 'find("popup-menu-content").some(m => m.get_paint_visibility() && m.get_parent().opacity == 255)' "the menu"
    eval_js 'let m = imports.ui.main.panelManager.panels.filter(p => p)[0]._context_menu; global._xpSlider = new imports.ui.popupMenu.PopupSliderMenuItem(0.6); m.addMenuItem(global._xpSlider, 0); true' >/dev/null
    wait_js 'find("popup-slider-menu-item").some(s => s.get_paint_visibility() && s.width > 0)' "the slider"
    xdotool mousemove $((600 * SCALE)) $((100 * SCALE)) ;;
  panel-menu)   # the panel's context menu (an applet menu: items, separators, a submenu), opened by a right-click
    open_menu $((705 * SCALE)) $((753 * SCALE)) 3
    wait_js 'find("popup-menu-content").some(m => m.get_paint_visibility() && m.get_parent().opacity == 255)' "the menu"
    # the pointer on an item (its place from the menu: the fifth item's middle)
    xy=$(eval_js 'let i = find("popup-menu-item").filter(a => a.get_paint_visibility() && a.reactive)[3]; let [x, y] = i.get_transformed_position(); Math.round(x + i.width / 2) + " " + Math.round(y + i.height / 2)' | sed "s/^(true, '\"//; s/\"')\$//")
    set -- $xy
    for _ in $(seq 50); do
      xdotool mousemove $(($1 - 3)) $2 mousemove $1 $2
      [ "$(eval_js 'find("popup-menu-item").some(i => i.get_paint_visibility() && i.has_style_pseudo_class("active"))')" = "(true, 'true')" ] && break; sleep 0.05
    done ;;
  tooltip)   # a Quick Launch button's tooltip
    # (each pointer motion restarts its 300ms timer: move, then wait)
    set -- $(at 'find("launcher")[1]')
    xdotool mousemove $(($1 - 5 * SCALE)) $(($2 - 2 * SCALE)) mousemove $1 $2
    wait_js 'let t = []; (function w(a) { if (a.get_name && a.get_name() == "Tooltip" && a.visible && a.opacity == 255) t.push(a); for (let c of a.get_children()) w(c); })(global.stage); t.length > 0' "the tooltip" ;;
  notification)   # Main.notify, as an app's notify-send
    xdotool mousemove $((600 * SCALE)) $((300 * SCALE))
    eval_js 'imports.ui.main.notify("Updates are available", "Click here to see the list of updates and install them."); true' >/dev/null
    wait_js 'let n = []; (function w(a) { if (a.get_name && a.get_name() == "notification" && a.get_paint_visibility()) n.push(a); for (let c of a.get_children()) w(c); })(global.stage); n.length > 0 && imports.ui.main.messageTray._notificationState == imports.ui.messageTray.State.SHOWN' "the notification" ;;
  workspace-osd)   # the workspace OSD (as on switching workspace)
    xdotool mousemove $((600 * SCALE)) $((300 * SCALE))
    # (its hide timer stopped: under load it could be gone before the shot)
    eval_js 'let o = global._xpOsd = new imports.ui.workspaceOsd.WorkspaceOsd(0); o.display(0, "Workspace 1"); imports.gi.GLib.source_remove(o._timeoutId); o._timeoutId = 0; true' >/dev/null
    wait_js 'find("workspace-switch-osd").some(o => o.get_paint_visibility() && o.width > 0 && o.opacity == 255 && o.get_parent().opacity == 255)' "the OSD" ;;
  resize-popup)   # the size Muffin shows while a terminal-like window is resized (its show-resize-popup signal)
    xdotool mousemove $((600 * SCALE)) $((300 * SCALE))
    eval_js 'let r = new imports.gi.Meta.Rectangle({ x: 200, y: 150, width: 400, height: 300 }); global._xpOsd = new imports.ui.windowManager.ResizePopup(); global._xpOsd.set(r, 80, 24); true' >/dev/null
    wait_js 'find("resize-popup").some(o => o.get_paint_visibility() && o.width > 0)' "the popup" ;;
  menu-checks)   # check boxes and radio buttons in an applet menu, off and on: four items added to the panel menu
    open_menu $((705 * SCALE)) $((753 * SCALE)) 3
    wait_js 'find("popup-menu-content").some(m => m.get_paint_visibility() && m.get_parent().opacity == 255)' "the menu"
    eval_js 'let pm = imports.ui.popupMenu; let m = imports.ui.main.panelManager.panels.filter(p => p)[0]._context_menu;
      [["Check off", pm.OrnamentType.CHECK, false], ["Check on", pm.OrnamentType.CHECK, true], ["Radio off", pm.OrnamentType.DOT, false], ["Radio on", pm.OrnamentType.DOT, true]]
        .forEach(([l, t, v], i) => { let it = new pm.PopupMenuItem(l); it.setOrnament(t, v); m.addMenuItem(it, i); }); true' >/dev/null
    wait_js 'find("radiobutton").filter(r => r.get_paint_visibility()).length == 2' "the items"
    xdotool mousemove $((600 * SCALE)) $((100 * SCALE)) ;;
  volume-osd)   # the volume OSD (the media keys), at 60%
    xdotool mousemove $((600 * SCALE)) $((300 * SCALE))
    eval_js 'imports.ui.main.osdWindowManager.show(-1, imports.gi.Gio.Icon.new_for_string("audio-volume-medium-symbolic"), null, 60);
      for (let o of imports.ui.main.osdWindowManager._osdWindows) if (o && o._hideTimeoutId) { imports.gi.GLib.source_remove(o._hideTimeoutId); o._hideTimeoutId = 0; } true' >/dev/null   # (kept shown, as the workspace OSD)
    wait_js 'find("media-keys-osd").some(o => o.get_paint_visibility() && o.opacity == 255 && o.get_parent().opacity == 255)' "the OSD" ;;
  alt-tab)   # Cinnamon's window switcher (its default style, icons+thumbnails: the selected window's
    # thumbnail fades in below), Alt held after one Tab
    xdotool mousemove $((600 * SCALE)) $((100 * SCALE)) keydown alt key Tab
    wait_js 'find("switcher-list").length == 2 && switcherItems().some(b => b.has_style_pseudo_class("selected")) && find("switcher-list").every(l => l.opacity == 255 && l.get_parent().opacity == 255)' "the switcher" ;;
  restart-osd)   # the message Cinnamon shows while it restarts (Main.restartCinnamon's InfoOSD)
    xdotool mousemove $((600 * SCALE)) $((100 * SCALE))
    eval_js 'let o = global._xpOsd = new imports.ui.modalDialog.InfoOSD("Restarting Cinnamon..."); o.actor.add_style_class_name("restart-osd"); o.show(); true' >/dev/null
    wait_js 'global._xpOsd.actor.opacity == 255' "the message" ;;
  lock-screen)   # Cinnamon 6.8's own lock screen (the internal screensaver, its default), woken: the unlock
    # dialog, with a user picture (a plain tile: the session's user has none; AccountsService's isn't asked)
    # and a name; PAM isn't asked (the dialog would close if its helper failed), its prompt and an error are given by hand.
    [ "$(eval_js '!!imports.ui.screensaver')" = "(true, 'true')" ] || { echo "cinnamon-shot: lock-screen needs Cinnamon 6.8 or later" >&2; exit 1; }
    convert -size 96x96 gradient:'#3070c0-#c0e0a0' "$HOME/face.png"
    eval_js 'let s = find("screen-shield")[0]; s._dialog.initializePam = () => true; s.lock(true); true' >/dev/null
    wait_js 'find("screen-shield")[0].isLocked()' "the lock"
    eval_js "let s = find(\"screen-shield\")[0], u = s._dialog._userWidget; u._avatar._user = { get_icon_file: () => \"$HOME/face.png\" }; u._avatar.update(); u._label.text = \"Test User\"; s.showUnlockDialog(); s._dialog._onAuthPrompt(null, \"Password:\"); s._dialog._onAuthError(null, \"Incorrect password\"); true" >/dev/null
    wait_js 'let d = find("screen-shield")[0]._dialog; d.visible && d.opacity == 255' "the unlock dialog" ;;
  dialog|run-dialog|end-session|password-dialog|audio-chooser)   # Cinnamon's own modal dialogs: a confirmation (as when emptying the
    # trash), the Run dialog, the shut-down dialog (filled in here as cinnamon-session would)
    xdotool mousemove $((600 * SCALE)) $((100 * SCALE))
    if [ "$STATE" = dialog ]; then
      eval_js 'global._xpDialog = new imports.ui.modalDialog.ConfirmDialog("Do you want to empty the Trash? All items in it will be permanently deleted.", () => {}); global._xpDialog.open(); true' >/dev/null
    elif [ "$STATE" = password-dialog ]; then   # polkit's: Cinnamon's AuthenticationDialog, as an app asking for admin rights
      eval_js 'global._xpDialog = new imports.ui.polkitAuthenticationAgent.AuthenticationDialog("org.example.test", "Authentication is required to change the system settings.", "cookie", [imports.gi.GLib.get_user_name()]); global._xpDialog._passwordEntry.show(); global._xpDialog.open(); true' >/dev/null
    elif [ "$STATE" = audio-chooser ]; then   # as when a headset is plugged in (cinnamon-settings-daemon's call): headphones, headset, microphone
      [ "$(eval_js '!!imports.ui.audioDeviceSelection')" = "(true, 'true')" ] || { echo "cinnamon-shot: audio-chooser needs Cinnamon 6.6 (6.8 has no such dialog)" >&2; exit 1; }
      gdbus call --session --dest org.Cinnamon.AudioDeviceSelection --object-path /org/Cinnamon/AudioDeviceSelection \
        --method org.Cinnamon.AudioDeviceSelection.Open "['headphones', 'headset', 'microphone']" >/dev/null
      wait_js 'find("audio-device-selection-dialog").length == 1' "the chooser"
      eval_js 'let d = find("audio-device-selection-dialog")[0]; while (d && !(d instanceof imports.ui.modalDialog.ModalDialog)) d = d.get_parent(); global._xpDialog = d; !!d' >/dev/null
    elif [ "$STATE" = end-session ]; then
      eval_js 'let d = global._xpDialog = new imports.ui.endSessionDialog.EndSessionDialog(1); d._capabilities_cancellable.cancel();
        d._getCapabilities([[true, true, true, false, true, true, true]], null); d._messageDialogContent.description = `The system will shut down automatically in 60 seconds.`; d.open(); true' >/dev/null
    else
      eval_js 'global._xpDialog = imports.ui.main.getRunDialog(); global._xpDialog.open(); true' >/dev/null
    fi
    wait_js 'global._xpDialog.state == imports.ui.modalDialog.State.OPENED' "the dialog" ;;
  sound-devices)   # the sound applet's right-click menu, its output devices shown (Cinnamon lists them when there are two)
    wait_js 'let a = imports.ui.appletManager.getRunningInstancesForUuid("sound@cinnamon.org")[0]; a && a._selectOutputDeviceItem.actor.visible' "the sound devices"
    set -- $(at 'find("applet-box").filter(b => b._applet && b._applet._uuid == "sound@cinnamon.org")[0]')
    open_menu $1 $2 3
    wait_js 'find("popup-menu-content").some(m => m.get_paint_visibility() && m.get_parent().opacity == 255)' "the menu"
    eval_js 'imports.ui.appletManager.getRunningInstancesForUuid("sound@cinnamon.org")[0]._selectOutputDeviceItem.menu.open(false); true' >/dev/null
    wait_js 'imports.ui.appletManager.getRunningInstancesForUuid("sound@cinnamon.org")[0]._selectOutputDeviceItem.menu._getMenuItems().filter(i => i.actor.get_paint_visibility() && i.actor.height > 0).length == 2' "the devices" ;;
  sound-player)   # the sound applet's menu with a (fake) media player playing; the pointer on its play/pause button
    wait_js 'let a = imports.ui.appletManager.getRunningInstancesForUuid("sound@cinnamon.org")[0]; a && Object.keys(a._players).length == 1' "the player"
    set -- $(at 'find("applet-box").filter(b => b._applet && b._applet._uuid == "sound@cinnamon.org")[0]')
    open_menu $1 $2 1
    wait_js 'find("sound-player").some(p => p.get_paint_visibility()) && find("popup-menu-content").some(m => m.get_paint_visibility() && m.get_parent().opacity == 255)' "the player controls"
    PLAY='(function () { let r = []; (function w(a) { if (a instanceof imports.gi.St.Button && a.get_paint_visibility() && a.reactive && !a.has_style_pseudo_class("insensitive")) r.push(a); for (let c of a.get_children()) w(c); })(find("sound-player").filter(p => p.get_paint_visibility())[0]); return r.filter(b => b.width < 60 * global.ui_scale)[2]; })()'
    set -- $(at "$PLAY")
    for _ in $(seq 50); do
      xdotool mousemove $(($1 - 2 * SCALE)) $2 mousemove $1 $2
      [ "$(eval_js "$PLAY.has_style_pseudo_class(\"hover\")")" = "(true, 'true')" ] && break; sleep 0.05
    done ;;
  calendar-events)   # the calendar's popup with today's events
    open_menu $((992 * SCALE)) $((753 * SCALE)) 1
    wait_js 'find("calendar-event-button").filter(b => b.get_paint_visibility()).length == 4 && find("popup-menu-content").some(m => m.get_paint_visibility() && m.get_parent().opacity == 255)' "the events"
    xdotool mousemove $((600 * SCALE)) $((100 * SCALE)) ;;
  crowded-alt-tab)   # Alt-Tab with WINDOWS windows (more than fit across the screen), tabbed to the last: the list scrolled,
    # with its arrows (and Cinnamon's scroll fades, which lay over the frame) at both ends
    WINDOWS=${WINDOWS:-30}
    for t in $(seq 3 "$WINDOWS"); do
      python3 -c '
import gi, sys; gi.require_version("Gtk", "3.0"); from gi.repository import Gtk
w = Gtk.Window(title=sys.argv[1]); w.set_default_size(300, 200); w.set_icon_name("text-editor"); w.connect("destroy", Gtk.main_quit); w.show_all(); Gtk.main()' "w$t" &
    done
    wait_js "items().length == $WINDOWS" "$WINDOWS windows"
    xdotool mousemove $((600 * SCALE)) $((100 * SCALE))
    for _ in 1 2 3 4 5; do   # Alt-Tab can be lost while the windows are still being mapped and focused: again
      xdotool keydown alt key Tab
      for _ in $(seq 40); do [ "$(eval_js 'find("switcher-list").length > 0')" = "(true, 'true')" ] && break 2; sleep 0.05; done
      xdotool keyup alt
    done
    wait_js 'switcherItems().some(b => b.has_style_pseudo_class("selected")) && find("switcher-list").every(l => l.opacity == 255 && l.get_parent().opacity == 255)' "the switcher"
    xdotool key --delay 150 --repeat $((WINDOWS - 2)) Tab
    wait_js 'switcherItems()['$((WINDOWS - 1))'].has_style_pseudo_class("selected") && !find("switcher-list-item-container")[0].get_transition("anchor-x") && find("switcher-list").length == 2' "the scrolled list" ;;
  alt-tab-*)   # Alt-Tab in another style (set before Cinnamon started), Alt held after one Tab
    xdotool mousemove $((600 * SCALE)) $((100 * SCALE)) keydown alt key Tab
    wait_js 'let l = find("switcher-list"); let b = switcherItems(); l.length > 0 && l.every(x => x.opacity == 255 && x.get_parent().opacity == 255) && (b.length == 0 || b.some(x => x.has_style_pseudo_class("selected")))' "the switcher" ;;
  *) xdotool mousemove $((600 * SCALE)) $((300 * SCALE)) ;;
esac
sleep 0.3   # the last repaint (and the default theme's 100ms transitions)
import -window root "$OUT"
[ -z "${EVAL:-}" ] || eval_js "$EVAL" >&2
# the start menu's sidebar and main box (menu-open), device pixels: x,y+width x height each
[ "$STATE" != menu-open ] || eval_js 'find("appmenu-sidebar").concat(find("appmenu-main-box")).map(a => { let [x, y] = a.get_transformed_position(); return Math.round(x) + "," + Math.round(y) + "+" + a.width + "x" + a.height; }).join(" ")' \
  | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.menu"
# its scroll bar and thumb (menu-open), device pixels: x,y+width x height each, then the thumb's unrounded length
[ "$STATE" != menu-open ] || eval_js 'let r = [], len = []; (function w(a) { if (((a instanceof imports.gi.St.ScrollBar && a.vertical) || a.get_name() == "vhandle") && a.visible && a.width > 0 && a.get_paint_visibility()) { let [x, y] = a.get_transformed_position(); r.push(Math.round(x) + "," + Math.round(y) + "+" + Math.round(a.width) + "x" + Math.round(a.height)); if (a.get_name() == "vhandle") len.push(a.height); } for (let c of a.get_children()) w(c); })(find("appmenu-background")[0]); r.slice(0, 2).concat(len[0]).join(" ")' \
  | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.scroll"
# a dialog's frame, its title's text width and its buttons (dialog, run-dialog), device pixels:
# x,y+width x height, the text width, then each button's x,y+width x height (* when focused or the
# default: 6.8's polkit dialog focuses its password field, its default button keeps XP's ring)
# the popup's box (panel-menu, tooltip, notification, volume-osd), device pixels: x,y+width x height,
# then (panel-menu) the highlighted item's
case "$STATE" in panel-menu|tooltip|notification|volume-osd|workspace-osd|resize-popup|sound-devices|sound-player|calendar-events)
  eval_js 'let g = a => { let [x, y] = a.get_transformed_position(); return Math.round(x) + "," + Math.round(y) + "+" + Math.round(a.width) + "x" + Math.round(a.height); };
    let all = []; (function w(a) { all.push(a); for (let c of a.get_children()) w(c); })(global.stage);
    let vis = all.filter(a => a.get_paint_visibility() && a.visible && a.width > 0);
    let pick = { "panel-menu": a => a.has_style_class_name && a.has_style_class_name("popup-menu-content"), "tooltip": a => a.get_name() == "Tooltip",
      "notification": a => a.get_name() == "notification", "volume-osd": a => a.has_style_class_name && a.has_style_class_name("media-keys-osd"),
      "workspace-osd": a => a.has_style_class_name && a.has_style_class_name("workspace-switch-osd"),
      "resize-popup": a => a.has_style_class_name && a.has_style_class_name("resize-popup"),
      "sound-devices": a => a.has_style_class_name && a.has_style_class_name("popup-menu-content"),
      "sound-player": a => a.has_style_class_name && a.has_style_class_name("popup-menu-content"),
      "calendar-events": a => a.has_style_class_name && a.has_style_class_name("popup-menu-content") }["'"$STATE"'"];
    let box = vis.filter(pick)[0]; let r = [g(box)];
    let hi = vis.filter(a => a.has_style_class_name && a.has_style_class_name("popup-menu-item") && a.has_style_pseudo_class("active"));
    if (hi.length) r.push(g(hi[0])); r.join(" ")' \
    | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.popup" ;;
esac
case "$STATE" in calendar)   # a day of this month, the today box, a weekday name: x,y+width x height each (device pixels)
  eval_js 'let g = a => { let [x, y] = a.get_transformed_position(); return Math.round(x) + "," + Math.round(y) + "+" + Math.round(a.width) + "x" + Math.round(a.height); };
    let v = c => find(c).filter(a => a.get_paint_visibility());
    [g(v("calendar-work-day").filter(a => !a.has_style_class_name("calendar-today") && !a.has_style_class_name("calendar-other-month-day") && !a.has_style_class_name("calendar-day-heading"))[0]), g(v("calendar-today")[0]), g(v("calendar-day-heading")[0])].join(" ")' \
    | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.calendar" ;;
esac
case "$STATE" in menu-checks)   # each check box's and radio button's 13px box: kind,state x,y (device pixels)
  eval_js 'let r = []; for (let [c, k] of [["check-box", "check"], ["radiobutton", "radio"]]) for (let b of find(c).filter(b => b.get_paint_visibility())) {
      let bin = b.get_children().filter(a => a instanceof imports.gi.St.Bin)[0] || b.get_child(); let [x, y] = bin.get_transformed_position();
      r.push(k + "," + (b.has_style_pseudo_class("checked") ? "on" : "off") + "," + Math.round(x) + "," + Math.round(y) + "," + Math.round(bin.width)); } r.join(" ")' \
    | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.checks" ;;
esac
case "$STATE" in menu-slider)   # the slider: x,y+width x height (device pixels), its value
  eval_js 'let a = find("popup-slider-menu-item").filter(s => s.get_paint_visibility())[0]; let [x, y] = a.get_transformed_position(); Math.round(x) + "," + Math.round(y) + "+" + Math.round(a.width) + "x" + Math.round(a.height) + " " + global._xpSlider._value' \
    | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.slider" ;;
esac
case "$STATE" in drag)   # the dragged picture, the window list, the other button, the placeholder, the hidden dragged
  # button: x,y+width x height each (device pixels)
  eval_js "$DRAGGED"'; [d[0], find("window-list-box")[0], items()[0], find("drag-placeholder")[0], global._xpDrag].map(a => { let [x, y] = a.get_transformed_position(); return Math.round(x) + "," + Math.round(y) + "+" + Math.round(a.width) + "x" + Math.round(a.height); }).join(" ")' \
    | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.drag" ;;
esac
case "$STATE" in badge)   # the first button's badge: x,y+width x height (device pixels), its label's padding
  eval_js 'let w = windowList()._windows[0]; let b = w.notificationsBadge; let n = w.notificationsBadgeLabel.get_theme_node(); let [x, y] = b.get_transformed_position(); Math.round(x) + "," + Math.round(y) + "+" + Math.round(b.width) + "x" + Math.round(b.height) + " " + [0, 1, 2, 3].map(s => n.get_padding(s)).join(",")' \
    | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.badge" ;;
esac
case "$STATE" in alt-tab|alt-tab-*|crowded-alt-tab)   # the switcher list, then each item (* when selected)
  eval_js 'let g = a => { let [x, y] = a.get_transformed_position(); return Math.round(x) + "," + Math.round(y) + "+" + a.width + "x" + a.height; };
    [g(find("switcher-list")[0])].concat(switcherItems().map(b => g(b) + (b.has_style_pseudo_class("selected") ? "*" : ""))).join(" ")' \
    | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.switcher"
  xdotool keyup alt ;;
esac
case "$STATE" in restart-osd)
  eval_js 'let [x, y] = global._xpOsd.actor.get_transformed_position(); let a = global._xpOsd.actor; Math.round(x) + "," + Math.round(y) + "+" + a.width + "x" + a.height + " 0"' \
    | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.dialog" ;;
esac
case "$STATE" in dialog|run-dialog|end-session|password-dialog|audio-chooser)
  eval_js 'let d = find("dialog")[0]; let t = find("message-dialog-title")[0]; let g = a => { let [x, y] = a.get_transformed_position(); return Math.round(x) + "," + Math.round(y) + "+" + a.width + "x" + a.height; };
    [g(d), Math.ceil(t.clutter_text.get_layout().get_pixel_extents()[1].width * 1)].concat(find("dialog-button").map(b => g(b) + (b.has_style_pseudo_class("focus") || b.has_style_pseudo_class("default") ? "*" : ""))).join(" ")' \
    | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.dialog" ;;
esac
# every label shown in the popup or dialog (sound-*, calendar-events, audio-chooser), as JSON in OUT.labels:
# its style classes and pseudo classes (its own, or its nearest styled parent's), its text, its text
# colour and the nearest background colour behind it (St's, not a border image's: null if none)
case "$STATE" in sound-*|calendar-events|audio-chooser)
  eval_js 'let roots = find("popup-menu-content").filter(m => m.get_paint_visibility()).concat(find("dialog").filter(d => d.get_paint_visibility()));
    let col = c => [c.red, c.green, c.blue, c.alpha]; let out = [];
    let cls = a => { for (let p = a; p; p = p.get_parent()) if (p.get_style_class_name && p.get_style_class_name()) return p.get_style_class_name() + (p.get_style_pseudo_class() ? ":" + p.get_style_pseudo_class() : ""); return ""; };
    let bg = a => { for (let p = a; p; p = p.get_parent()) if (p.get_theme_node) { let c = p.get_theme_node().get_background_color(); if (c.alpha > 0) return col(c); } return null; };
    for (let r of roots) (function w(a) { if (a instanceof imports.gi.St.Label && a.get_paint_visibility() && a.text && a.width > 0)
      out.push({ cls: cls(a), text: a.text, fg: col(a.get_theme_node().get_foreground_color()), bg: bg(a.get_parent()) }); for (let c of a.get_children()) w(c); })(r);
    imports.gi.GLib.file_set_contents("'"$OUT"'.labels", JSON.stringify(out)); true' >/dev/null ;;
esac
case "$STATE" in sound-player)   # the hovered player button: x,y+width x height (device pixels), small or not
  eval_js "let b = $PLAY; let [x, y] = b.get_transformed_position(); Math.round(x) + \",\" + Math.round(y) + \"+\" + Math.round(b.width) + \"x\" + Math.round(b.height) + \" \" + b.has_style_pseudo_class(\"small\")" \
    | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.player" ;;
esac
case "$STATE" in sound-*) pactl exit 2>/dev/null || true ;; esac
# the window buttons' places for the comparison, in device pixels: x+width, focused ones marked *
eval_js 'items().map(a => a.get_transformed_position()[0] + "+" + a.width + (a.has_style_pseudo_class("focus") ? "*" : "")).join(" ")' \
  | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.items"
kill %1 2>/dev/null || true
SESSION
dbus-run-session -- bash "$HOMEDIR/session.sh" 2>&1 >/dev/null | grep -v -iE 'dbus-daemon|portal|xapp|gvfs|fuse|pw.conf|spi|realtime|^\s*$|glycin|evolution|libedbus|calendar-server|traceback|^ +file |^    |enum\.py|ossighelper|source_remove|connection is closed|\^\^|~~' >&2 || true
grep -iE "css|stylesheet|theme" "$HOMEDIR/cinnamon.log" | grep -v dbus-daemon | head -5 >&2 || true
[ -f "$OUT" ] || { echo "cinnamon-shot: no screenshot taken" >&2; exit 1; }
