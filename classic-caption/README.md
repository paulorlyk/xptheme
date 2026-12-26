# Classic Caption

A Cinnamon extension that draws a classic Windows-style title bar: the window's icon at the left and the title left-aligned beside it.

Cinnamon's window manager (Muffin) draws no icon in a title bar and always centres the title. Classic Caption draws both itself, in the window theme's own colours, font and text shadow, so it works with any theme. A theme can also declare the exact places (see [For theme authors](#for-theme-authors)): XP-Luna-for-Mint and XP-Classic-for-Mint, in this repository, put the icon and title where Windows XP does.

## Install

```sh
cp -r classic-caption@paulorlyk ~/.local/share/cinnamon/extensions/
```

Then enable *Classic Caption* in *System Settings → Extensions*. Disabling it brings back Muffin's centred title.

With the XP themes, also set the button layout so that Muffin's window-menu button lies, invisible, under the icon. Clicking the icon then opens the window menu, as on XP:

```sh
gsettings set org.cinnamon.desktop.wm.preferences button-layout 'menu:minimize,maximize,close'
```

Other themes draw that button, and the icon goes after it.

## What it does

- **Normal windows** get the icon and the left-aligned title. Dialogs and tool windows get the left-aligned title only, as on XP.
- **The icon** is the window's own 16px icon. A window that sets none gets its icon from the window list. At 2× and 3× the icon is enlarged pixel for pixel, not smoothed.
- **The title** is drawn the way Muffin draws it: the theme's colour, shadow and font, with Cinnamon's *titlebar-font* setting. A long title is cut short with "…" before the buttons.
- **In narrow windows** the icon is drawn only if it fits whole, and the title is left out if not even "…" fits.
- **HiDPI:** works at 1×, 2× and 3×.
- **Wayland:** in the Wayland session it changes only X11 apps (through Xwayland), whose title bars Cinnamon draws. Native Wayland apps draw their own title bars, which the extension can't change.

Tested with Cinnamon 6.6 and 6.8, on X11 and Wayland.

## For theme authors

Without a declaration, the extension takes the places from the theme's own caption: the icon as far from the left end as the rightmost button is from the right end (or 6px after any left-hand buttons), centred on the buttons, and the text 6px from the icon and from the buttons.

A theme sets exact places by giving the icon a 16px box, in CSS that Muffin itself doesn't read:

```css
window.ssd decoration headerbar.titlebar.default-decoration image.titlebar-icon {
    min-width: 16px;      /* the declaration: this theme places the icon and title */
    min-height: 16px;
    margin-left: -3px;    /* the icon's x from the title bar's content box (may be negative) */
    margin-top: 0;        /* its offset from centred on the caption buttons */
    margin-bottom: 0;
}
window.ssd decoration headerbar.titlebar.default-decoration label.title {
    margin-left: 4px;     /* the gap from the icon to the text */
    margin-right: 4px;    /* the gap from the text to the right-hand buttons' boxes */
}
```

These are XP-Luna-for-Mint's values.

Muffin reads only `label.title`'s top and bottom margins (for the title bar's height), so the others affect nothing without the extension. A theme that declares its places should draw nothing for the `menu` button: with a lone `menu` button on the left, the extension takes that button's place as the icon's.

## Tests

`test/caption.sh` runs real Cinnamon on Xvfb at 1×, 2× and 3× with a built XP-Luna-for-Mint or XP-Classic-for-Mint and compares the captions with Windows XP's measured places:

```sh
test/caption.sh ../xp-luna-for-mint/build/XP-Luna-for-Mint      # shots in xp-luna-for-mint/build/test-caption
SCALES=1 test/caption.sh ../xp-classic-for-mint/build/XP-Classic-for-Mint
```

Its last pass checks an X11 app in a nested Wayland session (`test/wayland-shot.sh THEME-DIR OUT-DIR`; needs `xwayland`).

## AI use

This extension was developed with an AI coding assistant: much of its code, tests and documentation were written by it, under the author's direction. Its places are checked against measurements of real Windows XP screenshots by the tests above.

## License

MIT, see [`LICENSE`](../LICENSE). The extension contains no Microsoft artwork. It is not affiliated with Microsoft; Windows and Windows XP are trademarks of Microsoft Corporation, named only to describe the look.
