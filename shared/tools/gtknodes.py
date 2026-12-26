"""Which GTK 3 CSS nodes are which XP control: selectors shared by the XP themes' generators.

`boost` is the theme's always-true filter string (gtkcss.boost), which the selectors carry to
out-rank base themes' long selectors.
"""


def push_buttons(boost):
    """Push buttons only: not caption buttons, flat (toolbar/inline) buttons, combo box buttons
    (drop-down fields) or the arrows inside spin buttons and scrollbars (.up/.down).

    One selector, whatever the button holds: it stands in dozens of rules, and each selector
    costs every app time at start. Tree view column headers match too: a theme's header rule
    must out-rank this one."""
    return f"button:not(.flat):not(.titlebutton):not(.combo):not(.up):not(.down){boost}"
