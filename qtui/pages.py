"""Pages of the main window. A page is Page(window, key); device_changed(phone) comes on every phone change."""
from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout

import adbcore as core
import i18n
from common import ACCENTS, CHOICES, LIMITS
from i18n import t
from qtui import theme
from qtui.widgets import NO_SAFE, Combo, Swatch, add, box, button, icon, label, scroll, setting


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
        self.lay.addWidget(label(t("nav." + key), "title"))
        self.build()

    def build(self):
        pass

    def device_changed(self, d):
        pass


class SoonPage(Page):
    """Stands in for the pages that move to the new window in stage 3."""
    def build(self):
        f, v = box(name="card", m=(24, 24, 24, 24), gap=8)
        row, h = box(QHBoxLayout, gap=8)
        add(h, button(t("find.phone"), "arrow_sync", "acc", self.win.poll),
            button(t("guide.btn"), "question_circle", click=self.win.guide), None)
        self.hint = label("", wrap=True)
        add(v, icon("wrench", "acc", 28), label(t("soon.title"), "h2"), label(t("soon.text"), "dim", wrap=True), 6, self.hint, 6, row)
        add(self.lay, f, None)
        self.device_changed(self.win.device())

    def device_changed(self, d):
        st = d and d[1]
        self.hint.setText(self.win.dev_error or (t("hint." + (st or "none")) if st in (None, "device", "unauthorized", "offline")
                                                 else t("hint.other", st=st)))


class SettingsPage(Page):
    """Language and look (stage 2); the other settings follow in stage 3. Every change works at once."""
    def combo(self, key, items):
        c = Combo()
        for value, text in items:
            c.addItem(text, value)
        c.setCurrentIndex(c.findData(self.win.cfg[key]))
        c.currentIndexChanged.connect(lambda i: self.win.set(key, c.itemData(i)))
        c.setAccessibleName(t("font" if key == "font_size" else key).rstrip(":"))
        return c

    def build(self):
        inner, v = box(gap=4)
        name = lambda k: t(k).rstrip(":")  # noqa: E731
        self.lang = self.combo("lang", i18n.LANGS.items())
        self.theme = self.combo("theme", [(m, t("theme." + m)) for m in CHOICES["theme"]])
        lo, hi = LIMITS["font_size"]
        self.size = self.combo("font_size", [(n, str(n)) for n in range(lo, hi + 1)])
        colors, h = box(QHBoxLayout, gap=2)
        self.swatches = {}
        for a in ACCENTS:
            s = self.swatches[a] = Swatch(theme.accent(a, self.win.dark())[0], a == self.win.cfg["accent"], lambda a=a: self.win.set("accent", a))
            s.setAccessibleName(f"{name('accent')} {ACCENTS.index(a) + 1}")
            h.addWidget(s)
        add(v, label(t("set.general"), "b"), 2, setting("local_language", name("lang"), "", self.lang), 10,
            label(t("set.look"), "b"), 2, setting("dark_theme", name("theme"), t("theme.help"), self.theme),
            setting("color", name("accent"), "", colors), setting("text_font_size", name("font"), "", self.size), 10,
            label(t("set.about"), "b"), 2,
            setting("info", f"ADB Manager {core.VERSION}", t("about.desc"), button(t("lic.btn"), click=self.licenses)), None)
        self.lay.addWidget(scroll(inner), 1)

    def licenses(self):
        p = self.win.panel(t("lic.btn"))
        add(p.body, label(t("lic.text"), wrap=True), None)
