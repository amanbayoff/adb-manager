"""Fluent building blocks shared by the pages. Everything here works in Qt's own layouts."""
from PySide6.QtCore import QEasingCurve, QEvent, QPoint, QPropertyAnimation, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QAbstractButton, QComboBox, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QProgressBar, QPushButton, QScrollArea,
                               QSizePolicy, QSlider, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from i18n import t
from qtui.theme import C, pix

NO_SAFE = Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea  # off: our title bar lies in the native title bar area


def label(text, name="", wrap=False):
    w = QLabel(text)
    w.setObjectName(name)
    w.setWordWrap(wrap)
    w.setTextFormat(Qt.TextFormat.PlainText)  # app and device names are data, never markup
    return w


def icon(name, color="fg", size=20):
    w = QLabel()
    w.setPixmap(pix(name, color, size))
    w.setFixedSize(size, size)
    return w


def button(text, ic=None, name="", click=None):
    """name: "" normal, "acc" main action, "danger" destructive, "flat" no frame."""
    b = QPushButton(("  " if ic and text else "") + text)
    b.setObjectName(name)
    if ic:
        b.setIcon(QIcon(pix(ic, {"acc": "onacc", "danger": "onerr"}.get(name, "fg"), 16)))
        b.setIconSize(QSize(16, 16))
    b.setAutoDefault(True)  # Enter works, not only Space
    if click:
        b.clicked.connect(lambda: click())
    return b


def relabel(b, text, ic):
    """New text and icon of a button that changes its meaning (start / stop)."""
    b.setText("  " + text)
    b.setIcon(QIcon(pix(ic, "onacc" if b.objectName() == "acc" else "fg", 16)))


def box(kind=QVBoxLayout, name="clear", m=(0, 0, 0, 0), gap=0):
    f = QFrame()
    f.setObjectName(name)
    f.setAttribute(NO_SAFE, False)
    lay = kind(f)
    lay.setContentsMargins(*m)
    lay.setSpacing(gap)
    return f, lay


def add(lay, *items):
    """Widgets as they are, numbers as gaps, None as a stretch."""
    for x in items:
        if x is None:
            lay.addStretch(1)
        elif isinstance(x, int):
            lay.addSpacing(x)
        else:
            lay.addWidget(x)


def line():
    f = QFrame()
    f.setObjectName("line")
    f.setFixedHeight(1)
    return f


def scroll(widget):
    a = QScrollArea()
    a.setWidgetResizable(True)
    a.setFrameShape(QFrame.Shape.NoFrame)
    a.viewport().setAutoFillBackground(False)
    a.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    a.setWidget(widget)
    widget.setAutoFillBackground(False)
    return a


def flow_row(*items, gap=8):
    """Buttons side by side, left aligned."""
    f, h = box(QHBoxLayout, gap=gap)
    add(h, *items, None)
    return f


def shadow(w):
    e = QGraphicsDropShadowEffect(w)
    e.setBlurRadius(32)
    e.setOffset(0, 8)
    e.setColor(QColor(0, 0, 0, 70))
    w.setGraphicsEffect(e)


def setting(ic, title, sub, control):
    """Windows Settings style card: icon, text, control on the right."""
    f, h = box(QHBoxLayout, "card", (16, 12, 16, 12), 14)
    n, v = box()
    add(v, label(title))
    if sub:
        v.addWidget(label(sub, "dim", wrap=True))
    add(h, icon(ic), n, control)
    h.setStretch(1, 1)
    return f


