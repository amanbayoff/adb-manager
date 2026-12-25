"""Apps page: the list of apps, details of one, actions on the ticked ones."""
from PySide6.QtCore import QAbstractListModel, QModelIndex, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QHBoxLayout, QListView, QStackedWidget, QStyle, QStyledItemDelegate

import adbcore as core
import debloat
import tools
from common import ACTIONS, CONFIRM, KINDS, human
from i18n import t
from qtui.appwindows import AppWindows
from qtui.devices import field
from qtui.pages import Page
from qtui.procs import ProcsView
from qtui.theme import C, pix
from qtui.widgets import Tabs, add, badge, bar, box, button, label, scroll

DETAIL = 760  # px: a narrower page has no room for the details
EDGE = 44  # px: the tick box at the left and «...» at the right of a row
FITS = {"uninstall": lambda p: not p["removed"], "restore": lambda p: p["removed"],
        "disable": lambda p: not p["removed"] and not p["disabled"], "enable": lambda p: p["disabled"]}  # what an action works on
ICONS = {"uninstall": "delete", "restore": "arrow_reset", "disable": "eye_off", "enable": "eye"}


def mark_of(p):
    """(text, color) of the badge of an app, or None for a normal one."""
    if core.is_critical(p["name"]):
        return t("leg.crit"), "err"
    if p["removed"] or p["disabled"]:
        return t("st.removed" if p["removed"] else "st.disabled"), "hard"
    if not p["system"]:
        return None
    r = debloat.risk(p["name"]) if debloat.db else None
    return (t("leg.crit"), "err") if r == "never" else (t("deb.mark.safe"), "ok") if r == "safe" and debloat.icons and p["name"] not in debloat.icons else (t("leg.sys"), "warn")


class AppModel(QAbstractListModel):
    def __init__(self, page):
        super().__init__(page)
        self.page, self.rows = page, []

    def put(self, rows):
        self.beginResetModel()
        self.rows = rows
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        p = self.rows[index.row()]
        if role == Qt.ItemDataRole.UserRole:
            return p["name"]
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.AccessibleTextRole):
            m = mark_of(p)
            return " ".join(("☑" if p["name"] in self.page.marks else "☐", self.page.win.app_label(p["name"]), m[0] if m else ""))
        if role == Qt.ItemDataRole.ToolTipRole:
            return p["name"]
        return None


