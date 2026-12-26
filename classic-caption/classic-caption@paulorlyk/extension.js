// Classic Caption: the window's icon at the left of the title bar and the title beside it, as
// Windows XP draws a caption.
//
// Muffin (6.x) draws server-side decorations from the GTK theme but never draws the window's
// icon (meta_frame_layout_draw_with_style is handed the mini icon and ignores it) and always
// centres the title (src/ui/theme.c). Its frames are GTK style contexts in Cinnamon's own
// process, so this extension:
//   * hides Muffin's title with a screen CSS provider (APPLICATION priority, above the theme's
//     SETTINGS one), which reaches every frame and nothing outside Cinnamon;
//   * draws the title and icon itself, on an actor over each framed window's title bar. The text
//     is drawn as Muffin draws it (the same style-node path, font, Pango context and
//     gtk_render_layout), so colour, shadow and font are the theme's.
//
// A theme can place them, in CSS Muffin doesn't read, by declaring the icon's 16px box:
//   headerbar.titlebar.default-decoration image.titlebar-icon
//     min-width, min-height: 16px    the declaration: the theme places the icon and title
//     margin-left    the icon's x from the title bar's content box (Muffin's content_border);
//     margin-top/-bottom  its offset from centred on the caption buttons;
//   headerbar.titlebar.default-decoration label.title
//     margin-left    the gap from the icon to the text;
//     margin-right   the gap from the text to the right-hand buttons' boxes.
// Muffin reads only label.title's top and bottom margins (for the bar's height). Such a theme
// also draws nothing for a menu button, which, alone on the left, lies under the icon (clicking
// the icon opens the window menu, as on XP).
//
// Any other theme (which may set label.title margins for its own reasons) gets places from its
// own caption: the icon as far from the left end as the rightmost button from the right end (that
// button's margin), or SPACING after the left-hand buttons, centred on the buttons; the text
// SPACING from the icon and from the right-hand buttons.
//
// Geometry is Muffin's button layout (meta_frame_layout_calc_geometry) at 1x in logical pixels:
// the themes place their @2/@3 button bitmaps where 1x puts them, whatever Muffin's HiDPI
// arithmetic, so the visible buttons are where the 1x layout says.

const { Cinnamon, Clutter, Gdk, Gio, GObject, Gtk, Pango, St } = imports.gi;
const Meta = imports.gi.Meta;

const OWN = 'classic-caption';          // the class on our own title node, which the hiding rule skips
const ICON = 16;                   // Muffin's mini icon (META_MINI_ICON_WIDTH), XP's SM_CXSMICON
const SPACING = 6;                 // Muffin's titlebar_spacing
const SMALL = 1 / 1.2;             // PANGO_SCALE_SMALL: utility and menu frames' title_scale
const HIDE_CSS = `window.ssd decoration headerbar.titlebar label.title:not(.${OWN}) {
    color: transparent; text-shadow: none; }`;

let hideProvider = null;
let wmPrefs = null;
let gtkSettings = null;
let styleCache = new Map();
let overlays = new Map();
let globalSignals = [];

function windowScale() {
    // Muffin's meta_theme_get_window_scaling_factor
    let v = new GObject.Value();
    v.init(GObject.TYPE_INT);
    let screen = Gdk.Screen.get_default();
    return screen && screen.get_setting('gdk-window-scaling-factor', v) ? Math.max(v.get_int(), 1) : 1;
}

