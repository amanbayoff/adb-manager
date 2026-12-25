"""Settings page. Every change works at once."""
import os
import shutil
import time

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QPlainTextEdit

import adbcore as core
import i18n
import tools
from common import ACCENTS, CHOICES, DEFAULTS, LIMITS, URL, autostart, human, res
from i18n import t
from qtui import config, theme
from qtui.pages import Page
from qtui.widgets import Combo, Swatch, Switch, add, badge, box, button, flow_row, label, scroll, setting


class SettingsPage(Page):
    def combo(self, key, items):
        c = Combo()
        for value, text in items:
            c.addItem(text, value)
        c.setCurrentIndex(c.findData(self.win.cfg[key]))
        c.currentIndexChanged.connect(lambda i: self.win.set(key, c.itemData(i)))
        c.setAccessibleName(t({"font_size": "font", "adb": "set.adb.src"}.get(key, key)).rstrip(":"))
        return c

    def switch(self, ic, key, sub="", title=None):
        """Row of an on/off setting that needs no rebuild."""
        name = title or t(key).rstrip(":")
        w = self.switches[key] = Switch(self.win.cfg[key], lambda on: self.win.put(key, on), name)
        return setting(ic, name, sub, w)

    def build(self):
        win, name = self.win, lambda k: t(k).rstrip(":")
        inner, v = box(m=(0, 0, 8, 0), gap=4)
        self.switches = {}
        self.lang = self.combo("lang", i18n.LANGS.items())
        self.theme = self.combo("theme", [(m, t("theme." + m)) for m in CHOICES["theme"]])
        lo, hi = LIMITS["font_size"]
        self.size = self.combo("font_size", [(n, str(n)) for n in range(lo, hi + 1)])
        lo, hi = LIMITS["alpha"]
        steps = sorted({*range(lo, hi + 1, 10), win.cfg["alpha"]}, reverse=True)
        self.alpha = self.combo("alpha", [(n, f"{n} %") for n in steps])
        self.adb = self.combo("adb", [(k, t("adb." + k)) for k in ("folder", "path")])
        self.adb.currentIndexChanged.connect(self.adb_changed)
        colors, h = box(QHBoxLayout, gap=2)
        self.swatches = {}
        for a in ACCENTS:
            s = self.swatches[a] = Swatch(theme.accent(a, win.dark())[0], a == win.cfg["accent"], lambda a=a: win.set("accent", a))
            s.setAccessibleName(f"{name('accent')} {ACCENTS.index(a) + 1}")
            h.addWidget(s)
        on = autostart()
        self.auto = Switch(on, self.set_autostart, t("autostart"))
        self.auto.setEnabled(on is not None)
        self.own = label("", "dim", wrap=True)
        add(v, label(t("set.general"), "b"), 2, setting("local_language", name("lang"), "", self.lang),
            self.switch("arrow_sync", "auto_update"), setting("desktop", t("autostart"), t("autostart.no") if on is None else "", self.auto), 10,
            label(t("set.look"), "b"), 2, setting("dark_theme", name("theme"), t("theme.help"), self.theme),
            setting("color", name("accent"), "", colors), setting("text_font_size", name("font"), "", self.size),
            setting("eye", t("alpha").split(",")[0], "", self.alpha), 10,
            label(t("set.work"), "b"), 2, self.switch("chat", "quiet", t("quiet.help")), self.switch("save", "backup_apk", "", t("apkcopy.setting")),
            setting("usb", t("set.adb.src"), "", self.adb), self.switch("power", "kill_adb"), self.switch("history", "keep_history"),
            self.switch("phone_link_setup", "wifi_auto", t("wifi_auto.help")),
            setting("delete", t("set.wifi"), "", button(t("clear_history"), click=self.clear_history)), 10,
            label(t("set.cache"), "b"), 2)
        f, c = box(name="card", m=(16, 12, 16, 14), gap=8)
        add(c, label(t("own.help"), wrap=True), self.own, flow_row(win.btn(t("own.clear"), "broom", click=self.clear_own)))
        self.parts_new = badge(t("comp.has"), "ok")
        parts = setting("arrow_download", t("comp.title"), t("comp.sub"),
                        flow_row(self.parts_new, win.btn(t("comp.open"), "arrow_sync", click=win.parts)))
        self.paint_parts()
        add(v, f, 10, label(t("set.about"), "b"), 2,
            setting("info", f"ADB Manager {core.VERSION}", t("about.desc") + "\n" + t("about.license"),
                    flow_row(win.btn(t("check_now"), "arrow_sync", "acc", win.check_update))),
            parts, setting("globe", "GitHub", URL, button(t("open"), click=lambda: QDesktopServices.openUrl(QUrl(URL)))),
            setting("document_text", t("lic.btn"), "", button(t("open"), click=self.licenses)),
            setting("heart_pulse", t("diag.file"), "", win.btn(t("save"), "save", click=self.save_diagnostics)),
            setting("arrow_reset", t("set.reset"), "", button(t("reset.btn"), click=self.reset)), None)
        self.scr = scroll(inner)
        self.lay.addWidget(self.scr, 1)
        self.fresh = True

    def paint_parts(self):
        self.parts_new.setVisible(self.win.cfg["comp_new"])

    def keep(self):
        return self.scr.verticalScrollBar().value()

    def restore(self, state):
        QTimer.singleShot(0, self, lambda: self.scr.verticalScrollBar().setValue(state or 0))  # after the layout knows its height

    def shown(self):
        if self.fresh:  # reads the size of folders: once per opening of the page is enough
            self.fresh = False
            self.paint_own()

    def licenses(self):
        p = self.win.panel(t("lic.btn"))
        full, folder = QPlainTextEdit(), res(os.path.join("third_party", "qt"))  # also inside the exe: an update replaces only the exe
        full.setReadOnly(True)
        full.setAccessibleName(t("lic.btn"))
        names = sorted(os.listdir(folder), key=lambda n: (n != "NOTICE.txt", n != "LGPL-3.0.txt", n))
        text = []
        for n in names:
            with open(os.path.join(folder, n), encoding="utf-8") as f:
                text.append(f"=== {n} ===\n\n{f.read()}")
        with open(res(os.path.join("third_party", "vbcable", "NOTICE.txt")), encoding="utf-8") as f:
            text.append("=== VB-CABLE ===\n\n" + f.read())
        full.setPlainText("\n\n".join(text))
        add(p.body, label(t("lic.text"), wrap=True))
        p.body.addWidget(full, 1)

    def adb_changed(self):
        if self.win.cfg["adb"] == "path" and not shutil.which("adb"):
            self.win.info("adb", t("adb.path_missing"))

    def set_autostart(self, on):
        ok = autostart(on) == on
        core.log(t(("autostart.on" if on else "autostart.off") if ok else "autostart.fail"))
        if not ok:
            self.auto.setChecked(not on)
            self.win.error(t("autostart"), t("autostart.fail"))

    def clear_history(self):
        self.win.put("history", [])
        self.win.put("wifi_names", [])
        if "devices" in self.win.pages:
            self.win.pages["devices"].fill_history()
        core.log(t("history.cleared"))
        self.win.say(t("history.cleared"))

    def reset(self):
        def go():
            for k, val in DEFAULTS.items():
                if k not in ("lang", "comp_checked", "comp_new"):  # the user reads this language: keep it
                    self.win.cfg[k] = val
            config.save(self.win.cfg)
            self.win.apply_soon()
        self.win.ask(t("set.reset"), t("reset.ask"), t("reset.btn"), go, danger=True)

    # --- this program's cache ---
    def paint_own(self):
        def done(items):
            if not isinstance(items, Exception):
                self.own.setText("\n".join([t("own.dir", p=core.data_dir()), *(f"{t('own.' + k)}: {human(n)}" for k, _, n in items),
                                            t("own.total", n=human(sum(n for _, _, n in items)))]))
        self.run(core.own_cache, done)

    def clear_own(self):
        win = self.win

        def done(freed):
            win.icons_ok.clear()
            win.icons_try.clear()
            win.labels.clear()
            win.pics.clear()
            win.icons_changed()
            core.log(t("own.logged", n=human(freed)))
            self.paint_own()
            win.info(t("own.title"), t("own.done", n=human(freed)))
        win.ask(t("own.title"), t("own.ask"), t("do.clear"), lambda: win.task(core.clear_own_cache, done), danger=True)

    def save_diagnostics(self):
        win, s = self.win, self.win.ready()
        path = win.save_file(t("diag.file"), time.strftime("adb-manager-diag-%Y%m%d-%H%M.txt"), "TXT (*.txt)")
        if path:
            win.task(lambda: tools.diagnostics(s), lambda text: win.write_file(path, text), busy=t("diag.file"))
