#!/bin/bash
# Run Cinnamon on Xvfb with build/XP-Luna-for-Mint's desktop theme, an XP-like panel (menu,
# Quick Launch, window list, tray, clock) two windows, the second focused, its title cut, and two tray icons; screenshot the screen.
# usage: [SCALE=2] test/cinnamon-shot.sh OUT.png [STATE]   STATE: normal (default) | hover-start | hover-launcher | crowded | menu-open | attention | dialog | run-dialog | end-session | password-dialog | restart-osd | alt-tab | panel-menu | tooltip | notification | volume-osd | badge | calendar | menu-slider | workspace-osd | resize-popup | menu-checks
# SCALE (1, 2 or 3): Cinnamon's UI scale, on a 1024x768 x SCALE screen.
# Needs: cinnamon xvfb imagemagick xdotool x11-utils dbus (system bus started if missing; sudo).
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=$(realpath -m "$1"); STATE=${2:-normal}; export SCALE=${SCALE:-1}
THEME="$PWD/build/XP-Luna-for-Mint"
[ -f "$THEME/cinnamon/cinnamon.css" ] || { echo "build first: no $THEME/cinnamon" >&2; exit 1; }
HOMEDIR=$(mktemp -d); trap 'rm -rf "$HOMEDIR"' EXIT
mkdir -p "$HOMEDIR/.local/share/themes" "$HOMEDIR/.config/cinnamon/spices"
ln -s "$THEME" "$HOMEDIR/.local/share/themes/XP-Luna-for-Mint"
# applet settings: each applet's schema with its defaults, plus the README's settings
spice() {   # uuid id key=json...
  local uuid=$1 id=$2; shift 2
  mkdir -p "$HOMEDIR/.config/cinnamon/spices/$uuid"
  python3 - "/usr/share/cinnamon/applets/$uuid/settings-schema.json" "$HOMEDIR/.config/cinnamon/spices/$uuid/$id.json" "$@" <<'EOF'
import json, sys
schema = json.load(open(sys.argv[1]))
for k, v in schema.items():
    if isinstance(v, dict) and "default" in v:
        v["value"] = v["default"]
for kv in sys.argv[3:]:
    k, v = kv.split("=", 1)
    schema[k]["value"] = json.loads(v)
json.dump(schema, open(sys.argv[2], "w"))
EOF
}
spice menu@cinnamon.org 0 menu-custom=true 'menu-icon="cinnamon-symbolic"' menu-icon-size=18 'menu-label=""' 'system-position="search"'
spice panel-launchers@cinnamon.org 5 'launcherList=["firefox-esr.desktop", "nemo.desktop"]'   # Quick Launch
spice window-list@cinnamon.org 1   # its default button width, 150 + the 10px padding: XP's 160
[ -S /run/dbus/system_bus_socket ] || { sudo mkdir -p /run/dbus; sudo dbus-daemon --system --fork; }

DISP=:94
Xvfb $DISP -screen 0 $((1024 * SCALE))x$((768 * SCALE))x24 +extension GLX >/dev/null 2>&1 &
XVFB=$!
trap 'kill $XVFB 2>/dev/null; rm -rf "$HOMEDIR"' EXIT
for _ in $(seq 100); do xdpyinfo -display $DISP >/dev/null 2>&1 && break; sleep 0.05; done
export DISPLAY=$DISP HOME=$HOMEDIR XDG_CONFIG_HOME=$HOMEDIR/.config XDG_DATA_HOME=$HOMEDIR/.local/share \
       XDG_CACHE_HOME=$HOMEDIR/.cache LIBGL_ALWAYS_SOFTWARE=1 XDG_SESSION_TYPE=x11 XDG_CURRENT_DESKTOP=X-Cinnamon \
       GTK_THEME=XP-Luna-for-Mint STATE OUT