// Xwayland's scale: how many of the window's X (protocol) pixels make one stage pixel. 1 on X11
// and wherever Xwayland isn't scaled; Muffin 6.8 scales it when the compositor runs scaled
// framebuffers, and then draws frames in X pixels (theme sizes × windowScale) that the stage
// shows 1/xscale the size. Muffin has no API for it, so compare the client's X size with its
// stage size. That costs an X round trip, so it is kept per window until the monitors change
// (the only thing that changes Muffin's Xwayland scale), not asked again at every resize step.
function xwaylandScale(caption, clientWidth) {
    if (!Meta.is_wayland_compositor())
        return 1;
    if (caption.xscale)
        return caption.xscale;
    if (clientWidth <= 0)
        return 1;
    try {
        // GdkX11 has a 3.0 and a 4.0 typelib: ask for GTK 3's, the one Muffin's frames use
        if (!imports.gi.versions.GdkX11)
            imports.gi.versions.GdkX11 = '3.0';
        if (!caption.xwin)
            caption.xwin = imports.gi.GdkX11.X11Window.foreign_new_for_display(Gdk.Display.get_default(),
                                                                    caption.win.get_xwindow());
        let [, , w] = caption.xwin.get_geometry();
        caption.xscale = Math.max(Math.round(w / clientWidth), 1);
        return caption.xscale;
    } catch (e) {
        return 1;
    }
}

function themeProvider() {
    let name = gtkSettings.gtk_theme_name;
    return name ? Gtk.CssProvider.get_named(name, null) : Gtk.CssProvider.get_default();
}

// The style contexts Muffin makes (meta_theme_create_style_info), plus our icon node.
function styles(backdrop, topClass) {
    let key = `${backdrop}|${topClass}`;
    if (styleCache.has(key))
        return styleCache.get(key);
    let provider = themeProvider();
    let state = Gtk.StateFlags.DIR_LTR | (backdrop ? Gtk.StateFlags.BACKDROP : 0);
    let make = (parent, type, name, classes) => {
        let ctx = new Gtk.StyleContext();
        ctx.set_scale(windowScale());
        if (parent)
            ctx.set_parent(parent);
        let path = parent ? parent.get_path().copy() : new Gtk.WidgetPath();
        path.append_type(type);
        path.iter_set_object_name(-1, name);
        for (let c of classes)
            path.iter_add_class(-1, c);
        ctx.set_path(path);
        ctx.add_provider(provider, Gtk.STYLE_PROVIDER_PRIORITY_SETTINGS);
        ctx.set_state(state);
        return ctx;
    };
    let win = make(null, Gtk.Window.$gtype, 'window', ['background', 'ssd'].concat(topClass ? [topClass] : []));
    let frame = make(win, Gtk.Window.$gtype, 'decoration', []);
    let bar = make(frame, Gtk.HeaderBar.$gtype, 'headerbar', ['titlebar', 'horizontal', 'default-decoration']);
    let s = {
        frame, bar,
        title: make(bar, Gtk.Label.$gtype, 'label', ['title', OWN]),
        button: make(bar, Gtk.Button.$gtype, 'button', ['titlebutton']),
        icon: make(bar, Gtk.Image.$gtype, 'image', ['titlebar-icon']),
        metrics: new Map(),
    };
    styleCache.set(key, s);
    return s;
}

// GtkBorder's fields are integers: Muffin's scale_border truncates
function border(b, f) {
    return { l: Math.trunc(b.left * f), r: Math.trunc(b.right * f), t: Math.trunc(b.top * f), b: Math.trunc(b.bottom * f) };
}

function paddingBorder(ctx, f) {
    let st = ctx.get_state(), p = ctx.get_padding(st), b = ctx.get_border(st);
    return border({ left: p.left + b.left, right: p.right + b.right, top: p.top + b.top, bottom: p.bottom + b.bottom }, f);
}

function margin(ctx, f) {
    return border(ctx.get_margin(ctx.get_state()), f);
}

// org.cinnamon.desktop.wm.preferences button-layout, as Muffin's button_layout_handler reads it
function buttonLayout() {
    let sides = wmPrefs.get_string('button-layout').split(':');
    let parse = s => {
        let out = [], used = new Set();
        for (let name of (s || '').split(',')) {
            if (name === 'spacer' && out.length)
                out[out.length - 1].spacer = true;
            else if (['menu', 'minimize', 'maximize', 'close'].includes(name) && !used.has(name)) {
                out.push({ name, spacer: false });
                used.add(name);
            }
        }
        return out;
    };
    return { left: parse(sides[0]), right: sides.length > 1 ? parse(sides[1]) : [] };
}

