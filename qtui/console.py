"""Terminal: phone shell, adb, fastboot and live logcat."""
import queue
import threading

from PySide6.QtCore import QTimer
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QListWidget, QPlainTextEdit, QVBoxLayout

import adbcore as core
from common import MAX_LINES, QUICK
from i18n import t
from qtui.devices import field
from qtui.widgets import NO_SAFE, Tabs, add, box, button, label, relabel

MONO = "font-family: 'Cascadia Mono', Consolas, monospace;"


class Console(QFrame):
    def __init__(self, win):
        super().__init__()
        self.win, self.proc = win, None
        self.setObjectName("clear")
        self.setAttribute(NO_SAFE, False)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        self.modes = Tabs([("shell", "Shell"), ("logcat", "LogCat"), ("fastboot", "Fastboot")], self.set_mode)
        self.find_q = field(t("find"), self.find)
        self.find_q.setMaximumWidth(220)
        top, h = box(QHBoxLayout, gap=8)
        add(h, self.modes, None, self.find_q)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setMaximumBlockCount(MAX_LINES)  # logcat never ends: only the tail is kept
        self.out.setStyleSheet(MONO)
        self.out.setAccessibleName(t("tab.terminal"))
        side, q = box(gap=6)
        side.setFixedWidth(200)
        self.quick = QListWidget()
        self.quick.setAccessibleName(t("quick.title"))
        mine = win.cfg.get("quick")
        self.quick.addItems(mine if isinstance(mine, list) and all(isinstance(x, str) for x in mine) else QUICK)
        self.quick.itemActivated.connect(lambda it: self.pick(it.text()))
        self.quick.itemClicked.connect(lambda it: self.pick(it.text()))
        plus, minus = button("", "add", click=self.add_quick), button("", "subtract", click=self.del_quick)
        for b, key in ((plus, "quick.add"), (minus, "quick.del")):
            b.setToolTip(t(key))
            b.setAccessibleName(t(key))
        pm, p = box(QHBoxLayout, gap=6)
        p.addWidget(plus, 1)
        p.addWidget(minus, 1)
        q.addWidget(label(t("quick.title"), "dim"))
        q.addWidget(self.quick, 1)
        q.addWidget(pm)
        mid, m = box(QHBoxLayout, gap=10)
        m.addWidget(self.out, 1)
        m.addWidget(side)
        self.cmd = field(t("console.hint"), self.run_cmd, t("quick.title"))
        self.cmd.setStyleSheet(MONO)
        self.go = win.btn(t("run"), "play", "acc", self.run_cmd)
        copy, clear = button("", "copy", click=self.copy), button("", "broom", click=self.out.clear)
        for b, key in ((copy, "copy"), (clear, "clear")):
            b.setToolTip(t(key))
            b.setAccessibleName(t(key))
        row, r = box(QHBoxLayout, gap=8)
        add(r, self.cmd, self.go, copy, clear)
        r.setStretch(0, 1)
        v.addWidget(top)
        v.addWidget(mid, 1)
        v.addWidget(row)
        if not core.find_tool("fastboot"):
            self.modes.items["fastboot"].setEnabled(False)
            self.modes.items["fastboot"].setToolTip(t("fb.none"))
        self.timer = QTimer(self, interval=100, timeout=self.pump)

    def write(self, text):
        self.out.appendPlainText(text.rstrip("\n"))  # follows the end only if the user has not scrolled up

    def set_mode(self, mode):
        self.stop()
        self.paint()
        self.write("— " + t("mode." + mode))
        self.cmd.setFocus()

    def paint(self):
        log = self.modes.current == "logcat"
        relabel(self.go, t("stop" if self.proc else "start" if log else "run"), "stop" if self.proc else "play")

    # --- commands ---
    def run_cmd(self):
        mode, cmd, win = self.modes.current, self.cmd.text().strip(), self.win
        if self.proc:  # also a streaming "adb logcat" typed in the shell mode
            return self.stop()
        if mode == "logcat":
            return self.start(cmd)
        if not cmd or win.busy:
            return
        word, _, rest = cmd.partition(" ")
        if mode == "shell" and word.lower() in ("adb", "adb.exe"):
            return self.run_adb(rest.strip())
        if mode == "fastboot":  # any word: "-s SERIAL flash ..." or "--slot all erase ..." must also ask
            go = lambda: self.execute(cmd, lambda: core.fastboot(cmd), mode, cmd, 120)  # noqa: E731
            if core.fb_dangerous(cmd):
                return win.ask("Fastboot", t("fb.ask", cmd=cmd), t("run"), go, danger=True)
            return go()
        s = win.need()
        if not s:
            return
        go = lambda: self.execute(cmd, lambda: core.shell(s, cmd), mode, cmd, 60)  # noqa: E731
        if core.shell_dangerous(cmd):
            return win.ask("adb", t("adb.ask", cmd="shell " + cmd), t("run"), go, danger=True)
        go()

    def run_adb(self, rest):
        """«adb <rest>» as typed (devices, shell <cmd>, logcat, pull...)."""
        try:
            args = core.adb_args(self.win.ready(), rest)
        except ValueError as e:
            return self.write(f"$ adb {rest}\n{e}")
        except LookupError:
            return self.win.need()
        sub = core.adb_sub(args)
        if sub == "logcat" and "-d" not in args:  # streams until stopped; always the chosen phone
            return self.start(" ".join(args[args.index("logcat") + 1:]))
        shown = "pair ***" if sub == "pair" else rest  # the pairing code is a secret
        go = lambda: self.execute("adb " + rest, lambda: core.run(args, timeout=120), "adb", shown, 120)  # noqa: E731
        if core.adb_dangerous(args):
            return self.win.ask("adb", t("adb.ask", cmd=rest), t("run"), go, danger=True)
        go()

    def execute(self, cmd, work, mode, shown, s):
        self.write(f"$ {cmd}")
        core.log(t("console.log", mode=mode, cmd=shown))

        def done(r):
            ok, out = r
            self.write(t("timeout") if "timed out" in out else out or (t("empty") if ok else t("error")))
            if not ok:
                self.write(t("cmd.failed"))
        self.win.task(work, done, busy=t("busy.cmd", cmd=shown, s=s))

    # --- live logcat ---
    def start(self, args=""):
        s = self.win.need()
        if not s:
            return
        try:
            proc = self.proc = core.logcat(s, args)
            self.serial = s
        except (OSError, ValueError) as e:
            return self.write(t("logcat.fail", e=e))
        core.log(t("logcat.started") + (t("logcat.filter", f=args) if args else ""))
        q = self.lines = queue.SimpleQueue()

        def reader():
            for text in proc.stdout:
                q.put(text)
            q.put(None)  # end of stream
        threading.Thread(target=reader, daemon=True).start()
        self.timer.start()
        self.paint()

    def pump(self):
        """Every 100 ms: one insert for all new lines, so a fast logcat cannot freeze the window."""
        new = []
        while len(new) < MAX_LINES and not self.lines.empty():
            new.append(self.lines.get())
        end = new[-1:] == [None]
        text = "".join(new[:-1] if end else new)
        if text:
            self.write(text)
        if end:  # ended by itself (phone gone)
            self.stop()

    def stop(self):
        proc, self.proc = self.proc, None
        self.timer.stop()
        if proc:
            proc.kill()
            self.write(t("logcat.stopped"))
            self.paint()

    # --- text ---
    def copy(self):
        cur = self.out.textCursor()  # nothing selected: everything
        QApplication.clipboard().setText(cur.selection().toPlainText() if cur.hasSelection() else self.out.toPlainText())

    def find(self):
        q = self.find_q.text()
        if q and not self.out.find(q):  # from the last match on, then from the top
            self.out.moveCursor(QTextCursor.MoveOperation.Start)
            if not self.out.find(q):
                self.win.say(t("notfound", q=q))

    # --- quick commands ---
    def pick(self, cmd):
        self.cmd.setText(cmd)
        self.cmd.setFocus()

    def saved(self):
        return [self.quick.item(i).text() for i in range(self.quick.count())]

    def add_quick(self):
        cmd = self.cmd.text().strip()
        if not cmd:
            self.win.info(t("quick.title"), t("quick.help"))
        elif cmd not in self.saved():
            self.quick.addItem(cmd)
            self.win.put("quick", self.saved())

    def del_quick(self):
        if self.quick.currentRow() >= 0:
            self.quick.takeItem(self.quick.currentRow())
            self.win.put("quick", self.saved())
