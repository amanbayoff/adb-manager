"""Side panels of the Apps page: wizard, suspicious and unused apps, permissions, presets."""
import json
import os
import time

import adbcore as core
import tools
from i18n import t
from qtui.widgets import Combo, PickPanel, Tabs, add, button


class AppWindows:
    """Methods of AppsPage."""

    # --- apps to turn off ---
    def wizard(self):
        win, s = self.win, self.win.need()
        if not s:
            return

        def load(level):
            p.level = level
            p.help.setText(t(f"wiz.d{level}"))
            p.help.setObjectName("err" if level == 4 else "dim")
            p.help.style().polish(p.help)

            def done(r):
                if not p.gone and p.level == level:  # the user may have picked another level meanwhile
                    p.fill([(x, [win.app_label(x), x, t(f"wiz.l{n}")]) for x, n in r], [x for x, _ in r] if level < 4 else [])
            win.task(lambda: core.debloat(s, level), done, busy=t("wiz.title"))

        def go(pkgs):
            win.ask(t("wiz.title"), t("wiz.ask", n=len(pkgs)) + f"\n\n{self.names(pkgs)}\n\n" + t("undo.disable"), t("act.disable"),
                    lambda: self.each(t("wiz.log"), pkgs, off, lambda fails: done(pkgs, fails)), danger=True)

        def off(s, x):
            ok, out = core.disable(s, x)
            if ok:
                tools.history_add(s, "wizard", x)
            return ok, out

        def done(pkgs, fails):
            text = t("log.summary", title=t("wiz.log"), ok=len(pkgs) - len(fails), n=len(pkgs))
            core.log(text)
            win.info(t("wiz.title"), text)
            win.report(t("wiz.log"), fails)
            self.after()
            if not p.gone:
                load(p.level)
        p = win.panel(t("wiz.title"), "", [(t("col.name"), 170), (t("col.pkg"), 0), (t("wiz.col"), 120)], t("wiz.go"), go, t("wiz.none"),
                      kind=PickPanel)
        add(p.top_lay, Tabs([(i, t(f"wiz.l{i}")) for i in range(1, 5)], load))
        p.foot_lay.insertWidget(1, button(t("ssusp.btn"), click=self.suspects))
        load(1)

    def remove_panel(self, title, text, why, empty, read, rows):
        """Normal apps to choose from and delete for good (asked again); read(serial) -> list or None (not supported)."""
        win, s = self.win, self.win.need()
        if not s:
            return

        def go(pkgs):
            p.dismiss()
            self.do("uninstall", pkgs, system=set())

        def done(r):
            if p.gone:
                return
            if r is None:
                p.dismiss()
                return win.info(title, t("unused.unsupported"))
            p.fill([(x, [win.app_label(x), rows(y), x]) for x, y in r])
        p = win.panel(title, text, [(t("col.name"), 170), (why, 0), (t("col.pkg"), 190)], t("ssusp.go"), go, empty, kind=PickPanel)
        win.task(lambda: read(s), done, busy=title)

    def suspects(self):
        self.remove_panel(t("ssusp.title"), t("ssusp.help"), t("ssusp.why"), t("ssusp.none"), core.suspicious,
                          lambda why: ", ".join(t(k) for k in why))

    def unused(self):
        self.remove_panel(t("unused.title"), t("unused.help"), t("unused.col"), t("unused.none"), core.unused_apps, lambda why: t("unused." + why))

    # --- permissions ---
    def permissions(self, only=None):
        """Who may use the camera, microphone...; only: the permissions of one app."""
        win, s, title = self.win, self.win.need(), t("perm.title")
        if not s:
            return
        data = {}

        def fill():
            rows = []
            for pkg in sorted([only] if only else data, key=lambda x: win.app_label(x).lower()):
                for perm, on in sorted(data.get(pkg, {}).items()):
                    if group.currentData() in ("all", tools.GROUP_OF[perm]):
                        rows.append(((pkg, perm), [win.app_label(pkg), perm.rsplit(".", 1)[-1], t("perm.on" if on else "perm.off")],
                                     None if on else "dim"))
            p.fill(rows)

        def change(rows, grant):
            def work():
                fails = []
                for pkg, perm in rows:
                    ok, out = tools.set_permission(s, pkg, perm, grant)
                    win.result(f"{title} {pkg} {perm.rsplit('.', 1)[-1]}", ok, out)
                    if ok:
                        data[pkg][perm] = grant
                    else:
                        fails.append((pkg, out))
                return fails

            def done(fails):
                win.report(title, fails)
                if not p.gone:
                    fill()
            win.task(work, done, busy=title)
        group = Combo()
        for g in (["all"] if only else []) + list(tools.PERMS):
            group.addItem(t("perm." + g), g)
        group.currentIndexChanged.connect(lambda: fill())
        p = win.panel(title, win.app_label(only) if only else "", [(t("col.name"), 190), (t("perm.col"), 0), (t("col.state"), 110)],
                      t("perm.revoke"), lambda rows: change(rows, False), t("perm.none"), kind=PickPanel)
        p.top_lay.addWidget(group)
        p.grant = win.btn(t("perm.grant"), click=lambda: p.table.ids() and change(p.table.ids(), True))
        p.foot_lay.insertWidget(1, p.grant)

        def done(r):
            if not p.gone:
                data.update(r)
                fill()
        win.task(lambda: tools.permissions(s), done, busy=title)

    # --- presets ---
    def save_preset(self):
        win, s, title = self.win, self.win.need(), t("preset.title")
        path = s and win.save_file(t("preset.save"), f"preset-{time.strftime('%Y%m%d')}.json", "JSON (*.json)")
        if not path:
            return

        def work():
            data = core.make_preset(s)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=1)
            text = t("preset.saved", d=len(data["disabled"]), u=len(data["uninstalled"]), p=path)
            core.log(text)
            return text
        win.task(work, lambda text: win.info(title, text), busy=t("preset.save"))

    def load_preset(self):
        win, s, title = self.win, self.win.need(), t("preset.title")
        path = s and win.open_file(t("preset.load"), "JSON (*.json)")
        if not path:
            return
        try:
            data = core.read_preset(path)
        except ValueError as e:
            return win.error(title, str(e))
        text = t("preset.summary", file=os.path.basename(path), d=len(data["disabled"]), u=len(data["uninstalled"]))
        text += "".join(f"\n\n{t(k)}\n{self.names(data[key])}" for k, key in (("preset.dis", "disabled"), ("preset.un", "uninstalled")) if data[key])
        win.ask(title, text + "\n\n" + t("preset.help"), t("apply"), lambda: self.apply_preset(s, data))

    def apply_preset(self, s, data):
        win, title = self.win, t("preset.title")
        text = lambda r: t("preset.log", ok=len(r["ok"]), m=len(r["missing"]), c=len(r["critical"]), f=len(r["failed"]))  # noqa: E731

        def work():
            r = core.apply_preset(s, data, lambda i, n: win.later(win.step, i, n, t("preset.step", i=i, n=n)),
                                  lambda action, pkg: tools.history_add(s, action, pkg))
            core.log(text(r))
            return r

        def done(r):
            msg = text(r)
            if r["critical"]:
                msg += "\n\n" + t("preset.crit") + "\n" + "\n".join(r["critical"][:10])
            if r["failed"]:
                msg += "\n\n" + "\n".join(f"{p}: {core.short(o, 120)}" for p, o in r["failed"][:10])
            win.info(title, msg)
            self.after()
        win.task(work, done, busy=title)