// What geometry() and update() read from the styles and the settings, kept with the styles until
// refreshAll: too slow to read at every step of a resize.
function metrics(s, titleScale) {
    let m = s.metrics.get(titleScale);
    if (!m) {
        let bb = paddingBorder(s.button, titleScale), st = s.button.get_state(), ist = s.icon.get_state();
        m = {
            fb: paddingBorder(s.frame, titleScale), tb: paddingBorder(s.bar, titleScale), bm: margin(s.button, titleScale),
            bw: Math.max(ICON, s.button.get_property('min-width', st)) + bb.l + bb.r,
            bh: Math.max(ICON, s.button.get_property('min-height', st)) + bb.t + bb.b,
            declared: s.icon.get_property('min-width', ist) >= ICON && s.icon.get_property('min-height', ist) >= ICON,
            iconMargin: margin(s.icon, 1), titleMargin: margin(s.title, 1), lay: buttonLayout(),
        };
        s.metrics.set(titleScale, m);
    }
    return m;
}

// meta_frame_layout_calc_geometry: the icon's and title's room, in logical pixels from the
// visible frame's top left. Places are 1x's (the themes put their @2/@3 bitmaps where 1x puts
// them), but which buttons fit is decided as Muffin decides it, in device pixels at the window
// scale k, where the decoration's padding and border stay unscaled (shared/tools/muffin.py): at
// 2x/3x the content is a few pixels wider than 1x's, and a window just wide enough for its
// buttons keeps one that 1x would drop (the icon was drawn over it).
function geometry(win, m, width, top, k) {
    let { fb, tb, bm, bw, bh, declared, lay } = m;
    let cb = { l: fb.l + tb.l, r: fb.r + tb.r, t: fb.t + tb.t, b: fb.b + tb.b };
    let contentH = top - cb.t - cb.b;

    let allowed = { menu: true, minimize: win.can_minimize(), maximize: win.can_maximize(), close: win.can_close() };
    let left = lay.left.filter(b => allowed[b.name]).map(b => ({ ...b }));
    let right = lay.right.filter(b => allowed[b.name]).map(b => ({ ...b }));
    // "be sure buttons fit": drop spacers, then minimize, maximize, close, menu
    let strip = (list, name) => {
        let i = list.findIndex(b => b.name === name);
        if (i < 0)
            return false;
        list.splice(i, 1);
        return true;
    };
    let contentDev = width * k - (fb.l + tb.l * k) - (fb.r + tb.r * k);
    while (left.length || right.length) {
        let used = side => side.length * (bm.l + bw + bm.r) * k + side.filter(b => b.spacer).length * bw * k * 0.75
            + SPACING * k * Math.max(side.length - 1, 0);
        if (used(left) + used(right) <= contentDev)
            break;
        let spaced = left.concat(right).filter(b => b.spacer);
        if (spaced.length) {
            spaced[spaced.length - 1].spacer = false;
            continue;
        }
        if (!(strip(left, 'minimize') || strip(right, 'minimize') || strip(left, 'maximize') || strip(right, 'maximize')
              || strip(left, 'close') || strip(right, 'close') || strip(right, 'menu') || strip(left, 'menu')))
            break;
    }

    let x = width - cb.r;
    for (let i = right.length - 1; i >= 0 && x >= 0; i--) {
        x -= bm.r;
        x = Math.trunc(x - bw - (right[i].spacer ? bw * 0.75 : 0)) - bm.l;
        if (i > 0)
            x -= SPACING;
    }
    let titleRight = x;

    // the left-hand buttons; in a theme that declares the icon, a menu button alone there is the
    // icon's (invisible, under it), so it doesn't push the icon along
    let lx = cb.l;
    for (let i = 0; i < left.length; i++) {
        lx += bm.l + bw + bm.r;
        if (i < left.length - 1)
            lx += SPACING;
        if (left[i].spacer)
            lx = Math.trunc(lx + bw * 0.75);
    }
    let leftFree = !left.length || (declared && left.length === 1 && left[0].name === 'menu');
    let buttonY = cb.t + Math.trunc((contentH - bh) / 2);
    return { leftFree, contentLeft: cb.l, leftEnd: lx, buttonMarginR: bm.r, titleRight, buttonY, bh };
}

