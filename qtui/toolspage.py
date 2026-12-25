"""Tools page: screen, keys, DNS, text, factory reset; terminal."""
import time

from PySide6.QtWidgets import QStackedWidget

import adbcore as core
import tools
from common import RESET_WORD
from i18n import t
from qtui.console import Console
from qtui.devices import field
from qtui.pages import Page
from qtui.phone import why
from qtui.scenarios import ScenarioView
from qtui.widgets import Tabs, add, box, flow_row, label, relabel, scroll, setting

DNS = (("dns.off", ""), ("dns.adguard", tools.DNS["adguard"]), ("dns.mullvad", tools.DNS["mullvad"]))


class ToolsPage(Page):
    def build(self):
        win = self.win
        self.tabs = Tabs([("main", t("tab.main")), ("scenarios", t("tab.scenarios")), ("terminal", t("tab.terminal"))], self.pick)
        inner, v = box(m=(0, 0, 8, 0), gap=4)
        name = lambda k: t(k).rstrip(":")  # noqa: E731
        self.rec = win.btn("", "video", click=self.record)
        self.power = win.btn(t("pw.title"), "power", click=lambda: win.power_menu(self.power))
        self.text = field(t("text.row"), self.send_text)
        self.text.setMinimumWidth(180)
        add(v, setting("screenshot", name("tools.screen"), "", win.btn(t("screenshot"), "screenshot", click=win.screenshot)),
            setting("video", name("tools.video"), t("rec.help"), self.rec),
            setting("power", t("pw.help"), "", self.power),
            setting("phone", name("tools.keys"), "", flow_row(*(win.btn(t("key." + k), click=lambda k=k, c=c: self.key(k, c))
                                                                for k, c in core.KEYS.items()))),
            setting("shield_checkmark", t("dns.title"), "", flow_row(*(win.btn(t(k), click=lambda h=h: self.dns(h)) for k, h in DNS))),
            setting("keyboard", t("text.row"), t("text.help"), flow_row(self.text, win.btn(t("text.send"), click=self.send_text))),
            setting("broom", name("tools.cache"), "", win.btn(t("cache.clear"), "broom", click=win.clear_cache)),
            setting("document_text", name("tools.logs"), "", win.btn(t("dump.save"), "save", click=win.dump_log)),
            setting("delete", name("tools.freset"), "", win.btn(t("freset.btn"), name="danger", click=self.factory_reset)), None)
        self.console = Console(win)
        self.stack = QStackedWidget()
        self.stack.setObjectName("clear")
        self.stack.addWidget(scroll(inner))
        self.scenarios = ScenarioView(win)
        self.stack.addWidget(self.scenarios)
        self.stack.addWidget(self.console)
        self.lay.addWidget(self.tabs)
        self.lay.addWidget(self.stack, 1)
        self.paint_rec()

    def open(self, tab):
        self.tabs.pick(tab)

    def pick(self, key):
        self.stack.setCurrentIndex(("main", "scenarios", "terminal").index(key))
        if key == "terminal":
            self.console.cmd.setFocus()

    def keep(self):
        c = self.console
        c.stop()
        return self.tabs.current, c.modes.current, c.out.toPlainText(), c.cmd.text()

    def restore(self, state):
        if state:
            tab, mode, text, cmd = state
            self.console.modes.pick(mode, tell=False)
            self.console.out.setPlainText(text)
            self.console.cmd.setText(cmd)
            self.console.paint()
            self.tabs.pick(tab)

    def device_changed(self, d):
        c = self.console
        if c.proc and c.serial != self.win.ready():  # the lines of one phone must not pass for another's
            c.stop()

    def closing(self):
        self.console.stop()

    def key(self, name, code):
        s = self.win.need()
        if s:
            self.win.run_act(t("key.log", k=t("key." + name)), core.key, s, code)

    # --- screen recording ---
    def paint_rec(self):
        relabel(self.rec, t("rec.stop" if self.win.rec else "rec.start"), "stop" if self.win.rec else "video")

    def record(self):
        win = self.win
        if win.rec:  # stop: ask where to save, then pull
            (s, proc), win.rec = win.rec, None
            self.paint_rec()
            dest = win.save_file(t("video.save"), time.strftime("video_%Y%m%d_%H%M%S.mp4"), "MP4 (*.mp4)")
            # as a task even without dest: its rm must finish before a new recording can start
            return win.run_act(t("rec.title"), core.record_stop, s, proc, dest or None)
        s = win.need()
        if s:
            try:
                win.rec = (s, core.record_start(s))
            except OSError as e:
                return win.error(t("rec.title"), t("error.x", e=e))
            self.paint_rec()
            core.log(t("rec.started"))
            win.say(t("rec.started"))

    # --- DNS and text ---
    def dns(self, host):
        win, s = self.win, self.win.need()
        if s:
            win.run_act(t("dns.title"), tools.dns_set, s, host,
                        done=lambda: win.info(t("dns.title"), t("dns.done", host=host) if host else t("dns.done_off")))

    def send_text(self):
        s, text = self.win.need(), self.text.text()
        if s and text and not self.win.busy:
            self.win.run_act(t("text.send"), tools.send_text, s, text, done=self.text.clear)

    # --- factory reset ---
    def factory_reset(self):
        """No root: adb cannot reset. Guided: step 1 remove Google accounts (FRP), step 2 open the reset screen.
        Step 2 stays locked until the phone has no Google account and the word is typed: a reset must never cause an FRP lock."""
        win, s, title = self.win, self.win.need(), t("freset.title")
        if not s:
            return
        p = self.reset = win.panel(title, 480)
        p.clear = False
        p.state = label(t("frp.checking"), "dim", wrap=True)
        p.accounts = win.btn(t("frp.open"), "people", click=lambda: accounts())
        p.word = field(name=t("freset.type", word=RESET_WORD))
        p.go = win.btn(t("freset.go"), name="danger", click=lambda: go())
        add(p.body, label(t("freset.text"), wrap=True), 10, label(t("frp.step1"), "b"), p.state, p.accounts,
            win.btn(t("frp.recheck"), "arrow_sync", click=lambda: check()), 10, label(t("frp.step2"), "b"),
            label(t("freset.type", word=RESET_WORD), wrap=True), p.word, p.go, None)
        core.log(t("freset.opened"))

        def paint():
            win.enable(p.go, p.clear and p.word.text().strip().upper() == RESET_WORD)
        p.word.textChanged.connect(lambda: paint())

        def check():
            p.clear = False
            paint()

            def done(found):
                if p.gone:
                    return
                p.clear = found == []
                p.state.setText(t("frp.unknown") if found is None else t("frp.has") + "\n•  " + "\n•  ".join(found) if found else t("frp.none"))
                p.state.setObjectName("ok" if p.clear else "err")
                p.state.style().polish(p.state)
                win.enable(p.accounts, bool(found))
                paint()
            win.task(lambda: core.google_accounts(s), done, busy=t("frp.checking"))

        def accounts():
            win.run_act(t("frp.open"), core.open_accounts, s, done=lambda: win.info(title, t("frp.opened")))

        def go():
            if not p.clear:  # belt and braces: the button is already locked
                return win.info(title, t("frp.locked"))
            p.dismiss()

            def work():
                ok, out = core.open_reset(s)
                win.result(t("freset.log", how=out if ok else "—"), ok, out)
                return ok, out

            def done(r):
                ok, out = r
                win.info(title, t("freset.where") + ("\n\n" + t("freset.main") if out == "settings" else "") if ok else why(out))
            win.task(work, done, busy=title)
        check()
