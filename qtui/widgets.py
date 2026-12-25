"""Fluent building blocks shared by the pages. Everything here works in Qt's own layouts."""
from PySide6.QtCore import QEasingCurve, QEvent, QPoint, QPropertyAnimation, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QComboBox, QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QPushButton, QScrollArea,
                               QSizePolicy, QVBoxLayout)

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


class NavItem(QAbstractButton):
    """Navigation entry: icon, text, accent pill when current."""
    def __init__(self, ic, text, click):
        super().__init__()
        self.ic, self.compact = ic, False
        self.setText(text)
        self.setCheckable(True)
        self.setFixedHeight(38)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.clicked.connect(lambda: click())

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
        if not self.compact:
            f = self.font()
            f.setWeight(f.Weight.DemiBold if on else f.Weight.Normal)
            p.setFont(f)
            p.setPen(QColor(C["fg"]))
            r = self.rect().adjusted(44, 0, -6, 0)
            p.drawText(r, Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, r.width()))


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
        self.closed, self.back = closed, win.focusWidget()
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
        w = [x for x in self.findChildren(QPushButton) if x.isVisible() and x.isEnabled()]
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
    """Question in the middle of the window. yes() runs only after the main button; Escape and Cancel do nothing."""
    def __init__(self, win, title, text, yes_text, yes, danger=False):
        super().__init__(win)
        self.f, v = box(name="flyout", m=(24, 22, 24, 22), gap=10)
        self.f.setParent(self)
        self.f.setFixedWidth(440)
        row, h = box(QHBoxLayout, gap=8)
        self.no = button(t("cancel"), click=self.dismiss)
        self.yes = button(yes_text, name="danger" if danger else "acc", click=lambda: (self.dismiss(), yes()))
        h.addWidget(self.no, 1)
        h.addWidget(self.yes, 1)
        add(v, label(title, "h2", wrap=True), label(text, wrap=True), 10, row)
        shadow(self.f)
        self.show()
        self.place()
        (self.no if danger else self.yes).setFocus()

    def place(self):
        self.f.adjustSize()
        self.f.move((self.width() - self.f.width()) // 2, (self.height() - self.f.height()) // 2)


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
