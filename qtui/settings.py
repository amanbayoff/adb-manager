"""Settings page. Every change works at once."""
from PySide6.QtWidgets import QHBoxLayout

import adbcore as core
import i18n
from common import ACCENTS, CHOICES, LIMITS
from i18n import t
from qtui import theme
from qtui.pages import Page
from qtui.widgets import Combo, Swatch, add, box, button, label, scroll, setting


class SettingsPage(Page):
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