class Combo(QComboBox):
    def wheelEvent(self, e):  # scrolling the page must not change a setting
        e.ignore()

    def paintEvent(self, e):
        super().paintEvent(e)
        QPainter(self).drawPixmap(QPoint(self.width() - 26, (self.height() - 16) // 2), pix("chevron_down", "dim", 16))


class Slider(QSlider):
    def __init__(self, change, name):
        super().__init__(Qt.Orientation.Horizontal)
        self.setAccessibleName(name)
        self.setMinimumWidth(140)
        self.valueChanged.connect(change)

    def wheelEvent(self, e):  # as in Combo
        e.ignore()


class NavItem(QAbstractButton):
    """Navigation entry: icon, text, accent pill when current."""
    def __init__(self, ic, text, click):
        super().__init__()
        self.ic, self.compact, self.dot = ic, False, False
        self.setText(text)
        self.setCheckable(True)
        self.setFixedHeight(38)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.clicked.connect(lambda: click())

    def set_dot(self, on, why=""):
        """Small mark: something new waits on this page."""
        self.dot = on
        self.setAccessibleDescription(why if on else "")
        self.update()

    def set_compact(self, on):
        self.compact = on
        self.setToolTip(self.text() if on else "")
        self.update()

    def sizeHint(self):
        return QSize(44, 38)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on = self.isChecked()
        p.setPen(QPen(QColor(C["fg"]), 1) if self.hasFocus() and self.window().property("keys") else Qt.PenStyle.NoPen)
        if on or self.underMouse() or self.hasFocus():
            p.setBrush(QColor(C["sel" if on else "hover"]) if on or self.underMouse() else Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 5, 5)
        if on:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C["acc"]))
            p.drawRoundedRect(QRectF(0, 10, 3, 18), 1.5, 1.5)
        p.drawPixmap(QPoint(12, 9), pix(self.ic, "acc" if on else "fg"))
        if self.dot:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C["acc"]))
            p.drawEllipse(QRectF(27, 6, 8, 8))
        if not self.compact:
            f = self.font()
            f.setWeight(f.Weight.DemiBold if on else f.Weight.Normal)
            p.setFont(f)
            p.setPen(QColor(C["fg"]))
            r = self.rect().adjusted(44, 0, -6, 0)
            p.drawText(r, Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, r.width()))


class Tabs(QFrame):
    """Fluent selector bar: texts in a row, a short accent line under the current one."""
    def __init__(self, items, change, current=None):
        super().__init__()
        self.setObjectName("clear")
        self.setAttribute(NO_SAFE, False)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(4)
        self.change, self.items = change, {}
        for key, text in items:
            b = self.items[key] = TabItem(text, lambda k=key: self.pick(k))
            h.addWidget(b)
        h.addStretch(1)
        self.current = current or next(iter(self.items))
        self.items[self.current].setChecked(True)

    def pick(self, key, tell=True):
        self.current = key
        for k, b in self.items.items():
            b.setChecked(k == key)
        if tell:
            self.change(key)


class TabItem(QAbstractButton):
    def __init__(self, text, click):
        super().__init__()
        self.setText(text)
        self.setCheckable(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.clicked.connect(lambda: click())

    def bold(self):
        f = self.font()
        f.setWeight(f.Weight.DemiBold)
        return f

    def sizeHint(self):
        from PySide6.QtGui import QFontMetrics
        return QSize(QFontMetrics(self.bold()).horizontalAdvance(self.text()) + 18, 36)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.underMouse() or self.hasFocus() and self.window().property("keys"):
            p.setPen(QPen(QColor(C["fg"])) if self.hasFocus() and self.window().property("keys") else Qt.PenStyle.NoPen)
            p.setBrush(QColor(C["hover"]))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -3.5), 4, 4)
        if self.isChecked():
            p.setFont(self.bold())
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C["acc"]))
            p.drawRoundedRect(QRectF(self.width() / 2 - 9, self.height() - 3, 18, 3), 1.5, 1.5)
        p.setPen(QColor(C["fg" if self.isEnabled() else "stroke"]))
        p.drawText(self.rect().adjusted(0, 0, 0, -4), Qt.AlignmentFlag.AlignCenter, self.text())


class Switch(QAbstractButton):
    """Fluent toggle switch; change(bool) on every user click."""
    def __init__(self, on, change, name=""):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(bool(on))
        self.setFixedSize(44, 24)
        self.setAccessibleName(name)
        self.clicked.connect(lambda: change(self.isChecked()))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on = self.isChecked()
        if not self.isEnabled():
            p.setOpacity(0.45)
        p.setPen(QPen(QColor(C["fg"] if self.hasFocus() else C["acc"] if on else C["dim"]), 1))
        p.setBrush(QColor(C["acc"] if on else C["card"]))
        p.drawRoundedRect(QRectF(1.5, 2.5, 40, 19), 9.5, 9.5)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(C["onacc"] if on else C["dim"]))
        p.drawEllipse(QRectF(26 if on else 5, 6, 12, 12))


