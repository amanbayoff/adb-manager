"""Running processes: a tab of the Apps page."""
from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout

import adbcore as core
from common import human
from i18n import t
from qtui.widgets import NO_SAFE, Table, add, box, button, label

COLORS = {"native": "dim", "crit": "err", "sys": "warn", "user": None}


class ProcsView(QFrame):
    def __init__(self, page):
        super().__init__()
        self.page, self.win = page, page.win
        self.procs, self.extra, self.loaded = [], (), None
        self.setObjectName("clear")
        self.setAttribute(NO_SAFE, False)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        self.table = Table([(t("col.proc"), 0), (t("col.pid"), 70), (t("col.mem"), 90), (t("col.user"), 90)], checks=True, change=self.paint)
        self.note = label("", "dim", wrap=True)
        self.stop = self.win.btn(t("proc.stop"), "stop", click=self.stop_picked)
        self.kill = self.win.btn(t("act.uninstall"), "delete", "danger", self.uninstall)
        row, h = box(QHBoxLayout, gap=8)
        add(h, self.stop, self.kill, None, button(t("reload"), "arrow_sync", click=self.load))
        v.addWidget(self.table, 1)
        add(v, self.note, row)
        self.paint()

    def shown(self):
        s = self.win.ready()
        if s and self.loaded != s:
            self.load()
        elif not s:
            self.loaded, self.procs = None, []
            self.fill()

    def load(self):
        s = self.win.need()
        if not s:
            return
        self.loaded = s

        def done(r):
            if self.win.ready() == s:
                self.procs, self.extra = r
                self.fill()
        self.win.task(lambda: (core.processes(s), core.home_and_ime(s)), done, busy=t("tab.procs"))

    def kind(self, p):
        """native (no package: needs root) | crit (never stopped) | sys | user."""
        if not p["pkg"]:
            return "native"
        if core.protected(p["pkg"], self.extra):
            return "crit"
        return "user" if p["own"] else "sys"

    def fill(self):
        q, groups = self.page.q.text().strip().lower(), {True: [], False: []}
        for p in sorted(self.procs, key=lambda p: -p["rss"]):
            pkg = p["pkg"]
            name = self.win.app_label(pkg) + p["name"][len(pkg):] if pkg else p["name"]  # keep ":service"
            if q in f"{name} {p['name']}".lower():
                groups[bool(p["own"])].append((p["pid"], [name, p["pid"], human(p["rss"] * 1024), p["user"]], COLORS[self.kind(p)],
                                               self.page.icon(pkg, 20) if pkg else None))
        self.table.put([r for own, key in ((True, "proc.guser"), (False, "proc.gsys")) if groups[own]
                        for r in [(None, [f"{t(key)} ({len(groups[own])})"]), *groups[own]]])
        self.paint()

    def picked(self):
        ids = set(self.table.ids())
        return [p for p in self.procs if p["pid"] in ids]

    def paint(self):
        kinds = {self.kind(p) for p in self.picked()}
        self.note.setText(t("proc.native" if kinds == {"native"} else "proc.crit" if kinds == {"crit"} else "proc.help"))
        for b in (self.stop, self.kill):
            self.win.enable(b, bool(kinds & {"sys", "user"}))

    def apps(self):
        """Packages of the picked processes that may be touched."""
        return list(dict.fromkeys(p["pkg"] for p in self.picked() if self.kind(p) in ("sys", "user")))

    def uninstall(self):
        """Delete the apps behind the processes (same questions as in the app list)."""
        s, pkgs = self.win.need(), self.apps()
        if s and pkgs:
            self.win.task(lambda: core._pm(s, "-s", "-u"), lambda system: self.page.do("uninstall", pkgs, system), busy=t("tab.procs"))

    def stop_picked(self):
        win, s, pkgs, title = self.win, self.win.need(), self.apps(), t("proc.title")
        if not s or not pkgs:
            return
        skip = [f"{p['name']} — " + t("proc.native" if self.kind(p) == "native" else "proc.crit")
                for p in self.picked() if self.kind(p) in ("native", "crit")]
        text = t("proc.ask", n=len(pkgs)) + f"\n\n{self.page.names(pkgs)}" + (
            "\n\n" + t("proc.skipped") + "\n" + "\n".join(skip[:10]) if skip else "")

        def done(fails):
            win.report(title, fails)
            self.load()
        go = lambda: self.page.each(title, pkgs, core.force_stop, done)  # noqa: E731
        if any(self.kind(p) == "sys" for p in self.picked()):  # a system app may be needed now
            win.ask(t("proc.sys_title"), text + "\n\n" + t("proc.sys_text"), t("proc.stop"), go, danger=True)
        elif win.cfg["quiet"] and not skip:
            go()
        else:
            win.ask(title, text, t("proc.stop"), go)