class AppRow(QStyledItemDelegate):
    """Card of one app: tick box, icon, name and package, badge, «...»."""
    def sizeHint(self, option, index):
        return QSize(0, 58)

    def paint(self, p, option, index):
        page = self.parent()
        app = page.model.rows[index.row()]
        pkg, r = app["name"], option.rect.adjusted(1, 2, -1, -2)
        now, over = pkg == page.current, bool(option.state & QStyle.StateFlag.State_MouseOver)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QColor(C["acc" if now else "border"]))
        p.setBrush(QColor(C["sel" if now else "card2" if over else "card"]))
        p.drawRoundedRect(QRectF(r).adjusted(0.5, 0.5, -0.5, -0.5), 6, 6)
        on, mid = pkg in page.marks, r.center().y()
        p.drawPixmap(r.left() + 14, mid - 9, pix("checkbox_checked" if on else "checkbox_unchecked", "acc" if on else "dim"))
        img = page.icon(pkg, 34)
        size = img.deviceIndependentSize().toSize()
        p.drawPixmap(r.left() + EDGE + 17 - size.width() // 2, mid + 1 - size.height() // 2, img)
        p.drawPixmap(r.right() - 31, mid - 9, pix("more_horizontal", "dim"))
        right, m, f = r.right() - EDGE, mark_of(app), option.font
        small, bold = f.__class__(f), f.__class__(f)
        small.setPixelSize(max(10, option.fontMetrics.height() * 2 // 3))
        bold.setWeight(f.Weight.DemiBold)
        p.setFont(small)
        if m:
            w = p.fontMetrics().horizontalAdvance(m[0]) + 18
            b = QRect(right - w, mid - 10, w, 21)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C[m[1] + "bg"]))
            p.drawRoundedRect(b, 10, 10)
            p.setPen(QColor(C[m[1]]))
            p.drawText(b, Qt.AlignmentFlag.AlignCenter, m[0])
            right -= w + 10
        left = r.left() + EDGE + 46
        for font, color, text, top in ((bold, "fg", page.win.app_label(pkg), r.top() + 6), (small, "dim", pkg, mid + 2)):
            p.setFont(font)
            p.setPen(QColor(C["dim" if app["removed"] else color]))
            area = QRect(left, top, right - left, r.height() // 2 - 5)
            p.drawText(area, Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, area.width()))
        p.restore()


class AppList(QListView):
    def __init__(self, page):
        super().__init__()
        self.page = page
        self.setObjectName("apps")
        self.setAccessibleName(t("nav.apps"))
        self.setMouseTracking(True)
        self.setUniformItemSizes(True)
        self.setVerticalScrollMode(self.ScrollMode.ScrollPerPixel)
        self.setSelectionMode(self.SelectionMode.SingleSelection)

    def mousePressEvent(self, e):
        i, x = self.indexAt(e.position().toPoint()), e.position().x()
        if not i.isValid():
            return
        pkg = i.data(Qt.ItemDataRole.UserRole)
        if e.button() == Qt.MouseButton.RightButton or x > self.viewport().width() - EDGE:
            self.setCurrentIndex(i)
            self.page.app_menu([*self.page.marks] if pkg in self.page.marks else [pkg], e.globalPosition().toPoint())
        elif x < EDGE:
            self.page.toggle(pkg)
        else:
            super().mousePressEvent(e)

    def keyPressEvent(self, e):
        i = self.currentIndex()
        if i.isValid() and e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Menu):
            pkg = i.data(Qt.ItemDataRole.UserRole)
            if e.key() == Qt.Key.Key_Space:
                return self.page.toggle(pkg)
            return self.page.app_menu([pkg], self.viewport().mapToGlobal(self.visualRect(i).center()))
        super().keyPressEvent(e)

    def currentChanged(self, now, old):
        super().currentChanged(now, old)
        if now.isValid():
            self.page.show_app(now.data(Qt.ItemDataRole.UserRole))