class Caption {
    // fresh: just created. Muffin draws its frame into the window's own picture, so the frame
    // appears with the client's first frame; the overlay waits for it too (the actor's
    // first-frame), or a slow window (Cinnamon Settings) showed its icon and title over whatever
    // was behind it. Windows already shown when the extension starts aren't waiting.
    constructor(win, actor, fresh) {
        this.win = win;
        this.actor = actor;
        this.box = new Clutter.Actor({ reactive: false });
        this.area = new St.DrawingArea({ reactive: false });
        this.area.connect('repaint', a => this._repaint(a));
        this.box.add_child(this.area);
        this.icon = null;
        this.fallback = null;
        actor.add_child(this.box);
        this.signals = [];
        let on = (obj, sig, fn) => this.signals.push([obj, obj.connect(sig, fn)]);
        for (let p of ['title', 'appears-focused', 'maximized-horizontally', 'maximized-vertically', 'fullscreen',
                       'tile-mode', 'decorated'])
            on(win, `notify::${p}`, () => this.queueUpdate());
        on(win, 'notify::mini-icon', () => this.queueUpdate());
        // a size change is handled at once (deferred, it can land a frame after the frame's own
        // redraw: the title lagged during a resize); a resize step sends both signals, and the
        // second finds nothing changed
        on(win, 'size-changed', () => this.resized());
        on(actor, 'notify::size', () => this.resized());
        // on Wayland an X11 window's picture is added after the window is created: stay above it
        on(actor, 'actor-added', (_, child) => {
            if (child !== this.box)
                actor.set_child_above_sibling(this.box, null);
        });
        this.destroyId = actor.connect('destroy', () => this.destroy(true));
        this.waiting = fresh;
        if (fresh)
            on(actor, 'first-frame', () => {
                this.waiting = false;
                this.update();
            });
        this.update();
    }

    // The window's own 16px icon (Muffin's mini icon, from _NET_WM_ICON or WM_HINTS), or, when
    // it has none, the icon Cinnamon's window list shows for it: XP always draws one.
    _ensureIcon(scale) {   // scale: stage pixels per theme pixel
        if (!this.icon || this.iconScale !== scale) {
            if (this.icon)
                this.icon.destroy();
            this.icon = St.TextureCache.get_default().bind_cairo_surface_property(this.win, 'mini-icon',
                                                                               Math.max(Math.round(ICON * scale), 1));
            // pixel-doubled at 2x/3x, as the themes' bitmaps
            this.icon.set_content_scaling_filters(Clutter.ScalingFilter.NEAREST, Clutter.ScalingFilter.NEAREST);
            this.iconScale = scale;
            this.box.add_child(this.icon);
        }
        // St shows the bound icon (opacity 255) once the property holds a surface
        let own = this.icon.opacity > 0;
        if (!own && !this.fallback) {
            let app = Cinnamon.WindowTracker.get_default().get_window_app(this.win);
            if (app) {
                this.fallback = app.create_icon_texture_for_window(ICON, this.win);
                this.box.add_child(this.fallback);
                this.fallbackScale = null;
            }
        } else if (own && this.fallback) {
            this.fallback.destroy();
            this.fallback = null;
        }
        return own ? this.icon : this.fallback;
    }

