"""Line of the last measurements: one value over time, a mark and its value under the mouse."""
from collections import deque

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from qtui.theme import C

POINTS = 60  # two minutes


class Chart(QWidget):
    def __init__(self, name, top, unit):
        super().__init__()
        self.top, self.unit, self.values, self.x = top, unit, deque(maxlen=POINTS), None
        self.setAccessibleName(name)
        self.setMinimumHeight(70)
        self.setMouseTracking(True)

    def push(self, value):
        self.values.append(value)
        known = [x for x in self.values if x is not None]
        if known:
            self.setAccessibleDescription(f"{known[-1]:g} {self.unit}")
        self.update()

    def clear(self):
        self.values.clear()
        self.update()

    def mouseMoveEvent(self, e):
        self.x = e.position().x()
        self.update()

    def leaveEvent(self, _):
        self.x = None
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        f = p.font()
        f.setPixelSize(11)
        p.setFont(f)
        high = max([self.top, *(x for x in self.values if x is not None)])
        area = QRectF(0, 8, self.width() - 40, self.height() - 14)
        for part in (0, 0.5, 1):  # faint grid with its scale at the right
            y = area.bottom() - part * area.height()
            p.setPen(QPen(QColor(C["border"]), 1))
            p.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
            p.setPen(QColor(C["dim"]))
            p.drawText(QRectF(area.right() + 6, y - 8, 34, 16), Qt.AlignmentFlag.AlignVCenter, f"{high * part:.0f}")
        step, gap = area.width() / (POINTS - 1), POINTS - len(self.values)  # the newest is at the right edge
        dots = [None if v is None else QPointF(area.left() + (gap + i) * step, area.bottom() - v / high * area.height()) for i, v in enumerate(self.values)]
        path, pen = QPainterPath(), False
        for d in dots:  # a missing measurement leaves a gap
            if d is not None:
                path.lineTo(d) if pen else path.moveTo(d)
            pen = d is not None
        p.setPen(QPen(QColor(C["acc"]), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        known = [i for i, d in enumerate(dots) if d is not None]
        if not known:
            return
        at = known[-1] if self.x is None else min(known, key=lambda i: abs(dots[i].x() - self.x))
        p.setPen(QPen(QColor(C["card"]), 2))
        p.setBrush(QColor(C["acc"]))
        if self.x is not None:
            p.setPen(QPen(QColor(C["stroke"]), 1))
            p.drawLine(QPointF(dots[at].x(), area.top()), QPointF(dots[at].x(), area.bottom()))
            text = f"{self.values[at]:.1f}".removesuffix(".0") + f" {self.unit}"
            w = p.fontMetrics().horizontalAdvance(text) + 14
            x = min(max(0, dots[at].x() - w / 2), area.right() - w)
            r = QRectF(x, area.top() if dots[at].y() > area.center().y() else area.bottom() - 20, w, 20)
            p.setPen(QPen(QColor(C["border"]), 1))
            p.setBrush(QColor(C["card"]))
            p.drawRoundedRect(r, 4, 4)
            p.setPen(QColor(C["fg"]))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)
            p.setPen(QPen(QColor(C["card"]), 2))
            p.setBrush(QColor(C["acc"]))
        p.drawEllipse(dots[at], 4.5, 4.5)