class AppsPage(AppWindows, Page):
    def build(self):
        win = self.win
        self.kind, self.pkgs, self.loaded, self.marks, self.current = KINDS[0], [], None, set(), None
        self.usage_seen = set()  # phones whose "usage access" was looked at
        self.more = win.btn(t("apps.more"), "more_horizontal", click=self.more_menu)
        debloat.db or debloat.load()  # saved earlier: badges and explanations
        self.wiz = win.btn(t("deb.btn"), "broom", click=lambda: self.wizard())
        add(self.head, self.wiz, self.more, win.btn(t("apk.install"), "add", "acc", win.install))
        self.tabs = Tabs([(k, t("kind." + k)) for k in KINDS] + [("procs", t("tab.procs"))], self.pick)
        self.q = field(t("apps.find"))
        self.q.setClearButtonEnabled(True)
        self.q.setMaximumWidth(280)
        self.q.textChanged.connect(lambda: self.fill())
        self.all = button("", "checkbox_unchecked", "flat", self.tick_all)
        self.sum = label("", "dim")
        row, h = box(QHBoxLayout, gap=10)
        add(h, self.all, self.sum, None)
        h.addWidget(self.q, 1)
        self.wait, w = box(QHBoxLayout, "card", (16, 10, 16, 10), 14)
        spin = bar()
        spin.setRange(0, 0)
        spin.setFixedWidth(90)
        add(w, label(t("wait.text"), wrap=True), spin)
        w.setStretch(0, 1)
        self.wait.hide()

        body, split = box(QHBoxLayout, gap=12)
        left, v = box(gap=8)
        self.model, self.list = AppModel(self), AppList(self)
        self.list.setModel(self.model)
        self.list.setItemDelegate(AppRow(self))
        self.empty = label("", "dim", wrap=True)
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.foot, f = box(QHBoxLayout, "card", (16, 8, 8, 8), 8)
        self.picked = label("", "b")
        self.acts = {k: win.btn(t("act." + k), ICONS[k], "danger" if k == "uninstall" else "", lambda k=k: self.do(k)) for k in
                     ("enable", "restore", "disable", "uninstall")}
        self.foot_more = win.btn("", "more_horizontal", click=lambda: self.app_menu([*self.marks], self.foot_more))
        self.foot_more.setAccessibleName(t("apps.more"))
        add(f, self.picked, button("", "dismiss", "flat", lambda: self.tick([])), None, *self.acts.values(), self.foot_more)
        f.itemAt(1).widget().setToolTip(t("apps.none"))
        f.itemAt(1).widget().setAccessibleName(t("apps.none"))
        v.addWidget(self.list, 1)
        v.addWidget(self.empty, 1)
        v.addWidget(self.foot)
        self.detail, self.detail_lay = box(name="card", m=(18, 16, 8, 16))
        self.detail.setFixedWidth(290)
        split.addWidget(left, 1)
        split.addWidget(self.detail)

        self.procs = ProcsView(self)
        self.stack = QStackedWidget()
        self.stack.setObjectName("clear")
        self.stack.addWidget(body)
        self.stack.addWidget(self.procs)
        add(self.lay, self.tabs, row, self.wait)
        self.lay.addWidget(self.stack, 1)
        self.fill()

    # --- what is open ---
    def keep(self):
        return self.tabs.current, self.q.text(), self.kind, self.pkgs, self.loaded, set(self.marks), self.current

    def restore(self, state):
        if state:
            tab, q, self.kind, self.pkgs, self.loaded, self.marks, self.current = state
            self.q.setText(q)
            self.tabs.pick(tab, tell=False)
            self.stack.setCurrentIndex(tab == "procs")
            self.fill()

    def search(self, text):
        """From the search field in the title bar: among all apps."""
        self.q.setText(text)
        self.tabs.pick("all")

    def pick(self, key):
        self.stack.setCurrentIndex(key == "procs")
        if key != "procs":
            self.kind = key
        self.shown()

    def shown(self):
        s = self.win.ready()
        if self.tabs.current == "procs":
            self.procs.shown()
        elif not s:
            self.loaded, self.pkgs = None, []
        elif self.loaded != (s, self.kind):
            self.load()
        self.fill()
        if s:
            self.win.load_icons(s)
            self.usage(s)

    def usage(self, s):
        """The helper on the phone shows sizes and last use only with "usage access": asked once per phone, given over adb."""
        win = self.win
        if s in self.usage_seen or win.cfg["usage"].get(s) is False:
            return
        self.usage_seen.add(s)

        def give():
            win.put("usage", {**win.cfg["usage"], s: True})
            win.run_act(t("usage.title"), tools.usage_grant, s)

        def done(r):
            if r is None or isinstance(r, Exception):  # no helper yet: look again at the next visit
                self.usage_seen.discard(s)
            elif not r and win.cfg["usage"].get(s):
                give()  # the user agreed before; a new install of the helper lost it
            elif not r and win.page == "apps":
                win.put("usage", {**win.cfg["usage"], s: False})
                win.ask(t("usage.title"), t("usage.ask"), t("usage.yes"), give)
        win.run(lambda: tools.usage_access(s), done)

    def device_changed(self, d):
        s = self.win.ready()
        if self.loaded and self.loaded[0] != s:
            self.loaded, self.pkgs, self.current = None, [], None
            self.marks.clear()
        if self.win.page == "apps":
            self.shown()

    def load(self):
        win, s, kind = self.win, self.win.ready(), self.kind
        vers = win.vers.get(s)
        if self.loaded != (s, kind):
            self.pkgs = []
        self.loaded = (s, kind)  # a failed read is not repeated by itself

        def done(r):
            if r[1]:  # {}: the read failed, ask again next time
                win.vers[s] = r[1]
            if (win.ready(), self.kind) == (s, kind):  # the user switched the filter or the phone meanwhile
                self.pkgs = r[0]
                self.fill()
        win.task(lambda: (core.packages(s, kind), vers if vers is not None else core.versions(s)), done)

    def reload(self):
        """«Refresh data»: the list now, versions, sizes and icons read again."""
        s = self.win.need()
        if s:
            self.win.forget_apps(s)
            self.loaded = None
            self.shown()
            self.win.load_icons(s, force=True)

    def icons_changed(self):
        self.fill()
        self.procs.fill()

    # --- the list ---
    def icon(self, pkg, size):
        return self.win.app_icon(pkg, size)

    def fill(self):
        q, s = self.q.text().strip().lower(), self.win.ready()
        rows = [p for p in self.pkgs if q in f"{self.win.app_label(p['name'])} {p['name']}".lower()]
        have = {p["name"] for p in rows}
        self.marks &= have  # an action must never touch an app that the user does not see
        top = self.list.verticalScrollBar().value()
        self.model.put(rows)
        if self.current not in have:
            self.current = None
        else:
            i = next(i for i, p in enumerate(rows) if p["name"] == self.current)
            self.list.setCurrentIndex(self.model.index(i))
        self.list.verticalScrollBar().setValue(top)
        self.list.setVisible(bool(rows))
        self.empty.setVisible(not rows)
        self.empty.setText(self.win.device_hint() if not s else t("wait.list") if self.win.busy else t("apps.empty"))
        self.wait.setVisible(s in self.win.icons_busy and not self.win.labels.get(s, ({}, {}))[0])
        procs = self.tabs.current == "procs"
        for w in (self.all, self.sum):
            w.setVisible(not procs)
        self.sum.setText(t("apps.count", n=len(rows)))
        self.paint_marks()
        self.show_app(self.current)
        if procs:
            self.procs.fill()

    def states(self, pkgs):
        want = set(pkgs)
        return [p for p in self.pkgs if p["name"] in want]

    def toggle(self, pkg):
        self.marks ^= {pkg}
        self.paint_marks()

    def tick(self, pkgs):
        self.marks = set(pkgs)
        self.paint_marks()

    def tick_all(self):
        every = {p["name"] for p in self.model.rows}
        self.tick(set() if self.marks == every else every)

    def paint_marks(self):
        n, sel = len(self.marks), self.states(self.marks)
        full = bool(n) and n == len(self.model.rows)
        self.all.setText("  " + t("apps.none" if full else "apps.tick"))
        self.all.setIcon(pix("checkbox_checked" if full else "checkbox_unchecked", "acc" if full else "fg", 16))
        self.foot.setVisible(n > 0)
        self.picked.setText(t("apps.picked", n=n))
        for k, b in self.acts.items():
            b.setVisible(any(map(FITS[k], sel)))
        self.list.viewport().update()

    # --- one app ---
    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.detail.isHidden() == bool(self.current and self.width() >= DETAIL):
            self.show_app(self.current)

    def show_app(self, pkg):
        """Details at the right, where there is room for them."""
        found = self.states([pkg])
        self.current = pkg = pkg if found else None
        self.list.viewport().update()
        self.detail.setVisible(bool(pkg) and self.width() >= DETAIL)
        if self.detail.isHidden():
            return
        while self.detail_lay.count():
            w = self.detail_lay.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        win, s, p = self.win, self.win.ready(), found[0]
        size, m = win.sizes.get((s, pkg)), mark_of(p)
        inner, v = box(m=(0, 0, 10, 0), gap=8)
        top, h = box(QHBoxLayout, gap=12)
        pic, names, n = label(""), *box()
        pic.setPixmap(self.icon(pkg, 44))
        add(n, label(win.app_label(pkg), "b", wrap=True), label(" · ".join(
            x for x in (t("apps.ver", v=win.vers[s][pkg]) if win.vers.get(s, {}).get(pkg) else "", human(size) if size else "") if x), "dim", wrap=True))
        add(h, pic, names)
        h.setStretch(1, 1)
        name = label(pkg.replace(".", ".\u200b"), "dim", wrap=True)  # long package names break after a dot
        name.setToolTip(pkg)
        add(v, top, *([badge(*m)] if m else []), name)
        about = debloat.about(pkg)[0]
        add(v, *([label(about, wrap=True)] if about else []), 4)
        if not p["removed"] and not p["disabled"] and (not p["system"] or pkg in debloat.icons):
            v.addWidget(win.btn(t("appwin.open"), "window_new", click=lambda: win.open_app(pkg)))
        first = True
        for k in ("enable", "restore", "disable", "uninstall"):
            if FITS[k](p):
                v.addWidget(win.btn(t("act." + k), ICONS[k], "acc" if first and k != "uninstall" and not core.is_critical(pkg) else "", lambda k=k: self.do(k, [pkg])))
                first = False
        add(v, win.btn(t("acache.btn"), "broom", click=lambda: self.clear_app_cache([pkg])),
            win.btn(t("apk.save"), "save", click=lambda: self.backup([pkg])),
            win.btn(t("perm.btn"), "lock_closed", click=lambda: self.permissions(pkg)), None)
        self.detail_lay.addWidget(scroll(inner))
        if (s, pkg) not in win.sizes:  # asked once per phone: it costs two adb calls
            win.sizes[s, pkg] = None

            def done(r):
                win.sizes[s, pkg] = None if isinstance(r, Exception) else r
                if self.current == pkg:
                    self.show_app(pkg)
            self.run(lambda: core.apk_size(s, pkg), done)

    def app_menu(self, pkgs, at):
        m, sel = self.win.menu(), self.states(pkgs)
        if self.win.busy:
            return

        def item(key, fn, on=True):
            m.addAction(t(key), lambda: fn(pkgs)).setEnabled(on)
        for k in ACTIONS:
            item("act." + k, lambda x, k=k: self.do(k, x), any(map(FITS[k], sel)))
        m.addSeparator()
        item("appwin.open", lambda x: self.win.open_app(x[0]), len(pkgs) == 1 and all(not p["removed"] and not p["disabled"] for p in sel))
        item("short.btn", lambda x: self.win.app_shortcut(x[0]), len(pkgs) == 1 and all(not p["removed"] and not p["disabled"] for p in sel))
        item("acache.btn", self.clear_app_cache)
        item("apk.save", self.backup)
        item("perm.btn", lambda x: self.permissions(x[0]), len(pkgs) == 1)
        m.addSeparator()
        item("bg.on", lambda x: self.background(x, True))
        item("bg.off", lambda x: self.background(x, False))
        self.win.pop(m, at)

    def more_menu(self):
        m = self.win.menu()
        for group in ((("ssusp.btn", self.suspects), ("unused.btn", self.unused), ("perm.btn", self.permissions)),
                      (("apk.folder.btn", self.win.install_folder), ("preset.save", self.save_preset), ("preset.load", self.load_preset)),
                      (("reload", self.reload),)):
            for key, fn in group:
                m.addAction(t(key), lambda fn=fn: fn())
            m.addSeparator()
        self.win.pop(m, self.more)

    # --- actions ---
    def names(self, pkgs, mark=()):
        """Names for a question, at most 15; the marked ones first."""
        full = [f"{self.win.app_label(p)} ({p})" + (t("crit.mark") if p in mark else "") for p in sorted(pkgs, key=lambda p: p not in mark)]
        return "\n".join(full[:15]) + (t("more", n=len(full) - 15) if len(full) > 15 else "")

    def do(self, key, pkgs=None, system=None):
        """uninstall, restore, disable or enable. system: which of pkgs are system apps, if not from this list."""
        win, s = self.win, self.win.need()
        if pkgs is None:
            pkgs = [p["name"] for p in self.states(self.marks) if FITS[key](p)]
        if not s or not pkgs:
            return
        title, fn = t("title." + key), ACTIONS[key]
        system = system if system is not None else {p["name"] for p in self.pkgs if p["system"]}
        copy = key == "uninstall" and win.cfg["backup_apk"]
        if key == "uninstall":  # normal apps go for good
            fn = lambda s, p: core.uninstall(s, p, full=True)  # noqa: E731

        def work():
            fails, off = [], []
            for i, p in enumerate(pkgs):
                win.later(win.step, i, len(pkgs), f"{title}: {p}")
                full, files = key == "uninstall" and p not in system, []
                if full and copy:  # keep an APK copy, so that «History» can bring the app back
                    saved, files, out = tools.apk_copy(s, p)
                    if not saved:  # no copy: do not delete
                        core.log(f"{title} {p}: " + t("apkcopy.fail", e=core.short(out)))
                        fails.append((p, t("apkcopy.fail", e=core.short(out))))
                        continue
                how = key
                if key == "uninstall" and not full:  # system apps are only hidden for user 0, or turned off
                    ok, out, how = core.hide(s, p)
                else:
                    ok, out = fn(s, p)
                win.result(f"{title if how == key else t('title.' + how)} {p}", ok, out)
                if ok:
                    tools.history_add(s, "full" if full else how, p, files)
                    if how != key:
                        off.append(p)
                else:
                    fails.append((p, out))
            core.log(t("log.summary", title=title, ok=len(pkgs) - len(fails), n=len(pkgs)))
            return fails, off

        def done(r):
            fails, off = r
            win.report(title, fails)
            if off:
                win.info(title, t("hide.off", n=len(off)) + "\n\n" + self.names(off))
            self.after()
        go = lambda: win.task(work, done, busy=title)  # noqa: E731
        crit = [p for p in pkgs if core.is_critical(p)]
        if key not in CONFIRM or win.cfg["quiet"] and not crit:  # quiet mode still warns on critical ones
            return go()
        ask = t("confirm." + key, n=len(pkgs))
        if crit:  # the strong warning starts on «Cancel»
            return win.ask(t("crit.title"), f"{ask}\n\n{self.names(pkgs, crit)}\n\n" + t("crit.text"), t("act." + key), go, danger=True)
        undo = [t("undo." + key)]
        if key == "uninstall":
            sys_n = sum(p in system for p in pkgs)
            undo = [t("undo.full")] * (sys_n < len(pkgs)) + undo * (sys_n > 0)
        win.ask(title, f"{ask}\n\n{self.names(pkgs)}\n\n" + "\n\n".join(undo), t("act." + key), go, danger=key == "uninstall")

    def after(self):
        """The apps changed: the open list is read again."""
        self.marks.clear()
        self.loaded = self.procs.loaded = None
        if self.win.page == "apps":
            self.shown()

    def each(self, title, pkgs, fn, done, s=None):
        """fn(serial, pkg) -> (ok, out) for every app as one logged task, then done(failures)."""
        win, s = self.win, s or self.win.need()  # s: the phone that the apps were read from

        def work():
            fails = []
            for i, p in enumerate(pkgs):
                win.later(win.step, i, len(pkgs), f"{title}: {p}")
                ok, out = fn(s, p)
                win.result(f"{title} {p}", ok, out)
                fails += [] if ok else [(p, out)]
            return fails
        if s and pkgs:
            win.task(work, done, busy=title)

    def clear_app_cache(self, pkgs):
        win, s, title = self.win, self.win.need(), t("acache.title")
        if not s or not pkgs:
            return

        def work():
            res = []
            for p in pkgs:
                st, n = core.clear_app_cache(s, p)
                core.log(f"{title} {p}: " + ("OK, " + human(n) if st == "ok" else t("acache." + st)))
                res.append((p, st, n))
            return res

        def done(res):
            win.info(title, "\n".join(f"{win.app_label(p)}: " + (t("acache.freed", n=human(n)) if st == "ok" else t("acache." + st))
                                      for p, st, n in res[:20]) + "\n\n" + t("acache.note2"))
        go = lambda: win.task(work, done, busy=title)  # noqa: E731
        if win.cfg["quiet"]:
            return go()
        win.ask(title, t("acache.ask", n=len(pkgs), list=self.names(pkgs)), t("do.clear"), go)

    def backup(self, pkgs):
        win, s, title = self.win, self.win.need(), t("title.backup")
        folder = s and pkgs and win.pick_folder(t("backup.folder"))
        if not folder:
            return

        def work():
            fails, saved, split = [], 0, []
            for i, p in enumerate(pkgs):
                win.later(win.step, i, len(pkgs), f"{title}: {p}")
                ok, out, files = core.backup(s, p, folder)
                saved += len(files)
                split += [p] if len(files) > 1 else []
                core.log(f"{title} {p}: " + (t("backup.ok", n=len(files)) if ok else t("fail", e=core.short(out))))
                fails += [] if ok else [(p, out)]
            return fails, saved, split

        def done(r):
            fails, saved, split = r
            if saved:
                win.info(title, t("backup.done", n=saved, folder=folder) + (t("backup.split", list="\n".join(split)) if split else ""))
            win.report(title, fails)
        win.task(work, done, busy=title)

    def background(self, pkgs, on):
        pkgs, title = [p for p in pkgs if not core.is_critical(p)], t("bg.on" if on else "bg.off")

        def done(fails):
            if fails:
                self.win.report(title, fails)
            else:
                self.win.info(title, t("bg.done", n=len(pkgs)))
        self.each(title, pkgs, lambda s, p: tools.bg_restrict(s, p, on), done)