    // what update() depends on: the frame's size, its place in the buffer, and the client's
    // place in the frame. A theme change keeps the frame and moves the client (Muffin keeps the
    // frame rect and gives the caption's difference to the client), and Muffin re-lays out the
    // frames after gtk-theme-name has told us: keyed on the frame alone, the caption kept the
    // old theme's places.
    _key() {
        let f = this.win.get_frame_rect(), b = this.win.get_buffer_rect();
        let c = this.win.frame_rect_to_client_rect(f);
        return `${f.width},${f.height},${f.x - b.x},${f.y - b.y},${c.x - f.x},${c.y - f.y},${c.width}`;
    }
    resized() {
        if (this._key() !== this.sizeKey)
            this.update();
    }
    // one update per frame, however many of the signals above fire in it
    queueUpdate() {
        if (!this.laterId)
            this.laterId = Meta.later_add(Meta.LaterType.BEFORE_REDRAW, () => {
                this.laterId = 0;
                this.update();
                return false;
            });
    }
    update() {
        let win = this.win;
        let frame = win.get_frame_rect(), buf = win.get_buffer_rect();
        this.sizeKey = this._key();
        let client = win.frame_rect_to_client_rect(frame);
        let top = client.y - frame.y;
        let type = win.get_frame_type();
        if (top <= 0 || frame.width <= 0 || type === Meta.FrameType.BORDER) {
            this.box.hide();
            return;
        }
        let scale = windowScale();
        let maximized = win.maximized_horizontally && win.maximized_vertically;
        let tiled = !maximized && ![Meta.TileMode.NONE, Meta.TileMode.MAXIMIZED].includes(win.tile_mode);
        let s = styles(!win.appears_focused, maximized ? 'maximized' : tiled ? 'tiled' : null);
        let titleScale = type === Meta.FrameType.UTILITY || type === Meta.FrameType.MENU ? SMALL : 1;
        // theme pixels -> X pixels (scale) -> stage pixels (/ xscale)
        let xscale = xwaylandScale(this, client.width);
        let stage = scale / xscale;
        let width = Math.trunc(frame.width / stage), height = Math.trunc(top / stage);
        let m = metrics(s, titleScale);
        let g = geometry(win, m, width, height, scale);
        // the theme's places, or ones from its caption (see the top)
        let im = m.declared ? m.iconMargin : { l: g.leftFree ? g.buttonMarginR : SPACING, t: 0, b: 0 };
        let tm = m.declared ? m.titleMargin : { l: SPACING, r: SPACING };
        // XP draws the icon on windows with a system menu, not on dialogs or tool windows
        let hasIcon = type === Meta.FrameType.NORMAL;
        let iconX = (g.leftFree ? g.contentLeft : g.leftEnd) + im.l;
        let iconY = g.buttonY + Math.trunc((g.bh - ICON) / 2) + im.t - im.b;
        this.state = {
            scale, stage, s, titleScale, height, iconY,
            textX: hasIcon ? iconX + ICON + tm.l : iconX,
            textRight: g.titleRight - tm.r,
        };
        this.box.set_position(frame.x - buf.x, frame.y - buf.y);
        this.box.set_size(frame.width, top);
        this._updateTitle(frame.width, top);
        if (this.waiting)
            this.box.hide();
        else
            this.box.show();
        let icon = hasIcon ? this._ensureIcon(stage) : null;
        for (let a of [this.icon, this.fallback])
            if (a && a !== icon)
                a.hide();
        if (icon) {
            if (icon === this.fallback && this.fallbackScale !== stage) {
                // Cinnamon's icon is ICON at St's scale: size it as the caption is
                icon.set_size(Math.round(ICON * stage), Math.round(ICON * stage));
                this.fallbackScale = stage;
            }
            icon.set_position(Math.round(iconX * stage), Math.round(iconY * stage));
            // a window narrower than icon and buttons (XP's minimum width never allows one): the
            // icon is shown only whole, before the title's room ends (the gap before the
            // right-hand buttons: Muffin's title edge, titleRight, can be inside a theme's button
            // box); cut, it was a stray sliver beside the buttons
            if (iconX + ICON <= this.state.textRight)
                icon.show();
            else
                icon.hide();
        }
    }