class Table(QTreeWidget):
    """Rows with an id each. checks: a box in the first column, a click on the row toggles it. cols: (text, width; 0 = the rest)."""
    big = False  # taller rows with a bold name

    def __init__(self, cols, checks=False, multi=True, change=None):
        super().__init__()
        self.checks, self.marks, self.change = checks, set(), change
        if checks:
            cols = [("", 34), *cols]
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        self.setAllColumnsShowFocus(True)
        self.setIconSize(QSize(20, 20))
        self.setSelectionMode(self.SelectionMode.NoSelection if checks else self.SelectionMode.ExtendedSelection if multi
                              else self.SelectionMode.SingleSelection)
        self.setHeaderLabels([c[0] for c in cols])
        h = self.header()
        h.setStretchLastSection(False)
        h.setMinimumSectionSize(40)
        for i, (_, w) in enumerate(cols):
            h.setSectionResizeMode(i, h.ResizeMode.Interactive if w else h.ResizeMode.Stretch)
            if w:
                self.setColumnWidth(i, w)
        if checks:
            self.itemClicked.connect(lambda it, _: self.toggle(it))
        elif change:
            self.itemSelectionChanged.connect(change)

    def put(self, rows):
        """rows: (id, [texts], color name or None, QPixmap or None). Id None: a group title, cannot be picked."""
        sel, top = set(self.ids()), self.verticalScrollBar().value()
        self.blockSignals(True)
        self.clear()
        for id_, texts, *more in rows:
            texts = [""] * self.checks + list(texts)
            it = QTreeWidgetItem([str(x) for x in texts])
            if id_ is None:
                it.setFlags(Qt.ItemFlag.ItemIsEnabled)
                f = self.font()
                f.setBold(True)
                it.setFont(int(self.checks), f)
            it.setData(0, Qt.ItemDataRole.UserRole, id_)
            for i, x in enumerate(texts):
                it.setToolTip(i, str(x))
                if more and more[0]:
                    it.setForeground(i, QColor(C[more[0]]))
            if self.big:  # the name stands out, the rows have air
                f = self.font()
                f.setPixelSize(f.pixelSize() + 1 if f.pixelSize() > 0 else 15)
                f.setWeight(f.Weight.DemiBold)
                it.setFont(int(self.checks), f)
                it.setSizeHint(0, QSize(0, 54))
            if len(more) > 1 and more[1]:
                it.setIcon(int(self.checks), QIcon(more[1]))
            self.addTopLevelItem(it)
            if self.checks:
                self.paint(it)
            elif id_ in sel:
                it.setSelected(True)
        self.marks &= {self.id(i) for i in self.rows()}
        self.blockSignals(False)
        self.verticalScrollBar().setValue(top)

    @staticmethod
    def id(it):
        return it.data(0, Qt.ItemDataRole.UserRole)

    def rows(self):
        return [self.topLevelItem(i) for i in range(self.topLevelItemCount())]

    def ids(self):
        """Ids of the checked (or selected) rows, in the shown order."""
        return [self.id(i) for i in self.rows() if self.id(i) is not None and (self.id(i) in self.marks if self.checks else i.isSelected())]

    def paint(self, it):
        if self.id(it) is None:
            return
        on = self.id(it) in self.marks
        it.setIcon(0, QIcon(pix("checkbox_checked" if on else "checkbox_unchecked", "acc" if on else "dim")))
        it.setData(0, Qt.ItemDataRole.AccessibleTextRole, ("☑ " if on else "☐ ") + it.text(1))

    def toggle(self, it):
        if self.id(it) is None:
            return
        self.marks ^= {self.id(it)}
        self.paint(it)
        if self.change:
            self.change()

    def check(self, ids):
        self.marks = set(ids)
        for it in self.rows():
            self.paint(it)
        if self.change:
            self.change()

    def keyPressEvent(self, e):
        if self.checks and e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return) and self.currentItem():
            return self.toggle(self.currentItem())
        super().keyPressEvent(e)


def letter(name, pkg, size):
    """Colored tile with the first letter: the icon of an app without one."""
    from PySide6.QtGui import QGuiApplication
    r = QGuiApplication.primaryScreen().devicePixelRatio()
    pm = QPixmap(int(size * r), int(size * r))
    pm.setDevicePixelRatio(r)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor.fromHsv(sum(pkg.encode()) * 37 % 360, 130, 165))
    p.drawRoundedRect(QRectF(0, 0, size, size), size * 0.22, size * 0.22)
    f = p.font()
    f.setPixelSize(int(size * 0.5))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor("#ffffff"))
    p.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, name[:1].upper())
    p.end()
    return pm


