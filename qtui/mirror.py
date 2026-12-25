"""Mirroring page: the phone's screen in a window on the PC (scrcpy)."""
from PySide6.QtWidgets import QHBoxLayout

import adbcore as core
from adbcore import APP_VIEWS
from i18n import t
from qtui.pages import Page
from qtui.widgets import Combo, Switch, add, box, flow_row, label, scroll, setting

LISTS = (("scrset.size", "scrcpy_size", (1024, 1280, 1600, 1920), "maximize"), ("scrset.fps", "scrcpy_fps", (30, 60, 90, 120), "video"),
         ("scrset.bitrate", "scrcpy_bitrate", (2, 4, 8, 12, 16, 24), "arrow_download"))
SWITCHES = (("scrset.off", "scrcpy_off", "eye_off"), ("scrset.awake", "scrcpy_awake", "eye"), ("scrset.touches", "scrcpy_touches", "add"))


class MirrorPage(Page):
    def build(self):
        win = self.win
        inner, v = box(m=(0, 0, 8, 0), gap=4)
        f, c = box(name="card", m=(20, 18, 20, 18), gap=8)
        self.go = win.btn(t("mirror.btn"), "desktop", "acc", self.start)
        self.state = label("")
        row, h = box(QHBoxLayout, gap=14)
        add(h, self.go, self.state, None)
        self.none = label(t("mirror.none"), "err", wrap=True)
        add(c, label(t("mirror.about"), wrap=True), 4, row, self.none, 6, label(t("mirror.keys"), "b"),
            label(t("mirror.k1"), "dim", wrap=True), label(t("mirror.k2"), "dim", wrap=True))
        a, c = box(name="card", m=(20, 18, 20, 18), gap=8)
        self.app = win.btn(t("appwin.choose"), "window_new", "acc", win.pick_app)
        self.view = Combo()
        for k in APP_VIEWS:
            self.view.addItem(t("appwin." + k), k)
        self.view.setCurrentIndex(self.view.findData(win.cfg["app_view"]))
        self.view.setAccessibleName(t("appwin.view"))
        self.view.currentIndexChanged.connect(lambda i: win.put("app_view", self.view.itemData(i)))
        add(c, label(t("appwin.title"), "b"), label(t("appwin.about"), wrap=True), flow_row(self.app, label(t("appwin.view") + ":"), self.view),
            label(t("appwin.view.help"), "dim", wrap=True))
        add(v, f, 4, a, 10, label(t("scrset.title"), "b"), label(t("scrset.help"), "dim", wrap=True), 4)
        for key, cfg, values, ic in LISTS:
            box_ = Combo()
            for x in (0, *values):
                box_.addItem(str(x) if x else t("scrset.auto"), x)
            box_.setCurrentIndex(max(0, box_.findData(win.cfg[cfg])))
            box_.setAccessibleName(t(key))
            box_.currentIndexChanged.connect(lambda i, b=box_, cfg=cfg: win.put(cfg, b.itemData(i)))
            v.addWidget(setting(ic, t(key), "", box_))
        for key, cfg, ic in SWITCHES:
            v.addWidget(setting(ic, t(key), "", Switch(win.cfg[cfg], lambda on, cfg=cfg: win.put(cfg, on), t(key))))
        add(v, setting("keyboard", t("scrset.uhid"), t("scrset.uhid.help"),
                       flow_row(win.btn(t("scrset.layouts"), click=self.layouts),
                                Switch(win.cfg["scrcpy_uhid"], self.set_uhid, t("scrset.uhid")))), None)
        self.lay.addWidget(scroll(inner), 1)
        self.shown()

    def shown(self):
        found = bool(core.find_tool("scrcpy"))
        self.state.setText(t("mirror.found" if found else "mirror.missing"))
        self.state.setObjectName("ok" if found else "err")
        self.state.style().polish(self.state)
        self.none.setVisible(not found)
        self.win.enable(self.go, found)
        self.win.enable(self.app, found)

    def start(self):
        win, s = self.win, self.win.need()
        if s:  # returns error text or None
            def done(err):
                if err:
                    return win.error("scrcpy", err)
                core.log(t("scrcpy.started"))
                win.check_input(s)
            win.task(lambda: core.scrcpy(s, win.cfg), done, busy=t("nav.mirror"))

    def set_uhid(self, on):
        self.win.put("scrcpy_uhid", on)
        if on:
            self.win.info(t("scrset.uhid"), t("scrset.uhid.steps"))

    def layouts(self):
        s = self.win.need()
        if s:
            self.win.run_act(t("scrset.layouts"), core.open_settings, s, "HARD_KEYBOARD_SETTINGS")


