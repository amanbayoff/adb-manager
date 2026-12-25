"""Diagnostics page: check of a phone, live monitor, animation speed and density."""
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QGridLayout, QPlainTextEdit, QStackedWidget

import adbcore as core
import tools
from common import human
from i18n import t
from qtui.chart import Chart
from qtui.devices import field
from qtui.pages import Page
from qtui.widgets import Table, Tabs, add, box, flow_row, label, relabel, scroll, setting

MONITOR_MS = 2000  # pause between two measurements
CHARTS = (("cpu", 100, "%"), ("mem", 100, "%"), ("temp", 60, "°C"), ("fps", 60, ""))  # key, top of the scale, unit


class DiagPage(Page):
    def build(self):
        win = self.win
        self.tabs = Tabs([(k, t("diag." + k)) for k in ("check", "monitor", "speed")], self.pick)
        self.stack = QStackedWidget()
        self.stack.setObjectName("clear")
        self.lay.addWidget(self.tabs)
        self.lay.addWidget(self.stack, 1)
        self.report = win.btn(t("report.run"), "document_text", click=self.run_report)
        self.head.addWidget(self.report)

        f, v = box(gap=8)
        self.rows, self.speed_for, self.of = [], None, win.ready()  # of: whose results are shown
        self.table = Table([(t("col.param"), 260), (t("col.value"), 0)], multi=False)
        add(v, flow_row(win.btn(t("chk.run"), "shield_checkmark", "acc", lambda: self.check(tools.check_phone, "chk.run")),
                        win.btn(t("net.run"), "globe", click=lambda: self.check(tools.network, "net.run")),
                        win.btn(t("sens.run"), "search", click=lambda: self.check(sensors, "sens.run")),
                        win.btn(t("screen.run"), "phone", click=self.screen_test)), label(t("diag.help"), "dim", wrap=True))
        v.addWidget(self.table, 1)
        self.stack.addWidget(f)

        f, v = box(gap=12)
        self.on, self.prev, self.serial = False, None, None
        self.timer = QTimer(self, interval=MONITOR_MS, singleShot=True, timeout=self.measure)
        self.go = win.btn("", "play", "acc", self.toggle)
        self.live = {}
        add(v, flow_row(self.go))
        cards, g = box(QGridLayout, gap=12)
        for n, (key, top, unit) in enumerate(CHARTS):
            c, cv = box(name="card", m=(16, 12, 16, 12), gap=4)
            self.live[key] = label("—", "h2", wrap=True), Chart(t("mon." + key), top, unit)
            add(cv, label(t("mon." + key), "dim", wrap=True), self.live[key][0])
            cv.addWidget(self.live[key][1], 1)
            g.addWidget(c, n // 2, n % 2)
        self.power = label("", "dim", wrap=True)
        v.addWidget(cards, 1)
        v.addWidget(self.power)
        self.stack.addWidget(scroll(f))
        self.paint_go()

        f, v = box(m=(0, 0, 8, 0), gap=4)
        self.density = field(name=t("speed.density"))
        self.density.setFixedWidth(80)
        self.now = label("", "dim", wrap=True)
        add(v, label(t("speed.help"), "dim", wrap=True), 6,
            setting("play", t("speed.anim"), "", flow_row(*(win.btn(t(k), click=lambda x=x: self.animation(x)) for k, x in (
                ("speed.off", "0"), ("speed.fast", "0.5"), ("speed.normal", "1.0"))))),
            setting("text_font_size", t("speed.density"), "", flow_row(self.density, win.btn(t("apply"), click=self.set_density),
                                                                      win.btn(t("speed.reset"), click=lambda: self.set_density(0)))),
            6, flow_row(win.btn(t("speed.read"), "arrow_sync", click=self.read_speed)), self.now, None)
        self.stack.addWidget(scroll(f))

    def keep(self):
        self.stop()
        return self.tabs.current, self.rows

    def restore(self, state):
        if state:
            self.fill(state[1])
            self.tabs.pick(state[0])

    def closing(self):
        self.stop()

    def pick(self, key):
        self.stack.setCurrentIndex(("check", "monitor", "speed").index(key))
        if key != "monitor":
            self.stop()
        if key == "speed" and self.win.ready() and self.speed_for != self.win.ready() and not self.win.busy:
            self.read_speed()

    def device_changed(self, d):
        s = self.win.ready()
        if self.on and self.serial != s:
            self.stop()
        if s and self.of not in (None, s):  # another phone: nothing of the previous one may stay in sight
            self.fill([])
            self.power.clear()
            for text, line in self.live.values():
                text.setText("—")
                line.clear()
            self.density.clear()
            self.now.clear()
            self.speed_for = None
            if self.tabs.current == "speed" and self.isVisible():
                self.pick("speed")
        self.of = s or self.of

    # --- checks ---
    def fill(self, rows):
        """rows: (i18n key or "", value[, "ok" | "warn"])."""
        self.rows = rows
        self.table.put([(i, [t(r[0]) if r[0] else "", r[1]], {"warn": "err", "ok": "ok"}.get(r[2] if len(r) > 2 else "")) for i, r in enumerate(rows)])

    def check(self, fn, key):
        s = self.win.need()
        if s:
            self.win.task(lambda: fn(s), lambda rows: self.fill(rows) if self.win.ready() == s else None, busy=t(key))

    def screen_test(self):
        s = self.win.need()
        if s:
            self.win.run_act(t("screen.run"), tools.screen_test, s, done=lambda: self.win.info(t("screen.run"), t("screen.how")))

    def run_report(self):
        win, s = self.win, self.win.need()

        def done(text):
            p = win.panel(t("report.title"), 640)
            p.text = QPlainTextEdit(text)
            p.text.setReadOnly(True)

            def save():
                path = win.save_file(t("report.title"), "report.txt", "TXT (*.txt)")
                if path:
                    win.write_file(path, text)
            p.body.addWidget(p.text, 1)
            p.body.addWidget(win.btn(t("save"), "save", "acc", save))
        if s:
            win.task(lambda: tools.report(s), done, busy=t("report.run"))

    # --- live monitor ---
    def paint_go(self):
        relabel(self.go, t("stop" if self.on else "mon.start"), "stop" if self.on else "play")

    def toggle(self):
        if self.on:
            return self.stop()
        self.serial = self.win.need()
        if self.serial:
            self.on, self.prev = True, None
            for _, line in self.live.values():
                line.clear()
            self.paint_go()
            self.measure()

    def stop(self):
        self.on = False
        self.timer.stop()
        self.paint_go()

    def measure(self):
        s = self.serial

        def done(r):
            if not self.on or s != self.win.ready():
                return
            if isinstance(r, Exception):
                core.log(str(r))
                self.win.say(str(r))
                return self.stop()
            cpu, mem, fps = tools.cpu_percent(self.prev and self.prev["cpu"], r["cpu"]), r["mem"], tools.fps(self.prev and self.prev["frames"], r["frames"])
            self.prev = r
            for key, text, value in (("cpu", None if cpu is None else f"{cpu} %", cpu),
                                     ("mem", mem and t("storage.of", used=human(mem[0]), total=human(mem[1])), mem and 100 * mem[0] / mem[1]),
                                     ("temp", None if r["temp"] is None else f"{r['temp']:.1f} °C", r["temp"]),
                                     ("fps", None if fps is None else f"{fps} · {self.win.app_label(r['frames'][0])}", fps)):
                self.live[key][0].setText(text or "—")
                self.live[key][1].push(value)
            self.power.setText("" if r["level"] is None else f"{t('mon.bat')}: {r['level']} %")
            self.timer.start()
        self.run(lambda: {**tools.sample(s), "frames": tools.frames(s)}, done)

    # --- speed ---
    def read_speed(self):
        s = self.win.need()

        def done(r):
            self.speed_for = s
            self.density.setText(str(r["density"] or ""))
            self.now.setText(t("speed.now", anim=r["anim"], d=r["density"], f=r["physical"]))
        if s:
            self.win.task(lambda: tools.speed_get(s), done, busy=t("diag.speed"))

    def animation(self, value):
        s = self.win.need()
        if s:
            self.win.run_act(t("speed.anim"), tools.set_animation, s, value, done=self.read_speed)

    def set_density(self, value=None):
        win, s, text = self.win, self.win.need(), self.density.text().strip()
        if not s:
            return
        if value is None:
            if not text.isdecimal():
                return win.info(t("speed.density"), t("speed.range"))
            value = int(text)
        win.run_act(t("speed.density"), lambda: tools.set_density(s, value, tools.speed_get(s)["physical"]), done=self.read_speed)


def sensors(s):
    return [("", name) for name in tools.sensors(s)] or [("sens.run", "?")]
