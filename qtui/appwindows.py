"""Side panels of the Apps page: wizard, suspicious and unused apps, permissions, presets."""
import json
import os
import time
import urllib.parse

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices

import adbcore as core
import debloat
import i18n
import tools
from i18n import t
from qtui.widgets import Combo, PickPanel, Tabs, add, box, button, flow_row, label, scroll


class AppWindows:
    """Methods of AppsPage."""

    # --- apps to turn off ---
    def wizard(self):
        """System apps nobody needs, by risk, each with an explanation."""
        win, s, title = self.win, self.win.need(), t("deb.title")
        if not s:
            return
        p = win.panel(title, "", [(t("col.name"), 270), (t("deb.what"), 0)], t("wiz.go"), lambda pkgs: go(pkgs), t("deb.none"),
                      kind=PickPanel, width=760)
        p.apps, p.risk = {}, "safe"
        p.table.setIconSize(QSize(40, 40))
        p.table.big = True
        p.icons = lambda: (ids := p.table.ids(), show(p.risk), p.table.check(ids))  # names and icons arrive later than the list
        p.tabs = Tabs([(k, t("deb." + k)) for k in debloat.RISKS], lambda k: show(k))
        p.pick = win.btn(t("deb.pick"), "checkbox_checked", click=lambda: p.table.check([x for x, a in p.apps.items() if a["risk"] == "safe"]))
        p.state = label(t("deb.src"), "dim", wrap=True)
        add(p.top_lay, p.tabs)
        p.foot_lay.insertWidget(1, p.pick)
        p.card, v = box(name="card", m=(14, 10, 14, 10), gap=4)
        p.name, p.about, p.why = label("", "b", wrap=True), label(t("deb.click"), wrap=True), label("", "dim", wrap=True)
        p.about.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        text = scroll(p.about)
        text.setFixedHeight(84 if win.height() >= 680 else 40)
        p.table.setMinimumHeight(110)
        p.tr = button(t("deb.translate"), "local_language", click=lambda: QDesktopServices.openUrl(QUrl(
            "https://translate.google.com/?op=translate&sl=en&tl=" + i18n.LANG + "&text=" + urllib.parse.quote(p.about.text()[:1500]))))
        add(v, p.name, text, p.why, flow_row(p.tr))
        p.name.hide()
        p.why.hide()
        p.tr.hide()
        p.body.insertWidget(3, p.card)
        p.body.addWidget(p.state)
        p.table.currentItemChanged.connect(lambda it, _: it and explain(p.apps[p.table.id(it)]))

        def explain(a):
            text, foreign = debloat.about(a["pkg"])
            why = [t("deb.why." + a["why"])] if a["why"] and a["why"] != "users" else []
            why += [t("deb.users", list=", ".join(map(win.app_label, a["users"][:6])) + (" …" if len(a["users"]) > 6 else ""))] if a["users"] else []
            for w, x in ((p.name, f"{win.app_label(a['pkg'])} ({a['pkg']})"), (p.about, text or t("deb.nothing")), (p.why, "\n".join(why))):
                w.setText(x)
                w.setVisible(bool(x))
            p.tr.setVisible(foreign)

        def show(risk):
            p.risk = risk
            p.help.setText(t(f"deb.{risk}.d"))
            p.help.setObjectName("err" if risk == "expert" else "dim")
            p.help.style().polish(p.help)
            p.pick.setVisible(risk == "safe")
            p.fill([(x, [win.app_label(x), " ".join(debloat.about(x)[0].split())[:160]], None, self.icon(x, 40)) for x in
                    sorted(p.apps, key=lambda x: win.app_label(x).lower()) if p.apps[x]["risk"] == risk])

        def load():
            def done(r):
                if p.gone:
                    return
                found, online = r
                p.apps = {a["pkg"]: a for a in found if a["risk"] != "never"}
                for k, b in p.tabs.items.items():
                    b.setText(f"{t('deb.' + k)} ({sum(a['risk'] == k for a in p.apps.values())})")
                    b.updateGeometry()
                p.state.setText(t("deb.src" if online else "deb.offline") + " " + t("deb.never", n=len(found) - len(p.apps)))
                show(p.risk)
                self.fill()  # the badges of the list behind
            win.task(lambda: (debloat.update(), debloat.scan(s))[::-1], done, busy=title)

        def go(pkgs):
            warn = "" if p.risk == "safe" else t("deb.warn." + p.risk) + "\n\n"
            win.ask(title, t("wiz.ask", n=len(pkgs)) + f"\n\n{self.names(pkgs)}\n\n{warn}" + t("deb.back"), t("act.disable"),
                    lambda: self.each(t("wiz.log"), pkgs, off, lambda fails: done(pkgs, fails), s), danger=p.risk != "safe")

        def off(s, x):
            ok, out = core.disable(s, x)
            if ok:
                tools.history_add(s, "wizard", x)
            return ok, out

        def done(pkgs, fails):
            text = t("log.summary", title=t("wiz.log"), ok=len(pkgs) - len(fails), n=len(pkgs))
            core.log(text)
            win.info(title, text + "\n\n" + t("deb.back"))
            win.report(t("wiz.log"), fails)
            self.after()
            if not p.gone:
                load()
        show("safe")
        win.load_icons(s)
        load()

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
