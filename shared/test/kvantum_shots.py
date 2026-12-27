#!/usr/bin/env python3
"""Draw a Kvantum theme's controls with Qt, off screen.

usage: kvantum_shots.py QT THEME-DIR OUT-DIR    (QT: 5 or 6; the scale is QT_SCALE_FACTOR's)

THEME-DIR is the built theme (its Kvantum/ folder is used, through a throwaway XDG_CONFIG_HOME).
Writes OUT-DIR/PART.png, one control in one state on magenta, for kvantum_compare.py, and
gallery.png, a window of real widgets, to look at.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

QT, THEME, OUT = sys.argv[1], Path(sys.argv[2]).resolve(), Path(sys.argv[3])
NAME = THEME.name
conf = tempfile.TemporaryDirectory()
kv = Path(conf.name, "Kvantum")
kv.mkdir()
(kv / NAME).symlink_to(THEME / "Kvantum")
(kv / "kvantum.kvconfig").write_text(f"[General]\ntheme={NAME}\n")
os.environ.update(XDG_CONFIG_HOME=conf.name, QT_QPA_PLATFORM="offscreen", QT_STYLE_OVERRIDE="")
os.environ.pop("QT_QPA_PLATFORMTHEME", None)

if QT == "5":
    from PyQt5 import QtCore, QtGui, QtWidgets as W
    QtCore.QCoreApplication.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps)
else:
    from PyQt6 import QtCore, QtGui, QtWidgets as W
Qt, S = QtCore.Qt, W.QStyle
E = S.StateFlag
SCALE = int(os.environ.get("QT_SCALE_FACTOR", "1"))

app = W.QApplication(["kvantum-shots", "-style", "kvantum"])
if "kvantum" not in app.style().objectName().lower() and "Kvantum" not in app.style().metaObject().className():
    sys.exit(f"Qt {QT} did not load the kvantum style")
font = QtGui.QFont("DejaVu Sans")
font.setPixelSize(11)
app.setFont(font)
OUT.mkdir(parents=True, exist_ok=True)
style = app.style()
keep = []                        # widgets the options point at
places = {"run": [int(QT), SCALE, int(QtCore.qVersion().split(".")[1])]}      # and where the parts of a picture are


def image(w, h):
    img = QtGui.QImage(w * SCALE, h * SCALE, QtGui.QImage.Format.Format_ARGB32_Premultiplied)
    img.setDevicePixelRatio(SCALE)
    img.fill(QtGui.QColor("#ff00ff"))
    return img


def shot(name, size, draw):
    img = image(*size)
    p = QtGui.QPainter(img)
    draw(p, QtCore.QRect(0, 0, *size))
    p.end()
    img.save(str(OUT / f"{name}.png"))


def option(cls, widget, rect, state):
    o = cls()
    o.initFrom(widget)
    o.styleObject = None
    o.rect, o.state = rect, E.State_Enabled | E.State_Active | state
    return o


NONE = E.State_None
STATES = {"normal": E.State_Raised, "hover": E.State_MouseOver, "pressed": E.State_Sunken, "checked": E.State_On}


def window(widget):
    widget.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    widget.show()
    keep.append(widget)
    return widget


def parts():
    push, check, radio = window(W.QPushButton("x")), window(W.QCheckBox("x")), window(W.QRadioButton("x"))
    for state, flag in STATES.items():
        def button(p, r, flag=flag):
            o = option(W.QStyleOptionButton, push, r, flag)
            o.text = " "
            style.drawControl(S.ControlElement.CE_PushButtonBevel, o, p, push)
        shot(f"button-{state}", (120, 23), button)
        shot(f"button-tall-{state}", (90, 46), button)
        tool = window(W.QToolButton())
        tool.setAutoRaise(True)

        def toolbutton(p, r, flag=flag, tool=tool):
            o = option(W.QStyleOptionToolButton, tool, r, flag | E.State_AutoRaise)
            style.drawPrimitive(S.PrimitiveElement.PE_PanelButtonTool, o, p, tool)
        if state != "normal":
            shot(f"tool-{state}", (40, 22), toolbutton)
    for state in ("normal", "hover"):
        for value, on in (("off", E.State_Off), ("on", E.State_On), ("mixed", E.State_NoChange)):
            for kind, prim, w in (("check", S.PrimitiveElement.PE_IndicatorCheckBox, check),
                                  ("radio", S.PrimitiveElement.PE_IndicatorRadioButton, radio)):
                if (kind, value) != ("radio", "mixed"):
                    shot(f"{kind}-{value}-{state}", (13, 13), lambda p, r, f=STATES[state] | on, prim=prim, w=w:
                         style.drawPrimitive(prim, option(W.QStyleOptionButton, w, r, f), p, w))

    for orient in ("vertical", "horizontal"):
        o_ = getattr(Qt.Orientation, orient.capitalize())
        bar = W.QScrollBar(o_)
        bar.setRange(0, 100)
        bar.setPageStep(50)
        bar.setValue(50)
        ext = style.pixelMetric(S.PixelMetric.PM_ScrollBarExtent, None, bar)
        bar.resize(*((ext, 120) if orient == "vertical" else (120, ext)))
        window(bar)
        shot(f"scroll-{orient}", (bar.width(), bar.height()), lambda p, r, bar=bar: bar.render(p, QtCore.QPoint()))
        sl = W.QSlider(o_)
        sl.setRange(0, 10)
        sl.setValue(5)
        sl.setTickPosition(W.QSlider.TickPosition.TicksBelow)
        sl.resize(*((27, 111) if orient == "vertical" else (111, 27)))
        window(sl)
        shot(f"slider-{orient}", (sl.width(), sl.height()), lambda p, r, sl=sl: sl.render(p, QtCore.QPoint()))

    combo = window(W.QComboBox())
    combo.addItem("")
    h = combo.sizeHint().height()
    # as QComboBox sets them: Selected is the keyboard focus, On the open list
    for state, flag in (("normal", NONE), ("hover", E.State_MouseOver), ("focus", E.State_Selected),
                        ("open", E.State_On)):
        def box(p, r, flag=flag):
            o = option(W.QStyleOptionComboBox, combo, r, flag)
            o.subControls = S.SubControl.SC_All
            style.drawComplexControl(S.ComplexControl.CC_ComboBox, o, p, combo)
        shot(f"combo-{state}", (100, h), box)
    line = window(W.QLineEdit())
    line.resize(100, line.sizeHint().height())

    def edit(p, r):
        o = option(W.QStyleOptionFrame, line, r, NONE)
        o.lineWidth = 1
        style.drawPrimitive(S.PrimitiveElement.PE_PanelLineEdit, o, p, line)
    shot("edit", (100, line.height()), edit)
    spin = window(W.QSpinBox())
    spin.resize(80, spin.sizeHint().height())

    def spinner(p, r):
        o = option(W.QStyleOptionSpinBox, spin, r, NONE)
        o.subControls, o.frame = S.SubControl.SC_All, True
        o.stepEnabled = W.QAbstractSpinBox.StepEnabledFlag.StepUpEnabled | \
            W.QAbstractSpinBox.StepEnabledFlag.StepDownEnabled
        style.drawComplexControl(S.ComplexControl.CC_SpinBox, o, p, spin)
    shot("spin", (80, spin.height()), spinner)

    prog = W.QProgressBar()
    prog.setTextVisible(False)
    prog.setValue(50)
    prog.resize(166, 13)
    window(prog)
    shot("progress", (166, 13), lambda p, r: prog.render(p, QtCore.QPoint()))
    head = window(W.QHeaderView(Qt.Orientation.Horizontal))
    for state in ("normal", "hover", "pressed"):
        def header(p, r, state=state):
            o = option(W.QStyleOptionHeader, head, r, STATES[state])
            o.orientation, o.position = Qt.Orientation.Horizontal, W.QStyleOptionHeader.SectionPosition.End
            style.drawControl(S.ControlElement.CE_HeaderSection, o, p, None)
        shot(f"header-{state}", (90, 20), header)
    for sign, flag in (("plus", NONE), ("minus", E.State_Open)):
        tree = window(W.QTreeView())
        shot(f"tree-{sign}", (9, 9), lambda p, r, flag=flag, tree=tree: style.drawPrimitive(
            S.PrimitiveElement.PE_IndicatorBranch,
            option(W.QStyleOptionViewItem, tree, r, E.State_Children | flag), p, tree))
    row = window(W.QListWidget())
    for name, flag in (("selected", E.State_HasFocus | E.State_Selected), ("selected-inactive", E.State_Selected)):
        def selected(p, r, flag=flag, name=name):
            o = option(W.QStyleOptionViewItem, row, r, flag)
            if name == "selected-inactive":
                o.state &= ~E.State_Active
            o.showDecorationSelected = True
            # (without the widget: its window is never the active one here)
            style.drawPrimitive(S.PrimitiveElement.PE_PanelItemViewItem, o, p, None)
        shot(f"row-{name}", (60, 16), selected)
    menu = W.QMenu()
    keep.append(menu)
    for name, flag in (("hot", E.State_Selected), ("normal", NONE)):
        def item(p, r, flag=flag):
            o = option(W.QStyleOptionMenuItem, menu, r, flag)
            o.menuItemType = W.QStyleOptionMenuItem.MenuItemType.Normal
            style.drawControl(S.ControlElement.CE_MenuItem, o, p, menu)
        shot(f"menuitem-{name}", (100, 20), item)
    tabs = W.QTabWidget()
    for t in ("First tab", "Second", "Third"):
        tabs.addTab(W.QWidget(), t)
    tabs.resize(240, 80)
    window(tabs)
    shot("tabs", (240, 80), lambda p, r: tabs.render(p, QtCore.QPoint()))
    bar = tabs.tabBar()
    places["tabs"] = [[(q := bar.tabRect(i).translated(bar.pos())).x(), q.y(), q.width(), q.height()] for i in range(3)]


def gallery():
    icon = lambda n: style.standardIcon(getattr(S.StandardPixmap, n))  # noqa: E731
    main = W.QMainWindow()
    main.setWindowTitle(NAME)
    names = main.menuBar()
    menu = names.addMenu("&File")
    menu.addAction(icon("SP_DialogOpenButton"), "&Open...\tCtrl+O")
    menu.addAction("Save &as...")
    menu.addSeparator()
    for text, on in (("Status bar", True), ("Word wrap", False)):
        a = menu.addAction(text)
        a.setCheckable(True)
        a.setChecked(on)
    group = QtGui.QActionGroup(main) if QT == "6" else W.QActionGroup(main)
    a = menu.addAction("Bullet")
    a.setCheckable(True)
    group.addAction(a)
    a.setChecked(True)
    menu.addMenu("Recent").addAction("x")
    menu.addAction("Disabled").setEnabled(False)
    names.addMenu("&Edit")
    names.addMenu("Disabled").setEnabled(False)
    tb = main.addToolBar("bar")
    for n in ("SP_ArrowBack", "SP_ArrowForward", "SP_DirHomeIcon"):
        tb.addAction(icon(n), n)
    tb.addSeparator()
    b = W.QToolButton()
    b.setText("Folders")
    b.setCheckable(True)
    b.setChecked(True)
    tb.addWidget(b)
    b = W.QToolButton()
    b.setText("Views")
    b.setMenu(W.QMenu())
    b.setPopupMode(W.QToolButton.ToolButtonPopupMode.MenuButtonPopup)
    tb.addWidget(b)
    b = W.QToolButton()
    b.setText("raised")
    central = W.QWidget()
    grid = W.QGridLayout(central)
    row = W.QHBoxLayout()
    default = W.QPushButton("Default")
    default.setDefault(True)
    checked, off, menued, flat = (W.QPushButton(t) for t in ("Checked", "Disabled", "Menu", "Flat"))
    checked.setCheckable(True)
    checked.setChecked(True)
    off.setEnabled(False)
    menued.setMenu(W.QMenu(menued))
    flat.setFlat(True)
    for w in (W.QPushButton("Button"), default, checked, off, menued, flat, b):
        row.addWidget(w)
    grid.addLayout(row, 0, 0, 1, 2)
    box = W.QGroupBox("Group box")
    v = W.QGridLayout(box)
    for c, enabled in enumerate((True, False)):
        for r_, (cls, state) in enumerate(((W.QCheckBox, 0), (W.QCheckBox, 2), (W.QCheckBox, 1), (W.QRadioButton, 0),
                                           (W.QRadioButton, 2))):
            w = cls(cls.__name__[1:])
            w.setAutoExclusive(False)
            if cls is W.QCheckBox:
                w.setTristate(state == 1)
                w.setCheckState((Qt.CheckState.Unchecked, Qt.CheckState.PartiallyChecked, Qt.CheckState.Checked)[state])
            else:
                w.setChecked(bool(state))
            w.setEnabled(enabled)
            v.addWidget(w, r_, c)
    grid.addWidget(box, 1, 0)
    tabs = W.QTabWidget()
    form = W.QWidget()
    f = W.QFormLayout(form)
    for enabled in (True, False):
        e, c, ce, s = W.QLineEdit("Text field"), W.QComboBox(), W.QComboBox(), W.QSpinBox()
        c.addItems(["Drop-down list", "two"])
        ce.setEditable(True)
        ce.addItems(["Editable", "two"])
        for n, w in (("Edit", e), ("Combo", c), ("Editable", ce), ("Spin", s)):
            w.setEnabled(enabled)
            f.addRow(n, w)
    for t, w in (("Selected", form), ("Other", W.QWidget()), ("Third", W.QWidget())):
        tabs.addTab(w, t)
    grid.addWidget(tabs, 1, 1)
    tree = W.QTreeWidget()
    tree.setHeaderLabels(["Name", "Size", "Type"])
    top = W.QTreeWidgetItem(tree, ["My Computer", "", "Folder"])
    for i in range(12):
        W.QTreeWidgetItem(top, [f"File {i}", f"{i} KB", "File"])
    W.QTreeWidgetItem(W.QTreeWidgetItem(tree, ["Closed", "", "Folder"]), ["x"])
    top.setExpanded(True)
    tree.setCurrentItem(top.child(1))
    tree.setSortingEnabled(True)
    grid.addWidget(tree, 2, 0)
    side = W.QVBoxLayout()
    for enabled in (True, False):
        s = W.QSlider(Qt.Orientation.Horizontal)
        s.setRange(0, 10)
        s.setValue(4)
        s.setTickPosition(W.QSlider.TickPosition.TicksBelow)
        s.setEnabled(enabled)
        side.addWidget(s)
        p = W.QProgressBar()
        p.setValue(60)
        p.setEnabled(enabled)
        side.addWidget(p)
    d = W.QDial()
    d.setFixedSize(50, 50)
    side.addWidget(d)
    t = W.QPlainTextEdit("\n".join(["Some longer text that needs both scroll bars, " * 3] * 9))
    t.setLineWrapMode(W.QPlainTextEdit.LineWrapMode.NoWrap)
    side.addWidget(t)
    grid.addLayout(side, 2, 1)
    mdi = W.QMdiArea()
    for t in ("Inactive", "Active"):
        m = mdi.addSubWindow(W.QTextEdit(t))
        m.setWindowTitle(t)
        m.resize(240, 90)
        m.move(20 + 260 * (t == "Active"), 8)
    mdi.setFixedHeight(120)
    grid.addWidget(mdi, 3, 0, 1, 2)
    main.setCentralWidget(central)
    main.statusBar().showMessage("Status bar")
    main.resize(720, 760)
    window(main)
    app.setActiveWindow(main) if QT == "5" else main.activateWindow()
    default.setFocus()
    menu.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    menu.popup(QtCore.QPoint(0, 0))
    menu.setActiveAction(menu.actions()[1])
    tip = W.QLabel("x")
    keep.append(tip)
    for _ in range(5):
        app.processEvents()
    a, b = main.grab(), menu.grab()
    img = QtGui.QImage(a.width() + b.width() + 12 * SCALE, a.height(), QtGui.QImage.Format.Format_ARGB32)
    img.fill(QtGui.QColor("#7a96a6"))
    p = QtGui.QPainter(img)
    a.setDevicePixelRatio(1), b.setDevicePixelRatio(1)
    p.drawPixmap(0, 0, a)
    p.drawPixmap(a.width() + 6 * SCALE, 10, b)
    p.end()
    img.save(str(OUT / "gallery.png"))


parts()
(OUT / "places.json").write_text(json.dumps(places))
gallery()
print(f"Qt {QtCore.qVersion()} at {SCALE}x: {len(list(OUT.glob('*.png')))} pictures", flush=True)
os._exit(0)                      # Qt's teardown order isn't ours to test
