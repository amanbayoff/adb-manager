"""Journal page: what the program did; history with undo."""
from PySide6.QtWidgets import QPlainTextEdit

import tools
from i18n import t
from qtui.pages import Page
from qtui.widgets import PickPanel, add


class JournalPage(Page):
    def build(self):
        win = self.win
        self.set_sub(t("journal.actions"))
        add(self.head, win.btn("LogCat", "window_console", click=self.logcat), win.btn(t("dump.save"), "save", click=win.dump_log),
            win.btn(t("hist.title"), "history", "acc", self.history))
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setMaximumBlockCount(1000)
        self.text.setAccessibleName(t("journal.actions"))
        self.text.setPlainText("\n".join(win.loglines))
        self.lay.addWidget(self.text, 1)
        self.end = True

    def shown(self):
        if self.end:  # the newest line first time in sight
            bar = self.text.verticalScrollBar()
            bar.setValue(bar.maximum())
            self.end = False

    def log_line(self, log):
        self.text.appendPlainText(log)

    def logcat(self):
        self.win.show_page("tools")
        tools_ = self.win.pages["tools"]
        tools_.open("terminal")
        if not tools_.console.proc:
            tools_.console.modes.pick("logcat")
            tools_.console.start()

    def history(self):
        """Actions on apps that can be taken back."""
        win, title, entries = self.win, t("hist.title"), tools.history()

        def what(e):
            return t("hist." + e["action"], what=", ".join(dict.fromkeys(t("perm." + tools.GROUP_OF[x]) for x in tools.history_perms(e))))

        def fill():
            p.fill([(i, [e.get("time", ""), what(e), f"{win.app_label(e['pkg'])} ({e['pkg']})", e["serial"]],
                     None if e["serial"] == win.ready() and tools.can_undo(e) else "dim") for i, e in reversed([*enumerate(entries)])])

        def undo(ids):
            s = win.need()
            todo = [i for i in ids if entries[i]["serial"] == s and tools.can_undo(entries[i])]  # newest first, as shown
            if not s:
                return
            if not todo:
                return win.info(title, t("hist.cannot"))

            def work():
                gone, fails = [], []
                for i in todo:
                    e = entries[i]
                    ok, out = tools.undo(s, e)
                    win.result(f"{t('hist.undo')} {e['pkg']}", ok, out)
                    (gone if ok else fails).append(i if ok else (e["pkg"], out))
                return gone, fails

            def done(r):
                for i in sorted(r[0], reverse=True):
                    del entries[i]
                tools.history_save(entries)
                if not p.gone:
                    fill()
                win.report(title, r[1])
                win.reload_apps()
            win.ask(title, t("hist.ask", n=len(todo)), t("hist.do"), lambda: win.task(work, done, busy=t("hist.undo")))
        p = win.panel(title, t("hist.help"), [(t("col.time"), 130), (t("col.action"), 150), (t("col.name"), 0), (t("col.serial"), 120)],
                      t("hist.undo"), undo, t("hist.empty"), kind=PickPanel, width=760, name="acc")
        fill()