class Phone(QWidget):
    """Phone outline; shows shot (a QPixmap of the screen) or a soft wallpaper."""
    def __init__(self, w=92, h=184, shot=None, click=None):
        super().__init__()
        self.setFixedSize(w, h)
        self.shot, self.click = shot, click
        if click:
            self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, e):
        if self.click:
            self.click()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        w, h, r = self.width(), self.height(), self.width() * 0.13
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#15171c"))
        p.drawRoundedRect(QRectF(0, 0, w, h), r, r)
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(4, 4, w - 8, h - 8), r - 3, r - 3)
        p.setClipPath(clip)
        if self.shot:
            p.drawPixmap(QRectF(4, 4, w - 8, h - 8), self.shot, QRectF(self.shot.rect()))
            return
        p.fillRect(self.rect(), QColor("#5b8def"))
        p.setBrush(QColor("#a06bd6"))
        p.drawEllipse(QRectF(-w * 0.4, h * 0.45, w * 1.5, h))
        p.setBrush(QColor(255, 255, 255, 45))
        p.drawEllipse(QRectF(w * 0.3, h * 0.62, w * 1.2, h * 0.7))


def bar(value=0, top=100):
    b = QProgressBar()
    b.setTextVisible(False)
    b.setRange(0, top)
    b.setValue(value)
    b.setFixedHeight(4)
    return b


def picture(path, size):
    """QPixmap of a file, at most size px (logical), or None if it cannot be read."""
    from PySide6.QtGui import QGuiApplication
    p = QPixmap(path)
    if p.isNull():
        return None
    r = QGuiApplication.primaryScreen().devicePixelRatio()
    p = p.scaled(QSize(int(size * r), int(size * r)), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    p.setDevicePixelRatio(r)
    return p


def badge(text, kind):
    w = label(text)
    w.setStyleSheet(f'background:{C[kind + "bg"]}; color:{C[kind]}; border-radius:10px; padding:3px 9px; font-weight:600;')
    w.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    return w


class Swatch(QAbstractButton):
    """Round color button of the accent choice."""
    def __init__(self, shown, on, click):
        super().__init__()
        self.shown = shown
        self.setCheckable(True)
        self.setChecked(on)
        self.setFixedSize(28, 28)
        self.clicked.connect(lambda: click())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        ring = self.isChecked() or self.hasFocus()
        p.setPen(QPen(QColor(C["fg"]), 1 if not self.isChecked() else 2) if ring else Qt.PenStyle.NoPen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(2, 2, 24, 24))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(self.shown))
        p.drawEllipse(QRectF(6, 6, 16, 16))


class Overlay(QFrame):
    """Dimmed layer over the whole window; keeps the window's size, closes on Escape."""
    def __init__(self, win, closed=None):
        super().__init__(win)
        self.setObjectName("smoke")
        self.setAttribute(NO_SAFE, False)
        self.closed, self.back, self.gone = closed, win.focusWidget(), False
        self.setGeometry(win.rect())
        win.installEventFilter(self)

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Type.Resize:
            self.setGeometry(obj.rect())
            self.place()
        return False

    def place(self):
        pass

    def focusNextPrevChild(self, forward):  # Tab stays inside the overlay
        w = [x for x in self.findChildren(QWidget) if x.isVisible() and x.isEnabled() and x.focusPolicy() & Qt.FocusPolicy.TabFocus]
        if w:
            i = w.index(self.focusWidget()) if self.focusWidget() in w else -1
            w[(i + (1 if forward else -1)) % len(w)].setFocus(Qt.FocusReason.TabFocusReason)
        return True

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.dismiss()
        else:
            super().keyPressEvent(e)

    def dismiss(self):
        if self.gone:
            return
        self.gone = True
        self.parent().removeEventFilter(self)
        self.hide()
        self.deleteLater()
        try:
            if self.back:
                self.back.setFocus()
        except RuntimeError:  # the page behind was rebuilt meanwhile
            pass
        if self.closed:
            self.closed()


