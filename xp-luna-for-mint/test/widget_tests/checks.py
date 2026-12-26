"""Checkboxes and radio buttons (gen_checks): Button.CheckBox and Button.RadioButton in every value
and state, each closer to its own picture than to any other's."""
from gi.repository import Gtk

from .common import best_match, hold, report, settle, size

F = Gtk.StateFlags
STATES = {"normal": F.NORMAL, "hover": F.PRELIGHT, "pressed": F.ACTIVE | F.PRELIGHT, "disabled": None}
VALUES = {"check": ("off", "checked", "mixed"), "radio": ("off", "checked")}


def indicator(env, kind, value, state):
    """The button without a label, drawn over the dialog colour."""
    if kind == "check":
        b = Gtk.CheckButton()
        b.set_inconsistent(value == "mixed")
    else:   # a radio button alone in its group is always selected
        partner = Gtk.RadioButton()
        b = Gtk.RadioButton.new_from_widget(partner)
    b.set_active(value == "checked")
    b.set_halign(Gtk.Align.START)
    b.set_valign(Gtk.Align.START)
    if state == "disabled":
        b.set_sensitive(False)
    elif state != "normal":
        hold(b, STATES[state])
    win = Gtk.Window()
    win.add(b)
    win.show_all()
    settle(2, 20000)
    path = env.draw(b, f"{kind}-{value}-{state}")
    win.destroy()
    return path


def run(env):
    results = []
    for kind, values in VALUES.items():
        names = [f"{kind}-{v}-{s}" for v in values for s in STATES]
        for value in values:
            for state in STATES:
                path, want = indicator(env, kind, value, state), f"{kind}-{value}-{state}"
                w, h = size(path)
                errs = {n: best_match(path, env.refs / f"ref-{n}.png", (0, 0, w, h)) for n in names}
                err, at = errs[want]
                others = min(e for n, (e, _) in errs.items() if n != want)
                results.append(report(err <= 1 < others, f"{kind} {value:8s}{state:9s} 13x13 at {at}: max error {err}"
                                                         f" (other values and states {others}+)"))
    return results