# The session: no fixed sleeps; each step waits until Cinnamon (asked through org.Cinnamon.Eval)
# shows what the next one needs.
cat > "$HOMEDIR/session.sh" <<'SESSION'
FIND='function find(c) { let r = []; (function w(a) { if (a.has_style_class_name && a.has_style_class_name(c)) r.push(a); for (let ch of a.get_children()) w(ch); })(global.stage); return r; }
function trayIcons() { let r = []; (function w(a) { if (a instanceof imports.gi.Cinnamon.TrayIcon && a.visible && a.opacity == 255) r.push(a); for (let ch of a.get_children()) w(ch); })(global.stage); return r.length; }
function items() { return find("window-list-item-box").filter(a => a.visible); }
function windowList() { return imports.ui.appletManager.getRunningInstancesForUuid("window-list@cinnamon.org")[0]; }'
eval_js() { gdbus call --session --dest org.Cinnamon --object-path /org/Cinnamon --method org.Cinnamon.Eval "$FIND
$1" 2>/dev/null; }
wait_js() {   # JS condition [what]: poll until true, up to 30s
  for _ in $(seq 600); do [ "$(eval_js "$1")" = "(true, 'true')" ] && return; sleep 0.05; done
  echo "cinnamon-shot: timed out waiting for ${2:-$1}" >&2; exit 1
}
gsettings set org.cinnamon.desktop.interface scaling-factor $SCALE
gsettings set org.cinnamon panels-height '["1:30"]'
gsettings set org.cinnamon panels-enabled '["1:0:bottom"]'
gsettings set org.cinnamon enabled-applets '["panel1:left:0:menu@cinnamon.org:0", "panel1:left:1:panel-launchers@cinnamon.org:5", "panel1:left:2:window-list@cinnamon.org:1", "panel1:right:0:systray@cinnamon.org:2", "panel1:right:1:calendar@cinnamon.org:3"]'
gsettings set org.cinnamon panel-zone-icon-sizes '[{"panelId": 1, "left": 16, "center": 0, "right": 16}]'   # XP: 16px icons
gsettings set org.cinnamon.theme name XP-Luna-for-Mint
gsettings set org.cinnamon development-tools true
gsettings set org.cinnamon.desktop.interface clock-use-24h false
cinnamon --replace > "$HOME/cinnamon.log" 2>&1 &
wait_js 'find("menu-cinnamon-org-applet").length == 1 && find("launcher").length == 2 && find("window-list-box").length == 1 && find("calendar-cinnamon-org-applet").length == 1' "the panel"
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
hover() {   # Cinnamon notices the pointer only once it moves over the panel
  for _ in $(seq 50); do
    xdotool mousemove $((30 * SCALE)) $((750 * SCALE)) mousemove $((40 * SCALE)) $((753 * SCALE))
    for _ in 1 2 3 4; do [ "$(eval_js 'find("menu-cinnamon-org-applet")[0].has_style_pseudo_class("hover")')" = "(true, 'true')" ] && return; sleep 0.05; done
  done
  echo "cinnamon-shot: no hover" >&2; exit 1
}
case "$STATE" in
  hover-start) hover ;;
  hover-launcher)   # the second Quick Launch button
    for _ in $(seq 50); do
      xdotool mousemove $((85 * SCALE)) $((750 * SCALE)) mousemove $((95 * SCALE)) $((753 * SCALE))   # 80-103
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
  menu-open) hover; xdotool click 1
    wait_js 'find("menu-cinnamon-org-applet")[0].has_style_pseudo_class("checked")' "the menu" ;;
  attention)   # through Muffin itself; the window list flashes it 5 times and ends lit
    eval_js 'for (let a of global.get_window_actors()) if (a.meta_window.get_title() == "untitled - Paint") a.meta_window.set_demands_attention(); true' >/dev/null
    wait_js 'items()[0].has_style_class_name("window-list-item-demands-attention") && windowList()._windows.every(w => !w._flashTimer)' "the flashing" ;;
  badge)   # a window button's notification count (set here as Cinnamon does for an app's notifications)
    xdotool mousemove $((600 * SCALE)) $((300 * SCALE))
    eval_js 'for (let w of windowList()._windows) { w.notificationsBadgeLabel.text = "2"; w.notificationsBadge.show(); w.actor.queue_relayout(); } true' >/dev/null
    wait_js 'windowList()._windows.every(w => w.notificationsBadge.visible && w.notificationsBadge.width > 0)' "the badges" ;;
  calendar)   # the clock's popup (the calendar applet), opened by a click
    xdotool mousemove $((990 * SCALE)) $((752 * SCALE)) mousemove $((992 * SCALE)) $((753 * SCALE)) click 1
    wait_js 'find("calendar").some(c => c.get_paint_visibility()) && find("popup-menu-content").some(m => m.get_paint_visibility() && m.get_parent().opacity == 255)' "the calendar"
    xdotool mousemove $((600 * SCALE)) $((100 * SCALE)) ;;
  menu-slider)   # a slider in an applet menu (as the sound applet's volume): the panel menu with one added, at 60%
    xdotool mousemove $((700 * SCALE)) $((752 * SCALE)) mousemove $((705 * SCALE)) $((753 * SCALE)) click 3
    wait_js 'find("popup-menu-content").some(m => m.get_paint_visibility() && m.get_parent().opacity == 255)' "the menu"
    eval_js 'let m = imports.ui.main.panelManager.panels.filter(p => p)[0]._context_menu; global._xpSlider = new imports.ui.popupMenu.PopupSliderMenuItem(0.6); m.addMenuItem(global._xpSlider, 0); true' >/dev/null
    wait_js 'find("popup-slider-menu-item").some(s => s.get_paint_visibility() && s.width > 0)' "the slider"
    xdotool mousemove $((600 * SCALE)) $((100 * SCALE)) ;;
  panel-menu)   # the panel's context menu (an applet menu: items, separators, a submenu), opened by a right-click
    xdotool mousemove $((700 * SCALE)) $((752 * SCALE)) mousemove $((705 * SCALE)) $((753 * SCALE)) click 3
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
    xdotool mousemove $((85 * SCALE)) $((750 * SCALE)) mousemove $((92 * SCALE)) $((753 * SCALE))
    wait_js 'let t = []; (function w(a) { if (a.get_name && a.get_name() == "Tooltip" && a.visible && a.opacity == 255) t.push(a); for (let c of a.get_children()) w(c); })(global.stage); t.length > 0' "the tooltip" ;;
  notification)   # Main.notify, as an app's notify-send
    xdotool mousemove $((600 * SCALE)) $((300 * SCALE))
    eval_js 'imports.ui.main.notify("Updates are available", "Click here to see the list of updates and install them."); true' >/dev/null
    wait_js 'let n = []; (function w(a) { if (a.get_name && a.get_name() == "notification" && a.get_paint_visibility()) n.push(a); for (let c of a.get_children()) w(c); })(global.stage); n.length > 0 && imports.ui.main.messageTray._notificationState == imports.ui.messageTray.State.SHOWN' "the notification" ;;
  workspace-osd)   # the workspace OSD (as on switching workspace)
    xdotool mousemove $((600 * SCALE)) $((300 * SCALE))
    eval_js 'global._xpOsd = new imports.ui.workspaceOsd.WorkspaceOsd(0); global._xpOsd.display(0, "Workspace 1"); true' >/dev/null
    wait_js 'find("workspace-switch-osd").some(o => o.get_paint_visibility() && o.width > 0 && o.opacity == 255 && o.get_parent().opacity == 255)' "the OSD" ;;
  resize-popup)   # the size Muffin shows while a terminal-like window is resized (its show-resize-popup signal)
    xdotool mousemove $((600 * SCALE)) $((300 * SCALE))
    eval_js 'let r = new imports.gi.Meta.Rectangle({ x: 200, y: 150, width: 400, height: 300 }); global._xpOsd = new imports.ui.windowManager.ResizePopup(); global._xpOsd.set(r, 80, 24); true' >/dev/null
    wait_js 'find("resize-popup").some(o => o.get_paint_visibility() && o.width > 0)' "the popup" ;;
  menu-checks)   # check boxes and radio buttons in an applet menu, off and on: four items added to the panel menu
    xdotool mousemove $((700 * SCALE)) $((752 * SCALE)) mousemove $((705 * SCALE)) $((753 * SCALE)) click 3
    wait_js 'find("popup-menu-content").some(m => m.get_paint_visibility() && m.get_parent().opacity == 255)' "the menu"
    eval_js 'let pm = imports.ui.popupMenu; let m = imports.ui.main.panelManager.panels.filter(p => p)[0]._context_menu;
      [["Check off", pm.OrnamentType.CHECK, false], ["Check on", pm.OrnamentType.CHECK, true], ["Radio off", pm.OrnamentType.DOT, false], ["Radio on", pm.OrnamentType.DOT, true]]
        .forEach(([l, t, v], i) => { let it = new pm.PopupMenuItem(l); it.setOrnament(t, v); m.addMenuItem(it, i); }); true' >/dev/null
    wait_js 'find("radiobutton").filter(r => r.get_paint_visibility()).length == 2' "the items"
    xdotool mousemove $((600 * SCALE)) $((100 * SCALE)) ;;
  volume-osd)   # the volume OSD (the media keys), at 60%
    xdotool mousemove $((600 * SCALE)) $((300 * SCALE))
    eval_js 'imports.ui.main.osdWindowManager.show(-1, imports.gi.Gio.Icon.new_for_string("audio-volume-medium-symbolic"), null, 60); true' >/dev/null
    wait_js 'find("media-keys-osd").some(o => o.get_paint_visibility() && o.opacity == 255 && o.get_parent().opacity == 255)' "the OSD" ;;
  alt-tab)   # Cinnamon's window switcher (its default style, icons+thumbnails: the selected window's
    # thumbnail fades in below), Alt held after one Tab
    xdotool mousemove $((600 * SCALE)) $((100 * SCALE)) keydown alt key Tab
    wait_js 'find("switcher-list").length == 2 && find("item-box").some(b => b.has_style_pseudo_class("selected")) && find("switcher-list").every(l => l.opacity == 255 && l.get_parent().opacity == 255)' "the switcher" ;;
  restart-osd)   # the message Cinnamon shows while it restarts (Main.restartCinnamon's InfoOSD)
    xdotool mousemove $((600 * SCALE)) $((100 * SCALE))
    eval_js 'let o = global._xpOsd = new imports.ui.modalDialog.InfoOSD("Restarting Cinnamon..."); o.actor.add_style_class_name("restart-osd"); o.show(); true' >/dev/null
    wait_js 'global._xpOsd.actor.opacity == 255' "the message" ;;
  dialog|run-dialog|end-session|password-dialog)   # Cinnamon's own modal dialogs: a confirmation (as when emptying the
    # trash), the Run dialog, the shut-down dialog (filled in here as cinnamon-session would)
    xdotool mousemove $((600 * SCALE)) $((100 * SCALE))
    if [ "$STATE" = dialog ]; then
      eval_js 'global._xpDialog = new imports.ui.modalDialog.ConfirmDialog("Do you want to empty the Trash? All items in it will be permanently deleted.", () => {}); global._xpDialog.open(); true' >/dev/null
    elif [ "$STATE" = password-dialog ]; then   # polkit's: Cinnamon's AuthenticationDialog, as an app asking for admin rights
      eval_js 'global._xpDialog = new imports.ui.polkitAuthenticationAgent.AuthenticationDialog("org.example.test", "Authentication is required to change the system settings.", "cookie", [imports.gi.GLib.get_user_name()]); global._xpDialog._passwordEntry.show(); global._xpDialog.open(); true' >/dev/null
    elif [ "$STATE" = end-session ]; then
      eval_js 'let d = global._xpDialog = new imports.ui.endSessionDialog.EndSessionDialog(1); d._capabilities_cancellable.cancel();
        d._getCapabilities([[true, true, true, false, true, true, true]], null); d._messageDialogContent.description = `The system will shut down automatically in 60 seconds.`; d.open(); true' >/dev/null
    else
      eval_js 'global._xpDialog = imports.ui.main.getRunDialog(); global._xpDialog.open(); true' >/dev/null
    fi
    wait_js 'global._xpDialog.state == imports.ui.modalDialog.State.OPENED' "the dialog" ;;
  *) xdotool mousemove $((600 * SCALE)) $((300 * SCALE)) ;;
