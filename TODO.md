# TODO

Both themes match real XP screenshots except as listed below. The tests check what matches.

## Open

- [ ] Luna: a Cinnamon extension (`xp-luna-for-mint/extension/`) for XP's window icon and left-aligned title, which Muffin can't draw. Works; still needs README install steps and a `test/screenshot.sh` check. May lag a frame in open/close animations.
- [ ] Luna desktop: third-party applets keep their own colours; perhaps an XP-layout start menu applet.
- [ ] Luna desktop, untested: the sound applet's devices and the calendar's events (no audio or calendar on Xvfb); the sound player, audio device chooser and other switcher styles (scratch shots only).
- [ ] Remove the keyboard label's `min-width: 1.5em` (`gen_cinnamon.py`) once [linuxmint/cinnamon#14184](https://github.com/linuxmint/cinnamon/issues/14184) is fixed.

## Known limits

Both themes:
- One frame size for every window: Luna's a dialog's (3px), Classic's a resizable window's (4px).
- Places bar: icons beside their labels (XP stacks them).
- Slider end ticks are long even when an app leaves out the end values.
- Menus without shortcuts are 8px wider than XP's.
- Focus rectangles: GTK's dotted outline in XP's colour, a pixel or so off XP's place.

Luna:
- The drop-down button's middle row is up to 3 levels off; vertical progress bars are unverified.
- Hovered links keep their colour (XP's lighter blue isn't in luna.msstyles).
- Desktop: no pressed state for Quick Launch or the start menu (Cinnamon never sets `:active`).
- Desktop: dialogs of other sizes have their frame stretched by St (up to 8 levels); the end-session dialog's pressed tiles are an approximation.

Classic:
- No caption icon; the gradient is 63–96% exact, the rest 1 level off.
- Links use Hilight unless the scheme has `HotTrackingColor`.
- Calendar: GTK's small month arrows; no today box.
- Spin buttons taller than 23px keep their halves at the ends.
- A thick border with a short caption puts the buttons 1px high (the build warns).
- Focus rectangles: one-colour dots; none on drop-down lists; the whole tree view row.
- Fonts: the caption font from the scheme, the rest from the desktop.

## Not XP (GTK-only, drawn in XP's style)

Switches, expanders, level bars, header bars, info bars, stack switchers, vertical spin buttons, list row hover.
