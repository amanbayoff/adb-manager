"""Scenarios and actions on several phones at once."""
import os
import threading
import time

from PySide6.QtWidgets import QFrame, QHBoxLayout, QVBoxLayout

import adbcore as core
import scenario
from i18n import t
from qtui.devices import field
from qtui.phone import why
from qtui.widgets import NO_SAFE, Combo, Table, add, box, button, flow_row, label, scroll

READY = ("install", "shot", "cache", "reboot")  # one-step actions offered without making a scenario


class ScenarioView(QFrame):
    """List of the saved scenarios."""
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setObjectName("clear")
        self.setAttribute(NO_SAFE, False)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        inner, self.list = box(m=(0, 0, 8, 0), gap=6)
        v.addWidget(scroll(inner))
        self.fill()

    def fill(self):
        win = self.win
        while self.list.count():
            w = self.list.takeAt(0).widget()
            if w:
                w.deleteLater()
        add(self.list, label(t("sc.help"), "dim", wrap=True),
            flow_row(button(t("sc.new"), "add", "acc", lambda: win.edit_scenario()), button(t("sc.many"), "people", click=lambda: win.fleet())), 6)
        for i, x in enumerate(win.scenarios()):
            f, h = box(QHBoxLayout, "card", (16, 10, 14, 10), 10)
            names, n = box(gap=2)
            add(n, label(x["name"], "b", wrap=True), label("  →  ".join(map(scenario.text, x["steps"])), "dim", wrap=True))
            add(h, names, win.btn(t("sc.run"), "play", click=lambda i=i: win.fleet(i)))
            h.setStretch(0, 1)
            for ic, key, fn in (("wrench", "sc.edit", win.edit_scenario), ("delete", "sc.del", win.delete_scenario)):
                b = button("", ic, click=lambda fn=fn, i=i: fn(i))
                b.setToolTip(t(key))
                b.setAccessibleName(f"{t(key)}: {x['name']}")
                h.addWidget(b)
            self.list.addWidget(f)
        self.list.addStretch(1)