    // The title's picture is only as wide as the text, and redrawn only when the text, its style
    // or its place changes, or while it is cut short: not at every step of a resize.
    _updateTitle(width, top) {
        let st = this.state, title = this.win.get_title() || '';
        let room = st.textRight - st.textX;
        let key = [title, st.textX, st.iconY, top, st.scale, st.stage, st.titleScale].join('|');
        if (key === this.titleKey && st.s === this.titleStyle && !this.titleCut && this.titleWidth <= room)
            return;
        this.titleKey = key;
        this.titleStyle = st.s;
        this.titleWidth = title ? titleLayout(st, title).get_pixel_extents()[1].width : 0;
        this.titleCut = this.titleWidth > room;
        let end = st.textX + Math.min(this.titleWidth, Math.max(room, 0)) + SPACING;   // SPACING: for a shadow or overhang
        this.area.set_size(Math.min(width, Math.ceil(end * st.stage)), top);
        this.area.queue_repaint();
    }

    _repaint(area) {
        let cr = area.get_context();
        let st = this.state;
        let title = this.win.get_title();
        if (st && title) {
            let layout = titleLayout(st, title);
            let [, logical] = layout.get_pixel_extents();
            let room = st.textRight - st.textX;
            if (room > 0) {
                let w = Math.min(room, logical.width);
                if (w < logical.width) {
                    layout.set_width(Pango.SCALE * w);
                    // Pango keeps at least the ellipsis, however narrow the room: it ran into
                    // the buttons, so a title that can't fit even that is left out
                    let [, cut] = layout.get_pixel_extents();
                    if (cut.width > room)
                        room = 0;
                }
            }
            if (room > 0) {
                // device scale on the target as Muffin; centred on the icon's box (where it is or
                // would be), as XP centres both in one caption rectangle. Muffin centres on the
                // whole bar, which moves against the icon when a maximized window loses its top
                // frame, so the title would sit lower beside the icon than in a normal window.
                // (on top of St's own: a scaled-framebuffer stage gives the canvas its monitor's
                // scale, which would otherwise be replaced)
                let target = cr.getTarget();
                let [dx, dy] = target.getDeviceScale();
                target.setDeviceScale(dx * st.stage, dy * st.stage);
                let y = st.iconY + Math.trunc((ICON - logical.height) / 2);
                Gtk.render_layout(st.s.title, cr, st.textX, y, layout);
            }
        }
        cr.$dispose();
    }

    destroy(actorGone) {
        for (let [obj, id] of this.signals)
            obj.disconnect(id);
        this.signals = [];
        if (this.laterId) {
            Meta.later_remove(this.laterId);
            this.laterId = 0;
        }
        this.xwin = null;
        if (!actorGone) {
            this.actor.disconnect(this.destroyId);
            this.box.destroy();
        }
        overlays.delete(this.win);
    }
}

function titleLayout(st, title) {
    // meta_ui_frame_ensure_layout: a widget's layout, ellipsized, the theme's font merged
    // with Cinnamon's titlebar-font, scaled as meta_frame_layout_apply_scale does
    let layout = layoutWidget().create_pango_layout(title);
    layout.set_ellipsize(Pango.EllipsizeMode.END);
    layout.set_auto_dir(false);
    layout.set_single_paragraph_mode(true);
    let font = st.s.title.get_property('font', st.s.title.get_state()).copy();
    if (!wmPrefs.get_boolean('titlebar-uses-system-font')) {
        let override = Pango.FontDescription.from_string(wmPrefs.get_string('titlebar-font'));
        font.merge(override, true);
    }
    font.set_size(Math.max(Math.trunc(font.get_size() * st.titleScale / st.scale), 1));
    layout.set_font_description(font);
    layout.set_width(-1);
    return layout;
}