class Dialog(Overlay):
    """Message or question in the middle of the window. buttons: [(text, style name, action or None)], the main one last.
    Escape does the same as closing: no action runs. focus: index of the button that Enter presses."""
    def __init__(self, win, title, text, buttons, focus=-1, closed=None):
        super().__init__(win, closed)
        self.title, self.text = title, text
        self.f, v = box(name="flyout", m=(24, 22, 24, 22), gap=10)
        self.f.setParent(self)
        self.f.setFixedWidth(480)
        row, h = box(QHBoxLayout, gap=8)
        self.buttons = [button(tx, name=name, click=lambda act=act: self.press(act)) for tx, name, act in buttons]
        if len(self.buttons) == 1:
            h.addStretch(1)
        for b in self.buttons:
            h.addWidget(b, 1)
        inner, iv = box(m=(0, 0, 10, 0))
        body = label(text, wrap=True)
        body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        add(iv, body, None)
        self.scr = scroll(inner)
        self.body = body
        add(v, label(title, "h2", wrap=True), self.scr, 6, row)
        shadow(self.f)
        self.show()
        self.place()
        self.buttons[focus].setFocus()

    def press(self, act):
        self.dismiss()
        if act:
            act()

    def place(self):
        need = self.body.heightForWidth(480 - 48 - 12) + 4  # long lists scroll: the buttons always stay in view
        self.scr.setFixedHeight(max(24, min(need, self.height() - 190)))
        self.f.adjustSize()
        self.f.move((self.width() - self.f.width()) // 2, max(0, (self.height() - self.f.height()) // 2))


class SidePanel(Overlay):
    """Drawer from the right edge; pages put their content into self.body (a vertical layout)."""
    def __init__(self, win, title, width=420, closed=None):
        super().__init__(win, closed)
        self.w = width
        self.f, v = box(name="panel", m=(24, 18, 12, 18), gap=12)
        self.f.setParent(self)
        head, h = box(QHBoxLayout)
        self.x = button("", "dismiss", "flat", self.dismiss)
        self.x.setToolTip(t("close"))
        self.x.setAccessibleName(t("close"))
        add(h, label(title, "h2"), None, self.x)
        inner, self.body = box(gap=10, m=(0, 0, 12, 0))
        add(v, head)
        v.addWidget(scroll(inner), 1)
        self.show()
        self.place()
        self.x.setFocus()
        self.anim = QPropertyAnimation(self.f, b"pos", self)
        self.anim.setDuration(180)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.setStartValue(QPoint(self.width(), 0))
        self.anim.setEndValue(self.f.pos())
        self.anim.start()

    def place(self):
        w = min(self.w, self.width() - 40)
        if hasattr(self, "anim"):
            self.anim.stop()
        self.f.setGeometry(self.width() - w, 0, w, self.height())

    def mousePressEvent(self, e):
        if not self.f.geometry().contains(e.position().toPoint()):
            self.dismiss()


class PickPanel(SidePanel):
    """Side panel with a list to tick and one action: self.table, self.fill(rows, marks), go(ids)."""
    def __init__(self, win, title, text, cols, go_text, go, empty, width=640, closed=None, name="danger"):
        super().__init__(win, title, width, closed)
        self.empty, self.loaded = empty, False
        self.help = label(text, "dim", wrap=True)
        self.table = Table(cols, checks=True, change=self.count)
        self.note = label("", "dim", wrap=True)
        self.go = win.btn(go_text, name=name, click=lambda: go(self.table.ids()))
        self.foot, self.foot_lay = box(QHBoxLayout, gap=8)
        add(self.foot_lay, self.note, self.go)
        self.foot_lay.setStretch(0, 1)
        self.top, self.top_lay = box(gap=8)
        add(self.body, self.help, self.top)
        self.body.addWidget(self.table, 1)
        self.body.addWidget(self.foot)
        self.win = win
        self.count()

    def fill(self, rows, marks=()):
        self.loaded = True
        self.table.put(rows)
        self.table.check(marks)

    def count(self):
        n, total = len(self.table.ids()), sum(self.table.id(i) is not None for i in self.table.rows())
        self.note.setText(t("wiz.count", n=n, total=total) if total else self.empty if self.loaded else "")
        self.win.enable(self.go, n > 0)