class ScenarioMixin:
    """Window methods."""
    def scenarios(self):
        return scenario.clean(self.cfg.get("scenarios"))

    def store_scenarios(self, items):
        self.put("scenarios", items)
        if "tools" in self.pages:
            self.pages["tools"].scenarios.fill()

    def delete_scenario(self, i):
        items = self.scenarios()
        self.ask(t("sc.del"), t("sc.del.ask", name=items[i]["name"]), t("act.uninstall"),
                 lambda: self.store_scenarios(items[:i] + items[i + 1:]), danger=True)

    def edit_scenario(self, i=None):
        items, steps = self.scenarios(), []
        p = self.panel(t("sc.edit" if i is not None else "sc.new"), 520)
        name = field(name=t("sc.name"))
        if i is not None:
            name.setText(items[i]["name"])
            steps += items[i]["steps"]
        table = Table([(t("sc.steps"), 0)], multi=False)
        table.setHeaderHidden(True)
        table.setMinimumHeight(150)
        kind, app, arg = Combo(), Combo(), field(name=t("sc.arg"))
        for k in scenario.ARGS:
            kind.addItem(t("sc." + k), k)
        kind.setAccessibleName(t("sc.step"))
        app.setEditable(True)
        app.setAccessibleName(t("sc.app"))
        for pkg, title in sorted(self.labels.get(self.serial, ({}, {}))[0].items(), key=lambda x: x[1].lower()):
            app.addItem(f"{title} ({pkg})", pkg)
        app.setCurrentIndex(-1)
        app.lineEdit().setPlaceholderText("com.example.app")
        pick = button(t("sc.file"), "folder", click=lambda: arg.setText(self.open_file(t("sc.file"), "APK (*.apk)") or arg.text()))
        p.steps, p.name, p.kind, p.app, p.arg, p.table = steps, name, kind, app, arg, table

        def paint(row=None):
            table.put([(n, [f"{n + 1}.  {scenario.text(x)}"]) for n, x in enumerate(steps)])
            if row is not None and steps:
                table.setCurrentItem(table.rows()[max(0, min(row, len(steps) - 1))])

        def choose():
            need = scenario.ARGS[kind.currentData()]
            app.setVisible(need == "app")
            arg.setVisible(need in ("apk", "text", "sec"))
            pick.setVisible(need == "apk")
            arg.setPlaceholderText({"sec": t("sc.sec"), "text": "input keyevent 26", "apk": "app.apk"}.get(need, ""))

        def plus():
            do = kind.currentData()
            need, shown = scenario.ARGS[do], app.currentIndex()
            value = "" if not need else arg.text().strip() if need != "app" else \
                app.itemData(shown) if shown >= 0 and app.itemText(shown) == app.currentText() else app.currentText().strip()
            bad = scenario.bad_step(do, value)
            if bad:
                return self.info(t("sc.step"), bad)
            steps.append([do, value])
            arg.clear()
            paint(len(steps) - 1)

        def move(by):
            it = table.currentItem()
            n = table.id(it) if it else -1
            if n >= 0 and 0 <= n + by < len(steps):
                steps[n], steps[n + by] = steps[n + by], steps[n]
                paint(n + by)

        def minus():
            it = table.currentItem()
            if it:
                n = table.id(it)
                del steps[n]
                paint(n)

        def save():
            title = name.text().strip()
            if not title or not steps:
                return self.info(t("sc.new"), t("sc.empty"))
            new = {"name": title, "steps": [list(x) for x in steps]}
            p.dismiss()
            self.store_scenarios([*items, new] if i is None else [*items[:i], new, *items[i + 1:]])
        kind.currentIndexChanged.connect(lambda: choose())
        arg.returnPressed.connect(plus)
        up, down = button("", "arrow_up", click=lambda: move(-1)), button("", "chevron_down", click=lambda: move(1))
        up.setToolTip(t("sc.up"))
        up.setAccessibleName(t("sc.up"))
        down.setToolTip(t("sc.down"))
        down.setAccessibleName(t("sc.down"))
        p.add_step, p.save, p.up = plus, save, lambda: move(-1)
        add(p.body, label(t("sc.name"), "dim"), name, label(t("sc.step"), "dim"), kind, app, arg,
            flow_row(button(t("sc.add"), "add", click=plus), pick), label(t("sc.steps"), "dim"))
        p.body.addWidget(table, 1)
        add(p.body, flow_row(up, down, button(t("sc.minus"), "delete", click=minus)), button(t("save"), "save", "acc", save))
        choose()
        paint()
        name.setFocus()

    # --- run ---
    def fleet(self, which=None):
        """Panel: what to do and on which phones."""
        if not self.need():
            return
        p, items = self.panel(t("sc.many"), 480), self.scenarios()
        p.what = Combo()
        p.what.setAccessibleName(t("sc.what"))
        for k in READY:
            p.what.addItem(t("sc." + k), k)
        for i, x in enumerate(items):
            p.what.addItem(x["name"], i)
        p.what.setCurrentIndex(0 if which is None else len(READY) + which)
        p.table = Table([(t("nav.devices"), 0)], checks=True, change=lambda: self.enable(p.go, bool(p.table.ids())))
        p.table.setMinimumHeight(140)
        p.go = self.btn(t("sc.run"), "play", "acc", lambda: go())
        on = [d for d in self.devs if d[1] == "device"]
        p.table.put([(d[0], [f"{self.phone_name(d)}  ·  {d[0]}"]) for d in on])
        p.table.check([self.serial] if which is not None else [d[0] for d in on])
        add(p.body, label(t("sc.what"), "dim"), p.what, label(t("sc.phones"), "dim"))
        p.body.addWidget(p.table, 1)
        p.body.addWidget(p.go)

        def go():
            phones, k = p.table.ids(), p.what.currentData()
            title = p.what.currentText()
            if k == "install":
                files = self.open_files(t("sc.file"), "APK (*.apk)")
                steps = [["install", f] for f in files]
            else:
                steps = [[k, ""]] if isinstance(k, str) else items[k]["steps"]
            folder = ""
            if steps and any(s[0] == "shot" for s in steps):
                folder = self.pick_folder(t("sc.folder"))
                if not folder:
                    return
            if not steps or not phones:
                return
            risk = scenario.risky(steps)
            text = t("sc.ask", name=title, n=len(phones)) + "\n\n" + "\n".join(f"{n + 1}. {scenario.text(s)}" for n, s in enumerate(steps[:15]))
            text += "\n\n" + t("sc.risk") + "\n" + "\n".join(map(scenario.text, risk)) if risk else ""
            self.ask(title, text, t("sc.run"), lambda: start(phones, title, steps, folder), danger=bool(risk))

        def start(phones, title, steps, folder):
            p.dismiss()
            self.run_steps(phones, title, steps, folder)

    def run_steps(self, phones, title, steps, folder):
        stop = self.stop_steps = threading.Event()
        names = {d[0]: self.phone_name(d) for d in self.devs}
        out = os.path.join(folder, time.strftime("screens-%Y%m%d-%H%M%S")) if folder else ""

        def done(res):
            bad = {s: e for s, e in res.items() if e}
            text = "\n".join(f"{'✗' if s in bad else '✓'}  {names.get(s, s)}" + (f": {e[0][0]}: {why(e[0][1])}" if e else "") for s, e in res.items())
            core.log(f"{title}: {len(res) - len(bad)} / {len(res)}")
            if self.overlay and getattr(self.overlay, "steps_run", None) is stop:
                self.overlay.dismiss()
            (self.error if bad else self.info)(title, text + (f"\n\n{out}" if out else ""))
            self.poll()
        panel = self.panel(title, 420, closed=stop.set)  # closing it stops the scenario
        panel.steps_run = stop
        add(panel.body, label(t("sc.running"), wrap=True), button(t("tr.stop"), "stop", click=panel.dismiss), None)
        self.task(lambda: scenario.run_all(phones, steps, out, lambda i, n, x: self.later(self.step, i, n, x), stop.is_set), done, busy=title)
