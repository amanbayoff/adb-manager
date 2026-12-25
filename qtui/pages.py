"""Pages of the main window. A page is Page(window, key); device_changed(phone) comes on every phone change."""
from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout
from shiboken6 import isValid

from i18n import t
from qtui.widgets import NO_SAFE, add, box, button, icon, label


class Page(QFrame):
    sub = ""  # i18n key of the line under the title

    def __init__(self, win, key):
        super().__init__()
        self.win = win
        self.setObjectName("clear")
        self.setAttribute(NO_SAFE, False)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(12)
        row, self.head = box(QHBoxLayout, gap=8)  # build() adds the page's buttons at the right
        self.title, tl = box(gap=0)
        self.subtitle = label("", "dim")
        self.subtitle.hide()
        add(tl, label(t("nav." + key), "title"), self.subtitle)
        add(self.head, self.title, None)
        self.lay.addWidget(row)
        self.build()

    def set_sub(self, text):
        self.subtitle.setText(text)
        self.subtitle.setVisible(bool(text))

    def run(self, fn, then):
        """Window.run whose result is dropped if this page was rebuilt meanwhile (another language or theme)."""
        self.win.run(fn, lambda r: then(r) if isValid(self) else None)

    def build(self):
        pass

    def shown(self):
        """The user opened the page (also when it was open already)."""

    def device_changed(self, d):
        pass

    def log_line(self, line):
        """A new line of the action log."""

    def keep(self):
        """What the page must remember when the window is rebuilt; given to restore() of the new page."""

    def restore(self, state):
        pass

    def closing(self):
        """The window closes: stop what still runs."""


class SoonPage(Page):
    """Stands in for the pages that come with a later stage."""
    def build(self):
        f, v = box(name="card", m=(24, 24, 24, 24), gap=8)
        row, h = box(QHBoxLayout, gap=8)
        add(h, button(t("find.phone"), "arrow_sync", "acc", self.win.poll),
            button(t("guide.btn"), "question_circle", click=self.win.guide), None)
        self.hint = label("", wrap=True)
        add(v, icon("wrench", "acc", 28), label(t("soon.title"), "h2"), label(t("soon.text"), "dim", wrap=True), 6, self.hint, 6, row)
        add(self.lay, f, None)
        self.device_changed(None)

    def device_changed(self, d):
        self.hint.setText(self.win.device_hint())