esac
sleep 0.3   # the last repaint (and the default theme's 100ms transitions)
import -window root "$OUT"
[ -z "${EVAL:-}" ] || eval_js "$EVAL" >&2
# the start menu's sidebar and main box (menu-open), device pixels: x,y+width x height each
[ "$STATE" != menu-open ] || eval_js 'find("appmenu-sidebar").concat(find("appmenu-main-box")).map(a => { let [x, y] = a.get_transformed_position(); return Math.round(x) + "," + Math.round(y) + "+" + a.width + "x" + a.height; }).join(" ")' \
  | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.menu"
# its scroll bar and thumb (menu-open), device pixels: x,y+width x height each
[ "$STATE" != menu-open ] || eval_js 'let r = []; (function w(a) { if (((a instanceof imports.gi.St.ScrollBar && a.vertical) || a.get_name() == "vhandle") && a.visible && a.width > 0 && a.get_paint_visibility()) { let [x, y] = a.get_transformed_position(); r.push(Math.round(x) + "," + Math.round(y) + "+" + Math.round(a.width) + "x" + Math.round(a.height)); } for (let c of a.get_children()) w(c); })(find("appmenu-background")[0]); r.join(" ")' \
  | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.scroll"
# a dialog's frame, its title's text width and its buttons (dialog, run-dialog), device pixels:
# x,y+width x height, the text width, then each button's x,y+width x height (* when focused)
# the popup's box (panel-menu, tooltip, notification, volume-osd), device pixels: x,y+width x height,
# then (panel-menu) the highlighted item's
case "$STATE" in panel-menu|tooltip|notification|volume-osd|workspace-osd|resize-popup)
  eval_js 'let g = a => { let [x, y] = a.get_transformed_position(); return Math.round(x) + "," + Math.round(y) + "+" + Math.round(a.width) + "x" + Math.round(a.height); };
    let all = []; (function w(a) { all.push(a); for (let c of a.get_children()) w(c); })(global.stage);
    let vis = all.filter(a => a.get_paint_visibility() && a.visible && a.width > 0);
    let pick = { "panel-menu": a => a.has_style_class_name && a.has_style_class_name("popup-menu-content"), "tooltip": a => a.get_name() == "Tooltip",
      "notification": a => a.get_name() == "notification", "volume-osd": a => a.has_style_class_name && a.has_style_class_name("media-keys-osd"),
      "workspace-osd": a => a.has_style_class_name && a.has_style_class_name("workspace-switch-osd"),
      "resize-popup": a => a.has_style_class_name && a.has_style_class_name("resize-popup") }["'"$STATE"'"];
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
case "$STATE" in badge)   # the first button's badge: x,y+width x height (device pixels), its label's padding
  eval_js 'let w = windowList()._windows[0]; let b = w.notificationsBadge; let n = w.notificationsBadgeLabel.get_theme_node(); let [x, y] = b.get_transformed_position(); Math.round(x) + "," + Math.round(y) + "+" + Math.round(b.width) + "x" + Math.round(b.height) + " " + [0, 1, 2, 3].map(s => n.get_padding(s)).join(",")' \
    | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.badge" ;;
