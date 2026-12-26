# Differences from XP

Both themes match real XP screenshots except as listed below. The tests check what matches.

## Known limits

Both themes:
- One frame size for every window: a dialog's, 3px (XP's resizable windows have 4px).
- Places bar: icons beside their labels (XP stacks them).
- Slider end ticks are long even when an app leaves out the end values.
- Menus without shortcuts are 8px wider than XP's.
- A check box's or radio button's focus rectangle goes round the box and its label (XP's: the label only).
- Calendar: GTK's small month arrows; today isn't marked (GTK 3 has no state for it). The desktop calendar marks it with a filled box, not XP's red circle.
- Desktop: no pressed state for Quick Launch (Cinnamon never sets `:active` on a launcher).
- Desktop: a notification's close button is half transparent until hovered (Cinnamon's JS sets its opacity; XP's is always solid).
- Desktop: the start menu keeps Cinnamon's layout: one header across the whole menu, and the user's name can't sit beside the picture.
- The window icon and the left-aligned title need the optional caption extension (Muffin draws no icon and centres the title).
- On Wayland GTK 3 apps draw their own title bars: XP's caption and frame, but the title is centred in dialogs and without the app's icon (README), the icon is scaled down from GTK's 20px (slightly soft), and Cinnamon doesn't count the 3px frame as part of the window, so a tiled window's is off-screen or over its neighbour. A few windows have only the caption (Firefox with the system's title bar) or the frame inside their border. Apps with their own header bar have no XP frame, as on X11, but their dialogs do. GTK 4, Qt and Electron apps keep their own look.
- The caption extension copies XP's looks, not its behaviour: the icon opens the window menu only with the `menu:…` button layout (Muffin's invisible menu button under it), double-clicking it doesn't close the window, and a right-to-left window's caption isn't mirrored (XP puts the icon at the right).
- Desktop: Alt-Tab is Cinnamon's layout (XP shows one title, in a sunken box under the icons); the slider's thumb is a circle (Cinnamon draws it).

Luna:
- The drop-down button's middle row is up to 3 levels off; vertical progress bars are unverified (no XP shot shows one).
- Hovered links keep their colour (XP's lighter blue isn't in luna.msstyles).
- A selected tab's focus rectangle is 1px off on two sides (2px in on the left where XP has 3; 3px above the page's line where XP has 2).
- Desktop: a crowded window button's middle is shrunk smoothly by St, within 4 levels of XP's.
- Desktop: the start menu's scroll thumb: its middle within 6 levels; its gripper is sharp only when the thumb's length is even.
- Desktop: the end-session dialog isn't in luna.msstyles (it is msgina's): it is rebuilt from luna.msstyles' nearest colours, and its pressed tiles are an approximation.

Classic:
- The caption gradient is 63–96% exact, the rest 1 level off, and always starts past the icon's square, as XP's does on a window with an icon: without the caption extension, and on dialogs, which XP gives no icon, it starts 1 icon square too late (the theme can't tell whether the extension runs).
- Links use Hilight unless the scheme has `HotTrackingColor`.
- Spin buttons taller than 23px keep their halves at the ends.
- A thick border with a short caption puts the buttons 1px high (the build warns).
- Focus rectangles: one-colour dots; none on drop-down lists; the whole tree view row.
- Fonts: the caption font from the scheme, the rest from the desktop.
- Desktop: the focused window button's checkerboard is drawn at XP's 160×28 (St stretches a picture smoothly): crowded buttons and other panel heights blur it.
- Desktop: the start menu has Cinnamon's symbolic icons (XP's are 16-colour tiles), and the user's name is centred over the sidebar (XP's is 10px from the left).
- Desktop: the start menu's scroll thumb has a fractional length, so its bottom edge is blended.

Pointers (XP-Pointers):
- The text (I-beam) and crosshair pointers are black with a 1px white outline: X pointers can't invert the screen under them, as XP's do. As on XP, they have no shadow.
- Pointers XP has none for get XP's nearest: grab and grabbing the hand, copy, alias, drag-and-drop, context-menu and zoom the arrow, cell the crosshair, vertical text the I-beam.

## Deliberate differences

Choices, not limits: XP does these otherwise.

Both themes:
- Focus rectangles are GTK's dotted outline in XP's colour (XP's XOR pattern would show on every mouse click).
- Desktop: the start button is logo only (the Cinnamon logo; no "Start", no Windows flag).
- Desktop: greyed text in applet menus is the title bar's blue (`MENU_GRAY`).
- Desktop: dialogs have no caption; notifications and the on-screen displays are tray balloons.

Luna:
- Desktop: dialogs are a raised 3D edge round Btnface, not XP's blue window frame.
- Desktop: the end-session dialog's buttons are glyph-less power tiles, not XP's big icon buttons.

Classic:
- Desktop: the start menu shows the user's picture (XP Classic's has none), so its header is taller than XP's.

## Not XP (GTK-only, drawn in XP's style)

Switches, expanders, level bars, header bars, info bars, stack switchers, vertical spin buttons, list row hover.

What is still to do is in `TODO.md`.
