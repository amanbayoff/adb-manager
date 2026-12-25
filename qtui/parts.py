"""Side panel "Components": versions of scrcpy, adb and other parts, a box to tick for each, one update button."""
from PySide6.QtCore import QSize
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QHBoxLayout

import components
from common import human
from i18n import t
from qtui.widgets import SidePanel, add, badge, bar, box, button, label, pix

COLORS = {"new": "ok", "missing": "warn", "untested": "warn", "error": "err"}


class PartsPanel(SidePanel):
    def __init__(self, win, title, width=520, closed=None):
        super().__init__(win, title, width, closed)
        self.win, self.items, self.boxes, self.marks, self.open = win, [], {}, set(), True
        self.list, self.list_lay = box(gap=8)
        self.note, self.bar = label("", "dim", wrap=True), bar()
        self.go = win.btn(t("comp.go"), "arrow_download", "acc", self.start)
        self.again = win.btn(t("check_now"), "arrow_sync", click=self.look)
        foot, h = box(QHBoxLayout, gap=8)
        add(h, self.again, None, self.go)
        add(self.body, label(t("comp.help"), "dim", wrap=True), self.list, None, self.bar, self.note, foot)
        self.look()

    def dismiss(self):
        self.open = False
        super().dismiss()

    def look(self):
        self.items = []
        self.fill()
        self.note.setText(t("comp.wait"))
        self.bar.setRange(0, 0)
        self.bar.show()
        win = self.win

        def done(items):
            win.parts_seen(items)
            if self.open and not isinstance(items, Exception):
                self.items = items
                path = win.cfg["adb"] == "path"
                self.marks = {x["id"] for x in items if x["state"] == "new" and not (path and x["id"] == "adb")
                              or x["state"] == "missing" and x["id"] != "uad"}
                self.fill()
        win.run(components.check, done)

    def fill(self):
        while self.list_lay.count():
            w = self.list_lay.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        self.boxes = {}
        for x in self.items:
            self.list_lay.addWidget(self.card(x))
        self.bar.hide()
        self.count()

    def card(self, x):
        id_, st = x["id"], x["state"]
        f, h = box(QHBoxLayout, "card", (10, 12, 16, 12), 10)
        b = self.boxes[id_] = button("", name="flat", click=lambda: self.toggle(id_))
        b.setIconSize(QSize(20, 20))
        b.setAccessibleName(t("comp." + id_))
        b.setProperty("act", True)
        self.win.enable(b, st in components.OFFER)
        mid, v = box(gap=2)
        new = "   " + t("comp.new", v=x["new"]) if x["new"] and st != "latest" else ""
        add(v, label(t("comp." + id_), "b"), label(t(f"comp.{id_}.about"), "dim", wrap=True),
            label(t("comp.now", v=x["now"] or t("comp.none")) + new))
        hint = st if st in ("untested", "error", "own") else "path" if id_ == "adb" and self.win.cfg["adb"] == "path" else ""
        if hint:
            v.addWidget(label(t("comp.hint." + hint), "dim", wrap=True))
        add(h, b, mid, badge(t("comp.st." + st), COLORS[st]) if st in COLORS else label(t("comp.st." + st), "dim"))
        h.setStretch(1, 1)
        return f

    def toggle(self, id_):
        self.marks ^= {id_}
        self.count()

    def count(self):
        for id_, b in self.boxes.items():
            on = id_ in self.marks
            can = not b.property("off")  # nothing to install: no box
            b.setIcon(QIcon(pix("checkbox_checked" if on else "checkbox_unchecked", "acc" if on else "dim")) if can else QIcon())
            b.setAccessibleDescription("☑" if on else "☐")
        self.win.enable(self.go, bool(self.marks & set(self.boxes)))
        states = {x["state"] for x in self.items}
        self.note.setText(t("comp.picked", n=len(self.marks)) if states & set(components.OFFER) else
                          t("comp.partly") if "error" in states else t("comp.nothing") if self.items else "")

    def step(self, id_, a, b):
        self.win.step(a, b)
        if self.open:
            self.bar.setRange(0, max(b, 1))
            self.bar.setValue(a)
            self.note.setText(t("comp.load", name=t("comp." + id_), a=human(a), b=human(b)))

    def start(self):
        win, items = self.win, [x for x in self.items if x["id"] in self.marks]
        if win.rec and any(x["id"] == "adb" for x in items):  # the recording runs through the adb server
            return win.info(t("comp.title"), t("comp.rec"))
        self.note.setText(t("busy", what=t("comp.busy")))
        self.bar.setRange(0, 0)
        self.bar.show()

        def done(out):
            new = {x["id"]: x["new"] for x in items}
            if self.open:
                self.look()
            else:
                win.run(components.check, win.parts_seen)
            win.info(t("comp.title") if any(out.values()) else t("comp.done"),
                     "\n".join(t("comp.fail" if e else "comp.ok", name=t("comp." + i), v=new[i], e=e) for i, e in out.items()))
        win.task(lambda: components.install_all(items, lambda *a: win.later(self.step, *a)), done, busy=t("comp.busy"))