esac
case "$STATE" in alt-tab)   # the switcher list, then each item (* when selected)
  eval_js 'let g = a => { let [x, y] = a.get_transformed_position(); return Math.round(x) + "," + Math.round(y) + "+" + a.width + "x" + a.height; };
    [g(find("switcher-list")[0])].concat(find("item-box").map(b => g(b) + (b.has_style_pseudo_class("selected") ? "*" : ""))).join(" ")' \
    | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.switcher"
  xdotool keyup alt ;;
esac
case "$STATE" in restart-osd)
  eval_js 'let [x, y] = global._xpOsd.actor.get_transformed_position(); let a = global._xpOsd.actor; Math.round(x) + "," + Math.round(y) + "+" + a.width + "x" + a.height + " 0"' \
    | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.dialog" ;;
esac
case "$STATE" in dialog|run-dialog|end-session|password-dialog)
  eval_js 'let d = find("dialog")[0]; let t = find("message-dialog-title")[0]; let g = a => { let [x, y] = a.get_transformed_position(); return Math.round(x) + "," + Math.round(y) + "+" + a.width + "x" + a.height; };
    [g(d), Math.ceil(t.clutter_text.get_layout().get_pixel_extents()[1].width * 1)].concat(find("dialog-button").map(b => g(b) + (b.has_style_pseudo_class("focus") ? "*" : ""))).join(" ")' \
    | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.dialog" ;;
esac
# the window buttons' places for the comparison, in device pixels: x+width, focused ones marked *
eval_js 'items().map(a => a.get_transformed_position()[0] + "+" + a.width + (a.has_style_pseudo_class("focus") ? "*" : "")).join(" ")' \
  | sed "s/^(true, '\"//; s/\"')\$//" > "$OUT.items"
kill %1 2>/dev/null || true
SESSION
dbus-run-session -- bash "$HOMEDIR/session.sh" 2>&1 >/dev/null | grep -v -iE 'dbus-daemon|portal|xapp|gvfs|fuse|pw.conf|spi|realtime|^\s*$|glycin' >&2 || true
grep -iE "css|stylesheet|theme" "$HOMEDIR/cinnamon.log" | grep -v dbus-daemon | head -5 >&2 || true