let _layoutWidget = null;
function layoutWidget() {
    // Muffin makes the title's layout on its MetaFrames widget: any unshown widget on the
    // screen gives the same Pango context (the screen's resolution and font options)
    if (!_layoutWidget)
        _layoutWidget = new Gtk.Label();
    return _layoutWidget;
}

// Muffin's frames don't repaint when a screen provider comes or goes: their style contexts are
// invalidated, but nothing queues a draw. Its MetaFrames widget (an unmapped GtkWindow in this
// process) rethemes and redraws every frame on style-updated (meta_frames_style_updated).
function restyleFrames() {
    for (let w of Gtk.Window.list_toplevels())
        if (GObject.type_name(w.constructor.$gtype) === 'MetaFrames')
            w.emit('style-updated');
}

function track(actor, fresh) {
    let win = actor?.meta_window;
    if (!win || overlays.has(win) || win.is_override_redirect())
        return;
    overlays.set(win, new Caption(win, actor, fresh));
}

function refreshAll() {
    styleCache.clear();
    for (let c of overlays.values())
        c.xscale = 0;
    _layoutWidget = null;   // a new Pango context, at the screen's new resolution
    for (let c of overlays.values())
        c.update();
}

function init(metadata) {
}

// GTK (the frames, their screen and settings) exists only with Muffin's X11 display: from the
// start in an X11 session, once Xwayland is up in a Wayland one (Muffin draws frames only for
// X11 clients; Wayland clients draw their own title bars and are left alone).
let gtkSignals = [];

function startGtk() {
    let screen = Gdk.Screen.get_default();
    if (hideProvider || !screen)
        return;
    gtkSettings = Gtk.Settings.get_default();
    hideProvider = new Gtk.CssProvider();
    hideProvider.load_from_data(HIDE_CSS);
    Gtk.StyleContext.add_provider_for_screen(screen, hideProvider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION);
    restyleFrames();
    let on = (obj, sig, fn) => gtkSignals.push([obj, obj.connect(sig, fn)]);
    // not the window manager's map: Muffin doesn't send it for a window that starts minimized or is
    // first shown while workspaces switch
    on(global.display, 'window-created', (display, win) => track(win.get_compositor_private(), true));
    on(wmPrefs, 'changed', () => refreshAll());
    on(gtkSettings, 'notify::gtk-theme-name', () => refreshAll());
    on(gtkSettings, 'notify::gtk-xft-dpi', () => refreshAll());
    on(imports.ui.main.layoutManager, 'monitors-changed', () => refreshAll());
    for (let actor of global.get_window_actors())
        track(actor, false);
}

function stopGtk() {
    for (let [obj, id] of gtkSignals)
        obj.disconnect(id);
    gtkSignals = [];
    for (let c of [...overlays.values()])
        c.destroy(false);
    overlays.clear();
    styleCache.clear();
    _layoutWidget = null;
    if (hideProvider) {
        let screen = Gdk.Screen.get_default();
        if (screen)
            Gtk.StyleContext.remove_provider_for_screen(screen, hideProvider);
        hideProvider = null;
        restyleFrames();
    }
    gtkSettings = null;
}

function enable() {
    wmPrefs = new Gio.Settings({ schema_id: 'org.cinnamon.desktop.wm.preferences' });
    globalSignals.push([global.display, global.display.connect('x11-display-opened', () => startGtk())]);
    globalSignals.push([global.display, global.display.connect('x11-display-closing', () => stopGtk())]);
    startGtk();
}

function disable() {
    for (let [obj, id] of globalSignals)
        obj.disconnect(id);
    globalSignals = [];
    stopGtk();
    wmPrefs = null;
}
